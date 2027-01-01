# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Finish an approved upload: commit its staged parse exactly like an import.

The commit runs as the *submitter* (their ACL and ownership apply), never as
the approver, using their *current* role and groups capped at what they had
when they submitted. It copies the staging tree back into a fresh
``viking://temp`` root, rebuilds the :class:`StagedParse`, writes it with
``ResourceProcessor._commit_staged_parse`` and then runs post-processing.

Two steps, two ownership rules:

1. **Source commit.** Until it succeeds nothing is permanent; on failure the
   reserved name and its lease are released and the record becomes
   ``commit_failed`` (an approver may retry or reject it).
2. **Post-processing** (summaries, vectors). The content is already live, so
   a failure here is reported as a warning on a ``committed`` record, exactly
   as a normal import does, and never leads to a rejectable record whose
   content stays visible.

Auto-named targets are reserved by the committer and saved on the record
(``result_root_uri``). A retry reserves that saved name again, so it never
merges into a resource someone else created there meanwhile (it gets a new
suffix instead).
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, FrozenSet, Optional

from openviking.approval.errors import ApprovalStateConflictError
from openviking.approval.store import ApprovalRecord, ApprovalStatus, ApprovalStore
from openviking.core.namespace import is_content_root_uri
from openviking.parse.output import ParseArtifactRef
from openviking.resource.processing_mode import normalize_processing_mode
from openviking.server.identity import RequestContext, Role
from openviking.storage.acl import AclAction
from openviking.storage.errors import LockAcquisitionError
from openviking.utils.ingest_options import IngestOptions
from openviking.utils.path_safety import normalize_storage_target_uri
from openviking.utils.resource_processor import StagedParse
from openviking_cli.exceptions import (
    ConflictError,
    NotFoundError,
    OpenVikingError,
    PermissionDeniedError,
)
from openviking_cli.session.user_id import UserIdentifier
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

_MAX_ERROR_LENGTH = 500
COMMIT_CLAIM = ".commit"
RECOVERABLE = frozenset({ApprovalStatus.APPROVED, ApprovalStatus.COMMITTING})
COMMITTABLE = frozenset(
    {ApprovalStatus.APPROVED, ApprovalStatus.COMMITTING, ApprovalStatus.COMMIT_FAILED}
)
_ROLE_RANK = {Role.USER: 0, Role.ADMIN: 1, Role.ROOT: 2}


def submitter_context(record: ApprovalRecord) -> RequestContext:
    """The submitter's identity as frozen when the upload was staged."""
    submitter = record.params.get("submitter") or {}
    return RequestContext(
        user=UserIdentifier(record.account_id, record.submitter_user_id),
        role=str(submitter.get("role") or "user"),
        group_ids=tuple(str(group) for group in submitter.get("group_ids") or ()),
    )


def public_error(exc: BaseException) -> str:
    """A message safe to show API callers: OpenVikingError text, else generic.

    Other exceptions may carry internal paths or backend details; those are
    logged server-side only.
    """
    if isinstance(exc, OpenVikingError):
        return exc.message[:_MAX_ERROR_LENGTH]
    return "Internal error while committing this upload; see server logs"


def _lower_role(frozen: str, current: str) -> str:
    """The less privileged of two roles; unknown roles defer to the current one."""
    if frozen in _ROLE_RANK and current in _ROLE_RANK:
        return frozen if _ROLE_RANK[frozen] <= _ROLE_RANK[current] else current
    return current


class ApprovalCommitter:
    """Commits approved records through the resource service's own pipeline."""

    def __init__(
        self,
        store: ApprovalStore,
        resource_service: Any,
        identity_directory: Optional[Any] = None,
    ) -> None:
        self._store = store
        self._resources = resource_service
        self._directory = identity_directory

    def bind_identity_directory(self, directory: Optional[Any]) -> None:
        """Use the account store to re-check submitters at commit time."""
        self._directory = directory

    @property
    def _viking_fs(self) -> Any:
        return self._resources._viking_fs

    @property
    def _processor(self) -> Any:
        return self._resources._resource_processor

    async def _ensure_target_writable(self, uri: str, ctx: RequestContext) -> None:
        """Require WRITE access on the resolved destination before it is committed."""
        if uri:
            await self._viking_fs._ensure_access(
                normalize_storage_target_uri(uri), ctx, action=AclAction.WRITE
            )

    async def commit(
        self,
        account_id: str,
        approval_id: str,
        *,
        allowed: FrozenSet[ApprovalStatus] = COMMITTABLE,
    ) -> ApprovalRecord:
        """Commit one record; returns it as ``committed`` or ``commit_failed``.

        A per-record claim lock (taken without waiting) makes sure only one pod
        commits a record at a time; a second caller gets a ``ConflictError``.
        ``allowed`` is checked under that lock, so recovery never picks up a
        record that failed after it was listed.
        """
        agfs = self._viking_fs._async_agfs
        claim_path = f"{self._store.record_dir(account_id, approval_id)}/{COMMIT_CLAIM}"
        try:
            claim = await agfs.pathlock_acquire_exact(claim_path, timeout_secs=0)
        except LockAcquisitionError as exc:
            raise ConflictError(
                f"Approval {approval_id} is already being committed", resource=approval_id
            ) from exc
        try:
            record = await self._begin(account_id, approval_id, allowed)
            return await self._commit_claimed(record)
        finally:
            await agfs.pathlock_release(claim)

    async def _commit_claimed(self, record: ApprovalRecord) -> ApprovalRecord:
        account_id, approval_id = record.account_id, record.id
        try:
            ctx = await self._current_submitter(record)
            if record.kind != "resource":
                raise ValueError(f"Approval kind '{record.kind}' cannot be committed yet")
        except Exception as exc:
            return await self._fail(record, exc)
        temp_root = self._viking_fs.create_temp_uri(ctx=ctx)
        lock: Optional[Dict[str, Any]] = None
        reserved = False
        try:
            await self._copy_staging_to_temp(record, temp_root, ctx)
            staged, candidate = self._rebuild(record, temp_root)
            if candidate:
                root_uri, lock = await self._processor.reserve_unique_candidate(
                    candidate_uri=candidate,
                    ctx=ctx,
                    root_is_file=staged.root_is_file,
                    target_validator=self._ensure_target_writable,
                )
                reserved = True
                record = await self._store.update_fields(
                    account_id,
                    approval_id,
                    expected=ApprovalStatus.COMMITTING,
                    updates={"result_root_uri": root_uri},
                )
                staged.result["root_uri"] = root_uri
                if root_uri != candidate:
                    staged.result.setdefault("warnings", []).append(
                        f"'{candidate}' already exists. Creating '{root_uri}'."
                    )
            source = await self._commit_source(record, staged, ctx, lock=lock, reserved=reserved)
            lock = None  # owned by the deferred post-process payload now
        except Exception as exc:
            await self._release_after_failure(record, ctx, temp_root, lock, reserved)
            return await self._fail(record, exc)
        if source.get("status") == "error":
            await self._release_after_failure(
                record, ctx, temp_root, source.pop("_resource_lock", None), reserved
            )
            errors = "; ".join(str(error) for error in source.get("errors") or [])
            return await self._fail(record, RuntimeError(errors or "commit failed"))

        # The source is permanent from here on: never report commit_failed.
        warnings = [str(warning) for warning in source.get("warnings") or []]
        try:
            post = await self._post_process(record, staged, source, ctx)
            warnings.extend(str(warning) for warning in post.get("warnings") or [])
        except Exception as exc:
            logger.warning(
                "approval post-processing failed approval_id=%s error_type=%s",
                approval_id,
                type(exc).__name__,
                exc_info=True,
            )
            warnings.append(f"Post-processing failed: {public_error(exc)}")
        committed = await self._store.transition(
            account_id,
            approval_id,
            to=ApprovalStatus.COMMITTED,
            updates={
                "result_root_uri": str(source.get("root_uri") or record.result_root_uri),
                "warnings": [warning[:_MAX_ERROR_LENGTH] for warning in warnings],
                "error": "",
            },
        )
        await self._store.delete_staging(account_id, approval_id)
        return committed

    # -- steps -----------------------------------------------------------------

    async def _begin(
        self, account_id: str, approval_id: str, allowed: FrozenSet[ApprovalStatus]
    ) -> ApprovalRecord:
        record = await self._store.get(account_id, approval_id)
        if record is None:
            raise NotFoundError(approval_id, "approval")
        if record.status not in allowed:
            raise ApprovalStateConflictError(
                approval_id, record.status.value, ApprovalStatus.COMMITTING.value
            )
        if record.status is ApprovalStatus.COMMITTING:
            return record  # recovery after a crash mid-commit
        return await self._store.transition(
            account_id, approval_id, to=ApprovalStatus.COMMITTING, updates={"error": ""}
        )

    async def _current_submitter(self, record: ApprovalRecord) -> RequestContext:
        """The submitter now, never more privileged than when they submitted."""
        frozen = submitter_context(record)
        if self._directory is None:
            return frozen
        membership = await self._directory.get_user_membership(
            record.account_id, record.submitter_user_id
        )
        if not membership:
            raise PermissionDeniedError("The submitter no longer exists in this account")
        role = _lower_role(str(frozen.role), str(membership.get("role") or frozen.role))
        groups = frozen.group_ids
        if hasattr(self._directory, "get_user_group_ids"):
            current = set(
                await self._directory.get_user_group_ids(
                    record.account_id, record.submitter_user_id
                )
            )
            groups = tuple(group for group in frozen.group_ids if group in current)
        return RequestContext(user=frozen.user, role=role, group_ids=groups)

    async def _copy_staging_to_temp(
        self, record: ApprovalRecord, temp_root: str, ctx: RequestContext
    ) -> None:
        agfs = self._viking_fs._async_agfs
        destination = self._viking_fs._uri_to_path(temp_root, ctx=ctx)
        await agfs.ensure_parent_dirs(destination)
        await agfs.cp(
            self._store.staging_path(record.account_id, record.id),
            destination,
            recursive=True,
            fs_ctx={"account_id": record.account_id},
            allow_same_mount_fast_path=True,
        )

    @staticmethod
    def _rebuild(record: ApprovalRecord, temp_root: str) -> tuple[StagedParse, str]:
        """Rebuild the StagedParse at ``temp_root``; return it and any name to reserve."""
        frozen = record.params["staged"]
        request = record.params.get("request") or {}
        old_ref = ParseArtifactRef.from_dict(frozen["artifact_ref"])
        ref = ParseArtifactRef(
            backend="agfs",
            root=temp_root,
            resource_rel=old_ref.resource_rel,
            root_type=old_ref.root_type,
        )
        old_temp_uri = str(frozen.get("temp_uri") or "")
        temp_uri = (
            temp_root + old_temp_uri[len(old_ref.root) :]
            if old_temp_uri.startswith(old_ref.root)
            else temp_root
        )
        root_uri, candidate = resolve_target(record, request, frozen)
        result: Dict[str, Any] = {
            "status": frozen.get("result", {}).get("status") or "success",
            "errors": [],
            "source_path": frozen.get("source_label") or record.source_name,
            "meta": dict(frozen.get("result", {}).get("meta") or {}),
            "root_uri": root_uri,
            "temp_uri": temp_uri,
        }
        warnings = list(frozen.get("result", {}).get("warnings") or [])
        if warnings:
            result["warnings"] = warnings
        parse_result = SimpleNamespace(
            artifact_ref=ref,
            temp_dir_path=temp_root,
            source_format=frozen.get("source_format"),
            source_path=frozen.get("source_label") or record.source_name,
            meta=dict(frozen.get("source_provenance") or {}),
        )
        context_tree = SimpleNamespace(
            _candidate_uri=None,  # the committer reserves candidates itself
            _root_is_file=bool(frozen.get("root_is_file")),
        )
        staged = StagedParse(
            result=result,
            parse_result=parse_result,
            context_tree=context_tree,
            output_store=None,
            artifact_ref=ref,
            root_is_file=bool(frozen.get("root_is_file")),
            parse_failures=list(frozen.get("parse_failures") or []),
            kwargs=dict(frozen.get("kwargs") or {}),
        )
        return staged, candidate

    @staticmethod
    def _ingest_options(record: ApprovalRecord) -> IngestOptions:
        request = record.params.get("request") or {}
        return IngestOptions.from_search_tags(
            request.get("tags"),
            mode=str(request.get("tag_mode") or "replace"),
            metadata=request.get("metadata"),
            metadata_mode=str(request.get("metadata_mode") or "replace"),
        )

    async def _commit_source(
        self,
        record: ApprovalRecord,
        staged: StagedParse,
        ctx: RequestContext,
        *,
        lock: Optional[Dict[str, Any]],
        reserved: bool,
    ) -> Dict[str, Any]:
        """Phase 3.5 only; post-processing is returned deferred."""
        request = record.params.get("request") or {}
        return await self._processor._commit_staged_parse(
            staged,
            path=str(request.get("source") or record.source_name),
            ctx=ctx,
            summarize=bool(request.get("summarize", False)),
            acl=request.get("acl"),
            ingest_options=self._ingest_options(record),
            preacquired_lock=lock,
            defer_post_processing=True,
            prepared_resource=None,
            target_validator=(None if reserved else self._ensure_target_writable),
            target_was_reserved=reserved,
        )

    async def _post_process(
        self,
        record: ApprovalRecord,
        staged: StagedParse,
        source: Dict[str, Any],
        ctx: RequestContext,
    ) -> Dict[str, Any]:
        prepared = source.pop("_post_process", None)
        lock = source.pop("_resource_lock", None)
        if not isinstance(prepared, dict):
            if lock is not None:
                await self._release_quietly(lock)
            return {}
        request = record.params.get("request") or {}
        # finish_prepared_resource releases or hands off the lease on every path.
        return await self._processor.finish_prepared_resource(
            prepared,
            ctx=ctx,
            resource_lock=lock,
            summarize=bool(request.get("summarize", False)),
            build_index=bool(staged.kwargs.get("build_index", request.get("build_index", True))),
            processing_mode=normalize_processing_mode(
                staged.kwargs.get("processing_mode") or request.get("processing_mode")
            ),
            ingest_options=self._ingest_options(record),
        )

    async def _fail(self, record: ApprovalRecord, exc: BaseException) -> ApprovalRecord:
        logger.warning(
            "approval commit failed approval_id=%s error_type=%s",
            record.id,
            type(exc).__name__,
            exc_info=True,
        )
        return await self._store.transition(
            record.account_id,
            record.id,
            to=ApprovalStatus.COMMIT_FAILED,
            updates={"error": public_error(exc)},
        )

    async def _release_after_failure(
        self,
        record: ApprovalRecord,
        ctx: RequestContext,
        temp_root: str,
        lock: Optional[Dict[str, Any]],
        reserved: bool,
    ) -> None:
        """Best-effort cleanup; never raises, so the failure is always recorded."""
        try:
            await self._viking_fs.delete_temp(temp_root, ctx=ctx)
        except Exception as exc:
            logger.info("approval temp cleanup failed error_type=%s", type(exc).__name__)
        if lock is None:
            return
        try:
            if reserved and record.result_root_uri:
                await self._resources._cleanup_reserved_target_if_empty(
                    root_uri=record.result_root_uri, ctx=ctx, resource_lock=lock
                )
        except Exception as exc:
            logger.info("approval target cleanup failed error_type=%s", type(exc).__name__)
        await self._release_quietly(lock)

    async def _release_quietly(self, lock: Dict[str, Any]) -> None:
        try:
            await self._viking_fs._async_agfs.pathlock_release(lock)
        except Exception as exc:
            logger.info("approval lease release skipped error_type=%s", type(exc).__name__)


def resolve_target(
    record: ApprovalRecord, request: Dict[str, Any], frozen: Dict[str, Any]
) -> tuple[str, str]:
    """Return ``(root_uri, candidate)``: an exact target, or a name to reserve.

    - A name saved by an earlier attempt is reserved again (never merged into).
    - An approver's ``to`` override, or the submitter's exact ``to``, is exact;
      the submitter's own ``to`` uses the normalised name the parse resolved.
    - Otherwise the resolved name is a candidate for the unique-suffix rule.
    """
    hint = str(frozen.get("resolved_root_uri") or "")
    if record.result_root_uri:
        return record.result_root_uri, record.result_root_uri
    to = str(request.get("to") or "")
    if to and not is_content_root_uri(to, kind="resource"):
        if request.get("to_override"):
            return to, ""
        return (hint or to), ""
    if not hint:
        raise ValueError("Approval record has no target to commit to")
    return hint, hint


async def recover_approved_commits(
    store: ApprovalStore,
    committer: ApprovalCommitter,
    *,
    min_age_seconds: float = 0.0,
) -> int:
    """Finish records left ``approved`` or ``committing`` (crash, lost task, restart).

    Safe on every pod at once: each commit takes the per-record claim lock and
    re-checks the status under it. ``min_age_seconds`` skips decisions too
    recent to be abandoned, so the periodic sweep does not race a live commit.
    """
    from datetime import datetime, timezone

    from openviking.pyagfs.exceptions import AGFSNotFoundError

    agfs = committer._viking_fs._async_agfs
    try:
        accounts = await agfs.ls(ApprovalStore.ROOT_PREFIX)
    except AGFSNotFoundError:
        return 0
    now = datetime.now(timezone.utc)
    finished = 0
    for entry in accounts:
        account_id = str(entry.get("name") or "")
        if not entry.get("isDir"):
            continue
        try:
            records = await store.list(account_id)
        except Exception:
            continue
        for record in records:
            if record.status not in RECOVERABLE:
                continue
            decided = record.decided_at or record.created_at
            if (now - decided).total_seconds() < min_age_seconds:
                continue
            try:
                await committer.commit(account_id, record.id, allowed=RECOVERABLE)
                finished += 1
            except (ConflictError, ApprovalStateConflictError):
                continue
            except Exception as exc:
                logger.warning(
                    "approval recovery failed approval_id=%s error_type=%s",
                    record.id,
                    type(exc).__name__,
                )
    return finished
