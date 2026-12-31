# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""
Preset directory structure definitions for OpenViking.

OpenViking uses a virtual filesystem where all directories are data records.
This module defines the preset directory structure that is created on initialization.
"""

import asyncio
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Sequence

from openviking.core.context import Context, Vectorize
from openviking.core.namespace import (
    BUCKET_ROOT_URIS,
    canonical_user_root,
    context_type_for_uri,
    is_session_uri,
    user_space_fragment,
)
from openviking.observability.log_safety import safe_uri_for_log
from openviking.privacy.data_policy import ensure_global_policy_file
from openviking.server.config import UserConfigDefaults
from openviking.server.identity import RequestContext, Role
from openviking.session.memory.agent_file import ensure_agent_file
from openviking.storage.abstract_overview import AbstractOverviewFormatError, body_for_preview
from openviking.storage.queuefs.embedding_msg_converter import EmbeddingMsgConverter
from openviking.storage.vector_ids import vector_record_id

if TYPE_CHECKING:
    from openviking.storage import VikingDBManager
    from openviking.storage.viking_fs import VikingFS
    from openviking.system_assets.sync import SystemAssetSynchronizer

from openviking.storage.errors import LockAcquisitionError, ResourceBusyError
from openviking_cli.exceptions import InvalidArgumentError, NotFoundError
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

# Backoff between directory-init attempts that hit a peer's PathLock (~6 s total).
_LOCK_RETRY_DELAYS: tuple[float, ...] = (0.1, 0.3, 0.8, 1.6, 3.2)


def _is_lock_conflict(exc: BaseException) -> bool:
    """True when ``exc`` or an exception it wraps is a PathLock conflict."""
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        if isinstance(current, (LockAcquisitionError, ResourceBusyError)):
            return True
        seen.add(id(current))
        current = current.__cause__ or current.__context__
    return False


@dataclass
class DirectoryDefinition:
    """Directory definition."""

    path: str  # Relative path, e.g., "memory/identity"
    abstract: str  # L0 summary
    overview: str  # L1 description
    children: List["DirectoryDefinition"] = field(default_factory=list)


@dataclass(frozen=True)
class _DirectoryTarget:
    uri: str
    parent_uri: Optional[str]
    definition: DirectoryDefinition
    scope: str
    ctx: RequestContext


# Preset directory trees, keyed by their namespace path.
PRESET_DIRECTORIES: Dict[str, DirectoryDefinition] = {
    "user": DirectoryDefinition(
        path="",
        abstract="User scope. Stores user's long-term memory, persisted across sessions.",
        overview="User-level persistent data storage for building user profiles and managing private memories.",
        children=[
            DirectoryDefinition(
                path="memories",
                abstract="User's long-term memory storage. Contains memory types like preferences, entities, events, managed hierarchically by type.",
                overview="Use this directory to access user's personalized memories. Contains three main categories: "
                "1) preferences-user preferences, 2) entities-entity memories, 3) events-event records.",
                children=[
                    DirectoryDefinition(
                        path="preferences",
                        abstract="User's personalized preference memories. Stores preferences by topic (communication style, code standards, domain interests, etc.), "
                        "one subdirectory per preference type, same-type preferences can be appended.",
                        overview="Access when adjusting output style, following user habits, or providing personalized services. "
                        "Examples: user prefers concise communication, code needs type annotations, focus on certain tech domains. "
                        "Preferences organized by topic, same-type preferences aggregated in same subdirectory.",
                    ),
                    DirectoryDefinition(
                        path="entities",
                        abstract="Entity memories from user's world. Each entity has its own subdirectory, including projects, people, concepts, etc. "
                        "Entities are important objects in user's world, can append additional information.",
                        overview="Access when referencing user-related projects, people, concepts. "
                        "Examples: OpenViking project, colleague Zhang San, certain technical concept. "
                        "Each entity stored independently, can append updates.",
                    ),
                    DirectoryDefinition(
                        path="events",
                        abstract="User's event records. Each event has its own subdirectory, recording important events, decisions, milestones, etc. "
                        "Events are time-independent, historical records not updated.",
                        overview="Access when reviewing user history, understanding event context, or tracking user progress. "
                        "Examples: decided to refactor memory system, completed a project, attended an event. "
                        "Events are historical records, not updated once created.",
                    ),
                    DirectoryDefinition(
                        path="cases",
                        abstract="User's case memories. Stores concrete problem contexts and resolutions learned from sessions.",
                        overview="Access when handling similar future problems. Cases are specific examples, separate from reusable patterns.",
                    ),
                    DirectoryDefinition(
                        path="trajectories",
                        abstract="User's execution trajectory records. Stores end-to-end task execution traces when trajectory memory is enabled.",
                        overview="Access when reviewing how a previous task was executed.",
                    ),
                    DirectoryDefinition(
                        path="experiences",
                        abstract="User's generalized experience memories distilled from execution trajectories.",
                        overview="Access when applying lessons learned from repeated execution trajectories.",
                    ),
                ],
            ),
            DirectoryDefinition(
                path="resources",
                abstract="User-owned resource storage. Contains private documents and knowledge resources owned by the current User.",
                overview="Use this directory for resources scoped to the current User. Project and document directories are created lazily as content is added.",
            ),
            DirectoryDefinition(
                path="privacy",
                abstract="User privacy config root. Stores user-scoped sensitive configuration snapshots by category and target key.",
                overview="Use this directory to access privacy-managed configuration values such as skill secrets. Concrete category and target-key subdirectories are created lazily by the privacy config service.",
            ),
            DirectoryDefinition(
                path="peers",
                abstract="User peer memory root. Stores the current User's long-term memory about stable interaction peers.",
                overview="Use this directory when the current User needs to distinguish long-term interaction objects such as visitors, teammates, or external contacts. Peer directories are created lazily from session peer_id values.",
            ),
            DirectoryDefinition(
                path="skills",
                abstract="User skill registry. Uses Claude Skills protocol format, flat storage of callable skill definitions owned by the current User.",
                overview="Access when the current User or a proxy acting with the current User's API key needs to execute specific tasks. Skills categorized by tags, "
                "should retrieve relevant skills before executing tasks, select most appropriate skill to execute.",
            ),
            DirectoryDefinition(
                path="tools",
                abstract="User-private tool configuration for agent capabilities.",
                overview="Stores tool integration definitions owned by the current User, "
                "such as MCP server tool catalogs. Shared tools remain under "
                "viking://agent/tools.",
            ),
            DirectoryDefinition(
                path="sessions",
                abstract="User session registry. Stores conversation state, live messages, tool outputs, and session history owned by the current User.",
                overview="Use this directory to inspect or migrate user-owned session records. Session entries are created lazily when sessions are started.",
            ),
        ],
    ),
    "resources": DirectoryDefinition(
        path="",
        abstract="Resources scope. Independent knowledge and resource storage, not bound to specific account or Agent.",
        overview="Globally shared resource storage, organized by project/topic. "
        "The assets directory stores files referenced by resources; users create project directories as needed.",
        children=[
            DirectoryDefinition(
                path="assets",
                abstract="Shared asset library for files referenced by resources.",
                overview="Stores images and other assets referenced by resource documents. "
                "The directory is shared across projects.",
            ),
        ],
    ),
    "agent": DirectoryDefinition(
        path="",
        abstract="Shared agent capabilities and configuration available across the account.",
        overview="Stores account-wide skill and tool definitions in the skills and tools directories.",
        children=[
            DirectoryDefinition(
                path="skills",
                abstract="Shared skill registry. Stores callable skill definitions available across the account.",
                overview="Use this directory for skills shared by users in the same account. "
                "Each skill is stored in its own directory using the SKILL.md format. "
                "User-private skills remain under viking://user/{user_id}/skills.",
            ),
            DirectoryDefinition(
                path="tools",
                abstract="Shared tool configuration for agent capabilities.",
                overview="Stores tool integration definitions, organized by protocol or "
                "provider, such as MCP server configurations.",
            ),
        ],
    ),
}


def _immutable_preset_directory_uris() -> set[str]:
    """Return namespace roots and every directory materialized from presets."""
    protected = {
        "viking://resources",
        "viking://agent",
        "viking://system",
        "viking://system/example-skills",
        "viking://user",
    }

    def add_tree(root: str, definition: DirectoryDefinition) -> None:
        for child in definition.children:
            uri = f"{root}/{child.path}".rstrip("/")
            protected.add(uri)
            add_tree(uri, child)

    for scope in ("resources", "agent"):
        add_tree(f"viking://{scope}", PRESET_DIRECTORIES[scope])
    return protected


def is_preset_directory_uri(uri: str) -> bool:
    """Check whether a URI names an immutable built-in directory."""
    normalized = uri.rstrip("/")
    if normalized in _immutable_preset_directory_uris():
        return True

    parts = normalized.removeprefix("viking://").split("/")
    if len(parts) < 2 or parts[0] != "user":
        return False

    relative = parts[2:]
    if not relative:
        return True

    def contains_path(definition: DirectoryDefinition, target: tuple[str, ...], prefix: tuple[str, ...] = ()) -> bool:
        for child in definition.children:
            child_path = prefix + tuple(child.path.split("/"))
            if child_path == target or contains_path(child, target, child_path):
                return True
        return False

    return contains_path(PRESET_DIRECTORIES["user"], tuple(relative))


class DirectoryInitializer:
    """Initialize preset directory structure."""

    def __init__(
        self,
        vikingdb: "VikingDBManager",
        viking_fs: Optional["VikingFS"] = None,
        system_asset_synchronizer: Optional["SystemAssetSynchronizer"] = None,
        user_config_defaults: Optional[UserConfigDefaults] = None,
    ):
        self.vikingdb = vikingdb
        self._viking_fs = viking_fs
        self._system_asset_synchronizer = system_asset_synchronizer
        self.user_config_defaults = (
            user_config_defaults if user_config_defaults is not None else UserConfigDefaults()
        )

    def _get_viking_fs(self) -> "VikingFS":
        if self._viking_fs is not None:
            return self._viking_fs
        from openviking.storage.viking_fs import get_viking_fs

        return get_viking_fs()

    async def initialize_account_workspace(
        self,
        ctx: RequestContext,
        *,
        sync_system_assets: bool = True,
        lease_ref: Any = None,
    ) -> tuple[int, int]:
        """Initialize account and first-user preset directories as one batch."""
        if sync_system_assets and self._system_asset_synchronizer is not None:
            await self._system_asset_synchronizer.sync(ctx, lease_ref=lease_ref)
        account_roots, account_children = self._account_directory_targets(ctx)
        user_root, user_children = self._user_directory_targets(ctx)
        created = await self._initialize_directory_trees(
            (*account_roots, user_root),
            (*account_children, *user_children),
            lease_ref=lease_ref,
        )
        await self._initialize_bucket_roots(ctx, lease_ref=lease_ref)
        memory_count = await self._initialize_user_contents(
            user_root, _created_root(created, user_root), lease_ref=lease_ref
        )
        user_count = sum(target.scope == "user" for target in created)
        return len(created) - user_count, user_count + memory_count

    async def initialize_account_directories(self, ctx: RequestContext) -> int:
        """Initialize account-shared roots and their preset first-level directories.

        ``viking://user`` is the container of user spaces, not a space itself.
        Its concrete metadata belongs to ``viking://user/{user_id}`` and is
        created by ``initialize_user_directories``.
        """
        if self._system_asset_synchronizer is not None:
            await self._system_asset_synchronizer.sync(ctx)
        roots, children = self._account_directory_targets(ctx)
        created = len(await self._initialize_directory_trees(roots, children))
        await self._initialize_bucket_roots(ctx)
        return created

    async def _initialize_bucket_roots(
        self, ctx: RequestContext, *, lease_ref: Any = None
    ) -> None:
        """Ensure the account-level buckets container exists without L0/L1 vectors."""
        viking_fs = self._get_viking_fs()
        for uri in BUCKET_ROOT_URIS:
            try:
                existing = await viking_fs.stat_raw(uri, ctx=ctx)
            except (FileNotFoundError, NotFoundError):
                await viking_fs.mkdir(
                    uri, exist_ok=True, ctx=replace(ctx, role=Role.ROOT), lease_ref=lease_ref
                )
            else:
                if not existing.get("isDir", False):
                    raise InvalidArgumentError(f"Expected a bucket directory at {uri}")

    async def initialize_user_directories(
        self, ctx: RequestContext, *, lease_ref: Any = None
    ) -> int:
        """Provision the user workspace and return the number of directories initialized."""
        if "user" not in PRESET_DIRECTORIES:
            return 0
        user_root, user_children = self._user_directory_targets(ctx)
        created = await self._initialize_directory_trees(
            (user_root,), user_children, lease_ref=lease_ref
        )
        memory_count = await self._initialize_user_contents(
            user_root, _created_root(created, user_root), lease_ref=lease_ref
        )
        return len(created) + memory_count

    async def _initialize_user_contents(
        self, user_root: _DirectoryTarget, root_created: bool, *, lease_ref: Any = None
    ) -> int:
        """Write the user's starter files and count the provisioned memory directories.

        Memory directories are preset, so VikingFS serves them without storing
        anything; memory updates index the summaries derived from their content.
        """
        ctx = user_root.ctx
        memory_directories = sum(len(parent.children) for parent in user_root.definition.children)
        viking_fs = self._get_viking_fs()
        await ensure_agent_file(viking_fs, ctx, lease_ref=lease_ref)
        if self.user_config_defaults.preset_global_policy:
            await ensure_global_policy_file(
                viking_fs,
                ctx,
                language=self.user_config_defaults.global_policy_language,
                lease_ref=lease_ref,
            )
        return memory_directories if root_created else 0

    async def _initialize_directory_trees(
        self,
        roots: Sequence[_DirectoryTarget],
        children: Sequence[_DirectoryTarget],
        *,
        lease_ref: Any = None,
    ) -> list[_DirectoryTarget]:
        """Initialize roots before children and index successful writes as one batch."""
        results = await asyncio.gather(
            *(self._ensure_agfs_directory(target, lease_ref=lease_ref) for target in roots),
            return_exceptions=True,
        )
        created, error = self._partition_directory_results(results)
        if error is None:
            stored = [target for target in children if not _is_virtual_directory(target)]
            results = await asyncio.gather(
                *(self._ensure_agfs_directory(target, lease_ref=lease_ref) for target in stored),
                return_exceptions=True,
            )
            created_children, error = self._partition_directory_results(results)
            created.extend(created_children)
            if error is None:
                created.extend(await self._provision_virtual_directories(children, created))
        await self._ensure_directory_l0_l1_vectors(created)
        if error is not None:
            raise error
        return created

    async def _provision_virtual_directories(
        self, children: Sequence[_DirectoryTarget], created: Sequence[_DirectoryTarget]
    ) -> list[_DirectoryTarget]:
        """Preset subdirectories of scope roots created in this batch, for vector seeding.

        They are not written: VikingFS serves preset directories from code.
        Their vectors use any stored summary, otherwise the built-in text.
        """
        new_roots = {target.uri for target in created if not _is_virtual_directory(target)}
        targets = [
            target
            for target in children
            if _is_virtual_directory(target) and target.parent_uri in new_roots
        ]
        return list(await asyncio.gather(*(self._with_stored_texts(t) for t in targets)))

    async def _with_stored_texts(self, target: _DirectoryTarget) -> _DirectoryTarget:
        viking_fs = self._get_viking_fs()
        texts = {}
        for name, default in (
            ("abstract", target.definition.abstract),
            ("overview", target.definition.overview),
        ):
            try:
                raw = await viking_fs.read_file(f"{target.uri}/.{name}.md", ctx=target.ctx)
                texts[name] = body_for_preview(raw)
            except (FileNotFoundError, NotFoundError, AbstractOverviewFormatError):
                texts[name] = default
        return replace(target, definition=replace(target.definition, **texts))

    @staticmethod
    def _account_directory_targets(
        ctx: RequestContext,
    ) -> tuple[list[_DirectoryTarget], list[_DirectoryTarget]]:
        roots = []
        children = []
        for scope in ("resources", "agent"):
            uri = f"viking://{scope}"
            tree = PRESET_DIRECTORIES[scope]
            roots.append(
                _DirectoryTarget(
                    uri=uri,
                    parent_uri=None,
                    definition=tree,
                    scope=scope,
                    ctx=ctx,
                )
            )
            children.extend(
                _DirectoryTarget(
                    uri=f"{uri}/{child.path}",
                    parent_uri=uri,
                    definition=child,
                    scope=scope,
                    ctx=ctx,
                )
                for child in tree.children
            )
        return roots, children

    @staticmethod
    def _user_directory_targets(
        ctx: RequestContext,
    ) -> tuple[_DirectoryTarget, list[_DirectoryTarget]]:
        # Preset initialization is a server-controlled write to the current
        # user's own root and first-level directories. Actor-peer view must
        # still protect peer subtrees during normal filesystem mutations, but
        # it must not prevent a fresh user from creating the container that
        # owns those subtrees in the first place.
        initialization_ctx = replace(ctx, actor_peer_id=None)
        user_tree = PRESET_DIRECTORIES["user"]
        user_root_uri = canonical_user_root(initialization_ctx)
        root = _DirectoryTarget(
            uri=user_root_uri,
            parent_uri="viking://user",
            definition=user_tree,
            scope="user",
            ctx=initialization_ctx,
        )
        children = [
            _DirectoryTarget(
                uri=f"{user_root_uri}/{child.path}",
                parent_uri=user_root_uri,
                definition=child,
                scope="user",
                ctx=initialization_ctx,
            )
            for child in user_tree.children
        ]
        return root, children

    @staticmethod
    def _partition_directory_results(
        results: Sequence[_DirectoryTarget | None | BaseException],
    ) -> tuple[list[_DirectoryTarget], Optional[BaseException]]:
        """Keep successful concurrent writes while preserving the first failure."""
        created_targets = []
        first_error = None
        for result in results:
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, BaseException):
                if first_error is None:
                    first_error = result
            elif result is not None:
                created_targets.append(result)
        return created_targets, first_error

    async def _ensure_agfs_directory(
        self, target: _DirectoryTarget, *, lease_ref: Any = None
    ) -> _DirectoryTarget | None:
        """Fill missing L0/L1 files, preserving stored text for vector initialization.

        Several instances can initialize the same account at once (a fleet
        starting on an empty namespace). A PathLock conflict means a peer is
        writing this directory, so back off, re-read, and write only what is
        still missing.
        """
        for delay in (*_LOCK_RETRY_DELAYS, None):
            metadata = await self._read_directory_metadata(target)
            if metadata is None:
                return None
            contents, missing = metadata
            try:
                await self._get_viking_fs().write_context(
                    uri=target.uri,
                    **missing,
                    is_leaf=False,
                    ctx=target.ctx,
                    lease_ref=lease_ref,
                )
            except Exception as exc:
                if delay is None or not _is_lock_conflict(exc):
                    raise
                logger.info(
                    "[VikingFS] Directory %s is locked by another writer; retrying in %.2fs",
                    target.uri,
                    delay,
                )
                await asyncio.sleep(delay)
                continue
            return replace(target, definition=replace(target.definition, **contents))
        return None

    async def _read_directory_metadata(
        self, target: _DirectoryTarget
    ) -> tuple[dict[str, str], dict[str, str]] | None:
        """Return stored-or-default L0/L1 text and the missing part, or None to skip."""
        viking_fs = self._get_viking_fs()
        contents = {}
        missing = {}
        defaults = (
            ("abstract", target.definition.abstract),
            ("overview", target.definition.overview),
        )
        results = await asyncio.gather(
            *(
                viking_fs.read_file(f"{target.uri}/.{name}.md", ctx=target.ctx)
                for name, _ in defaults
            ),
            return_exceptions=True,
        )
        try:
            for (name, default), raw in zip(defaults, results, strict=True):
                if isinstance(raw, (FileNotFoundError, NotFoundError)):
                    contents[name] = default
                    missing[name] = contents[name]
                elif isinstance(raw, BaseException):
                    raise raw
                else:
                    contents[name] = body_for_preview(raw)
        except AbstractOverviewFormatError as exc:
            logger.info(
                "directory metadata invalid; preserving existing contents uri=%s account_id=%s error_type=%s",
                safe_uri_for_log(target.uri),
                target.ctx.account_id,
                type(exc).__name__,
                extra={
                    "degraded": True,
                    "account_id": target.ctx.account_id,
                    "error_type": type(exc).__name__,
                },
            )
            return None
        if not missing:
            logger.debug("directory metadata already exists uri=%s", safe_uri_for_log(target.uri))
            return None
        logger.debug(
            "creating directory metadata uri=%s scope=%s",
            safe_uri_for_log(target.uri),
            target.scope,
        )
        return contents, missing

    async def _ensure_directory_l0_l1_vectors(self, targets: list[_DirectoryTarget]) -> None:
        """Seed missing L0/L1 records after one batch existence read."""
        vector_targets = [
            (target, level, vector_text)
            for target in targets
            if not is_session_uri(target.uri)
            for level, vector_text in (
                (0, target.definition.abstract),
                (1, target.definition.overview),
            )
        ]
        if not vector_targets:
            return

        record_ids = [
            vector_record_id(target.ctx.account_id, target.uri, level)
            for target, level, _vector_text in vector_targets
        ]
        existing = await self.vikingdb.get(record_ids, ctx=vector_targets[0][0].ctx)
        existing_ids = {record.get("id") for record in existing if record.get("id")}

        messages = []
        for record_id, (target, level, vector_text) in zip(record_ids, vector_targets, strict=True):
            if record_id in existing_ids:
                continue
            context = Context(
                uri=target.uri,
                parent_uri=target.parent_uri,
                is_leaf=False,
                context_type=context_type_for_uri(target.uri),
                abstract=target.definition.abstract,
                level=level,
                user=target.ctx.user,
                account_id=target.ctx.account_id,
                owner_space=self._owner_space_for_scope(scope=target.scope, ctx=target.ctx),
            )
            context.set_vectorize(Vectorize(text=vector_text))
            emb_msg = EmbeddingMsgConverter.from_context(context)
            if emb_msg:
                messages.append(emb_msg)
        await asyncio.gather(
            *(self.vikingdb.enqueue_embedding_msg(message) for message in messages)
        )

    @staticmethod
    def _owner_space_for_scope(scope: str, ctx: RequestContext) -> str:
        if scope in {"user", "session"}:
            return user_space_fragment(ctx)
        return ""


def _is_virtual_directory(target: _DirectoryTarget) -> bool:
    """Preset directories below a scope root are served by VikingFS, never stored.

    Scope roots are ``viking://agent``, ``viking://resources`` (no parent) and
    each ``viking://user/{user}`` (parent ``viking://user``).
    """
    return target.parent_uri is not None and target.parent_uri != "viking://user"


def _created_root(created: Sequence[_DirectoryTarget], user_root: _DirectoryTarget) -> bool:
    return any(target.uri == user_root.uri for target in created)


def preset_directory_uris(ctx: RequestContext) -> frozenset[str]:
    """URIs of the preset directories whose boilerplate L0/L1 is vectorized for ``ctx``."""
    account_roots, account_children = DirectoryInitializer._account_directory_targets(ctx)
    user_root, user_children = DirectoryInitializer._user_directory_targets(ctx)
    targets = (*account_roots, *account_children, user_root, *user_children)
    return frozenset(target.uri for target in targets)
