# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Account-scoped runtime configuration model.

``AccountConfig`` contains Account-owned configuration; ``OpenVikingConfig``
contains Cluster-owned configuration. They are independent models.

Some existing fields still declare the deprecated ``RuntimeField.fallback``
compatibility behavior. It can only select a complete Cluster section when the
Account section is absent. New defaults and any field-level composition belong
in business resolvers, not in this model or the generic configuration manager.

VLM and vector business resolvers use Cluster resources when Account bindings
are absent. Account creation validates the resulting effective resources before
writing identities. Explicit Account bindings retain their own model-service
identity and credentials.
"""

from __future__ import annotations

from typing import ClassVar, Dict, List, Literal, Optional

from pydantic import BaseModel, field_validator, model_validator

from openviking.config.account_vector import AccountEmbeddingConfig, AccountVectorDBConfig
from openviking.core.identifiers import validate_user_id
from openviking.models.vlm.registry import is_valid_provider
from openviking_cli.utils.config.agent_evolution_config import AgentEvolutionConfig
from openviking_cli.utils.config.github_config import GitHubConfig
from openviking_cli.utils.config.runtime_field import RuntimeField
from openviking_cli.utils.config.ttl_config import TTLConfig
from openviking_cli.utils.config.vlm_config import VLMConfig, VLMCredential


class AccountAclSettings(BaseModel):
    """Account-scoped ACL switch."""

    enabled: bool = RuntimeField(default=False)


MAX_MCP_TOOL_NAME_LENGTH = 128


class AccountMcpToolsConfig(BaseModel):
    """Per-User MCP tool allowlists set by an ADMIN or ROOT.

    A User without an entry may use every tool. An entry lists the only tools
    that User may list and call on ``/mcp``; an empty list allows none.
    Tool names are checked against the live catalog by the admin API.
    """

    users: Dict[str, List[str]] = RuntimeField(default_factory=dict)

    @field_validator("users")
    @classmethod
    def validate_users(cls, value: Dict[str, List[str]]) -> Dict[str, List[str]]:
        normalized: Dict[str, List[str]] = {}
        for user_id, tools in value.items():
            error = validate_user_id(user_id)
            if error:
                raise ValueError(error)
            for name in tools:
                if not name.strip():
                    raise ValueError(f"mcp_tools.users.{user_id} has a blank tool name")
                if len(name) > MAX_MCP_TOOL_NAME_LENGTH:
                    raise ValueError(
                        f"mcp_tools.users.{user_id} tool names must not exceed "
                        f"{MAX_MCP_TOOL_NAME_LENGTH} characters"
                    )
            normalized[user_id] = sorted(set(tools))
        return normalized


MAX_APPROVAL_EXEMPT_USERS = 1000


class AccountApprovalConfig(BaseModel):
    """Approve-before-persist policy for uploaded context.

    When enabled, uploads by gated users are parsed into a private staging
    area and become permanent only after an ADMIN or ROOT approves them.
    ROOT is never gated. ``scope="non_admin"`` gates every role except ADMIN
    and ROOT; ``scope="all"`` also gates ADMIN.
    """

    enabled: bool = RuntimeField(default=False)
    scope: Literal["all", "non_admin"] = RuntimeField(default="non_admin")
    exempt_users: List[str] = RuntimeField(default_factory=list)
    gated_kinds: List[Literal["resource", "skill"]] = RuntimeField(
        default_factory=lambda: ["resource", "skill"]
    )
    watch_refresh: Literal["auto", "gate"] = RuntimeField(default="auto")
    allow_self_approval: bool = RuntimeField(default=False)
    ttl_days: int = RuntimeField(default=7, ge=1, le=90)
    max_pending_bytes: int = RuntimeField(default=5 * 1024**3, gt=0)

    @field_validator("exempt_users")
    @classmethod
    def validate_exempt_users(cls, value: List[str]) -> List[str]:
        if len(value) > MAX_APPROVAL_EXEMPT_USERS:
            raise ValueError(
                f"approval.exempt_users must not exceed {MAX_APPROVAL_EXEMPT_USERS} entries"
            )
        for user_id in value:
            error = validate_user_id(user_id)
            if error:
                raise ValueError(error)
        return sorted(set(value))

    @field_validator("gated_kinds")
    @classmethod
    def normalize_gated_kinds(cls, value: List[str]) -> List[str]:
        return sorted(set(value))


class AccountMemoryConfig(BaseModel):
    """Account-owned SessionCommit long-term extraction switch."""

    extraction_enabled: bool = RuntimeField(default=True)


class AccountParserApiConfig(BaseModel):
    """Account-owned external parser identity; operational settings are Cluster-owned."""

    api_key: str = RuntimeField(min_length=1, repr=False)

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("api_key must not be blank")
        return value


class AccountVLMConfig(BaseModel):
    """Account-owned VLM settings consumed by the VLM business resolver.

    ``to_vlm_config`` explicitly composes selected Cluster runtime behavior
    with Account-owned model-service identity. This is a VLM rule, not generic
    configuration inheritance. New endpoint or credential fields must be added
    to the exclusion set when they are introduced.
    """

    _ACCOUNT_OWNED_MODEL_SERVICE_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {
            "backup",
            "model",
            "api_key",
            "forward_api_key",
            "api_base",
            "provider",
            "backend",
            "providers",
            "default_provider",
            "api_version",
            "extra_headers",
            "extra_request_body",
            "credentials",
        }
    )

    model: str = RuntimeField(min_length=1)
    credentials: List[VLMCredential] = RuntimeField(min_length=1)
    timeout: Optional[float] = RuntimeField(default=None, gt=0)

    def to_vlm_config(self, cluster_vlm: Optional[VLMConfig] = None) -> VLMConfig:
        """Build an isolated VLM config with Cluster-owned runtime behavior."""
        values = {}
        if cluster_vlm is not None:
            values.update(
                cluster_vlm.model_dump(
                    mode="python",
                    exclude=self._ACCOUNT_OWNED_MODEL_SERVICE_FIELDS,
                )
            )
        values.update(self.model_dump(mode="python", exclude_none=True))
        return VLMConfig.model_validate(values)

    @model_validator(mode="after")
    def validate_model_service(self) -> "AccountVLMConfig":
        """Reject incomplete credentials without consulting Cluster config."""
        if not self.model.strip():
            raise ValueError("model is required for Account VLM")
        for index, credential in enumerate(self.credentials):
            provider = credential.provider.strip().lower() if credential.provider else ""
            if not provider:
                raise ValueError(f"credentials[{index}].provider is required for Account VLM")
            if not is_valid_provider(provider):
                raise ValueError(
                    f"credentials[{index}].provider '{credential.provider}' is not supported"
                )
            credential.provider = provider
            for field_name in ("model", "api_key", "api_base", "api_version"):
                value = getattr(credential, field_name)
                if value is not None and not value.strip():
                    raise ValueError(f"credentials[{index}].{field_name} must not be blank")
        self.to_vlm_config()
        return self


class AccountConfig(BaseModel):
    """Configuration owned by one Account.

    Optional sections are simply not configured for that Account. When a
    section is present, its Pydantic model validates the smallest Account-owned
    configuration needed for that section; business resolvers may use Cluster
    configuration only when the corresponding Account section is absent.
    The few ``fallback`` declarations below are legacy whole-section
    compatibility behavior and should not be copied to new fields. New Account
    creation should materialize defaults instead of introducing new runtime
    dependencies on Cluster configuration.
    """

    # Account-level settings with active business consumers.
    output_language_override: Optional[str] = RuntimeField(default=None)
    memory: Optional[AccountMemoryConfig] = RuntimeField(default=None)
    parser_api: Optional[AccountParserApiConfig] = RuntimeField(default=None)
    vlm: Optional[AccountVLMConfig] = RuntimeField(default=None)
    query_planner: Optional[AccountVLMConfig] = RuntimeField(default=None)
    github: Optional[GitHubConfig] = RuntimeField(default=None)
    agent_evolution: Optional[AgentEvolutionConfig] = RuntimeField(
        default=None,
        fallback="agent_evolution",
    )
    acl: Optional[AccountAclSettings] = RuntimeField(default=None)
    mcp_tools: Optional[AccountMcpToolsConfig] = RuntimeField(default=None)
    approval: Optional[AccountApprovalConfig] = RuntimeField(default=None)

    ttl: Optional[TTLConfig] = RuntimeField(default=None)

    embedding: Optional[AccountEmbeddingConfig] = RuntimeField(default=None)
    vectordb: Optional[AccountVectorDBConfig] = RuntimeField(
        default=None,
        dynamic=False,
    )

    # Ignore sections persisted by newer binaries; API writes are still gated.
    model_config = {"arbitrary_types_allowed": True, "extra": "ignore"}
