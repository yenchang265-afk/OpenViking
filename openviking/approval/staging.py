# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Hold a parsed upload for approval instead of committing it.

``ResourceProcessor.process_resource`` calls :meth:`ApprovalHold.stage` with
the :class:`StagedParse` that would otherwise be committed. The parse artifact
(always an AGFS ``viking://temp`` tree for held uploads) is copied byte-for-byte
into the approval's private staging directory, so encrypted content stays
encrypted and the submitter cannot change it after review. The temp tree is
then deleted. Nothing reaches the permanent tree, the semantic queue or the
vector index.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, Mapping, Optional

from openviking.approval.errors import ApprovalQuotaExceededError
from openviking.approval.redaction import display_source, scalar_meta
from openviking.approval.store import ApprovalStore, new_approval_record
from openviking.config.account_config import AccountApprovalConfig
from openviking.observability.log_safety import safe_uri_for_log
from openviking.pyagfs.exceptions import AGFSNotFoundError
from openviking.server.identity import RequestContext
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

PENDING_APPROVAL_STATUS = "pending_approval"

UriToPath = Callable[[str, RequestContext], str]
CleanupArtifact = Callable[[Any, RequestContext], Awaitable[None]]


# Parse metadata that describes where an upload came from. The approval commit
# indexes it as source provenance; nothing else from the metadata is frozen.
_PROVENANCE_KEYS = (
    "source_kind",
    "original_filename",
    "repo_name",
    "repo_ref",
    "repo_commit",
    "resolved_head_sha",
)


def _source_provenance(parse_result: Any) -> Dict[str, str]:
    provenance: Dict[str, str] = {}
    for name in ("meta", "source_meta"):
        meta = getattr(parse_result, name, None)
        if isinstance(meta, Mapping):
            provenance.update(
                (key, meta[key]) for key in _PROVENANCE_KEYS if isinstance(meta.get(key), str)
            )
    return provenance


@dataclass(frozen=True)
class ApprovalHold:
    """Everything needed to stage one upload and later finish it on approval.

    ``request`` holds the frozen, secret-free ingestion parameters that the
    approval commit replays (target, tags, ACL, processing flags, ...).
    """

    store: ApprovalStore
    agfs: Any
    policy: AccountApprovalConfig
    uri_to_path: UriToPath
    cleanup_artifact: CleanupArtifact
    origin: str
    request: Dict[str, Any]
    kind: str = "resource"
    task_id: str = ""
    source_name: str = ""
    requested_target: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    async def stage(self, staged: Any, ctx: RequestContext) -> Dict[str, Any]:
        """Move ``staged`` into approval staging and return the pending result."""
        from openviking.utils.resource_processor import ResourceProcessor

        artifact_ref = ResourceProcessor._ensure_parse_artifact_ref(staged.parse_result)
        if artifact_ref.backend != "agfs":
            await self._cleanup_quietly(staged, ctx)
            raise RuntimeError("Approval staging needs an AGFS parse artifact")
        result = staged.result
        try:
            source = self.uri_to_path(artifact_ref.root, ctx)
            byte_size, file_count = await self._measure(source)
            await self._check_quota(ctx.account_id, byte_size)
            record = new_approval_record(
                account_id=ctx.account_id,
                submitter_user_id=ctx.user.user_id,
                kind=self.kind,
                origin=self.origin,
                source_name=display_source(self.source_name or result.get("source_path")),
                requested_target=self.requested_target or str(result.get("root_uri") or ""),
                params={
                    "request": dict(self.request),
                    "staged": self._freeze(staged, artifact_ref),
                    # The approval commit runs as the submitter, never the approver.
                    "submitter": {
                        "role": str(ctx.role),
                        "group_ids": list(getattr(ctx, "group_ids", None) or []),
                    },
                    **self.extra,
                },
                byte_size=byte_size,
                file_count=file_count,
                ttl_days=self.policy.ttl_days,
                task_id=self.task_id,
            )
        except BaseException:
            await self._cleanup_quietly(staged, ctx)
            raise
        record_dir = self.store.record_dir(record.account_id, record.id)
        try:
            await self.store.mark_created(record.account_id, record.id)
            staging = self.store.staging_path(record.account_id, record.id)
            await self.agfs.ensure_parent_dirs(staging)
            await self.agfs.cp(
                source,
                staging,
                recursive=True,
                fs_ctx={"account_id": ctx.account_id},
                allow_same_mount_fast_path=True,
            )
            await self.store.create(record)
        except BaseException:
            await self._remove_quietly(record_dir)
            await self._cleanup_quietly(staged, ctx)
            raise
        await self._cleanup_quietly(staged, ctx)
        return self._pending_result(record, result)

    # -- helpers ---------------------------------------------------------------

    async def _measure(self, root: str) -> tuple[int, int]:
        """Return ``(total_bytes, visible_file_count)`` of a raw AGFS tree."""
        from openviking.utils.resource_processor import _PARSE_ARTIFACT_INTERNAL_NAMES

        total = 0
        count = 0
        pending = [root]
        while pending:
            directory = pending.pop()
            for entry in await self.agfs.ls(directory):
                name = str(entry.get("name") or "")
                if name in {"", ".", ".."}:
                    continue
                child = f"{directory.rstrip('/')}/{name}"
                if entry.get("isDir"):
                    pending.append(child)
                else:
                    # Quota counts every byte; the file count shows what reviewers see.
                    total += int(entry.get("size") or 0)
                    if name not in _PARSE_ARTIFACT_INTERNAL_NAMES:
                        count += 1
        return total, count

    async def _check_quota(self, account_id: str, incoming: int) -> None:
        pending = await self.store.pending_bytes(account_id)
        limit = self.policy.max_pending_bytes
        if pending + incoming > limit:
            raise ApprovalQuotaExceededError(pending, incoming, limit)

    @staticmethod
    def _freeze(staged: Any, artifact_ref: Any) -> Dict[str, Any]:
        """Serialise what the approval commit needs to rebuild a StagedParse.

        ``resolved_root_uri`` is only a hint: the commit resolves the target again
        from the frozen request ``to``/``parent`` so auto-named uploads keep the
        unique-suffix rule. Source strings are stored in display form only.
        """
        parse_result = staged.parse_result
        context_tree = staged.context_tree
        result = staged.result
        return {
            "artifact_ref": artifact_ref.to_dict(),
            "resolved_root_uri": result.get("root_uri"),
            "temp_uri": result.get("temp_uri"),
            "candidate_uri": getattr(context_tree, "_candidate_uri", None),
            "root_is_file": bool(staged.root_is_file),
            "source_format": getattr(parse_result, "source_format", None),
            "source_provenance": _source_provenance(parse_result),
            "source_label": display_source(getattr(parse_result, "source_path", None)),
            "temp_dir_path": getattr(parse_result, "temp_dir_path", None),
            "parse_failures": list(staged.parse_failures),
            "result": {
                "status": result.get("status"),
                "errors": list(result.get("errors") or []),
                "warnings": list(result.get("warnings") or []),
                "meta": scalar_meta(result.get("meta")),
            },
            "kwargs": {
                key: staged.kwargs[key]
                for key in ("build_index", "processing_mode", "create_parent", "parse_mode")
                if key in staged.kwargs
            },
        }

    @staticmethod
    def _pending_result(record: Any, result: Dict[str, Any]) -> Dict[str, Any]:
        pending: Dict[str, Any] = {
            "status": PENDING_APPROVAL_STATUS,
            "approval_id": record.id,
            "expires_at": record.expires_at.isoformat(),
            "requested_target": record.requested_target,
            "source_path": display_source(result.get("source_path")),
            "errors": [],
        }
        if result.get("warnings"):
            pending["warnings"] = list(result["warnings"])
        if result.get("import_complete") is False:
            pending["import_complete"] = False
        if result.get("failed_files"):
            pending["failed_files"] = list(result["failed_files"])
        return pending

    async def _cleanup_quietly(self, staged: Any, ctx: RequestContext) -> None:
        try:
            await self.cleanup_artifact(staged, ctx)
        except Exception as exc:
            root = getattr(getattr(staged, "artifact_ref", None), "root", "")
            logger.info(
                "approval temp cleanup failed root=%s error_type=%s",
                safe_uri_for_log(str(root)),
                type(exc).__name__,
            )

    async def _remove_quietly(self, path: str) -> None:
        try:
            await self.agfs.rm(path, recursive=True, force=True, auto_pathlock=False)
        except AGFSNotFoundError:
            pass
        except Exception as exc:
            logger.info("approval staging rollback failed error_type=%s", type(exc).__name__)


def is_pending_approval(result: Optional[Dict[str, Any]]) -> bool:
    """Whether an ingestion result is a held (not committed) upload."""
    return bool(result) and result.get("status") == PENDING_APPROVAL_STATUS
