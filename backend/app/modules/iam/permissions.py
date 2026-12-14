from enum import StrEnum


class Permission(StrEnum):
    PROMPTS_READ = "prompts:read"
    PROMPTS_WRITE = "prompts:write"
    PROMPTS_PUBLISH = "prompts:publish"
    PLAYGROUND_RUN = "playground:run"
    CONFIG_READ = "config:read"
    CONFIG_WRITE = "config:write"
    TRACES_READ = "traces:read"
    AUDIT_READ = "audit:read"
    USERS_MANAGE = "users:manage"
    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_WRITE = "knowledge:write"
    KNOWLEDGE_APPROVE = "knowledge:approve"
    KNOWLEDGE_PUBLISH = "knowledge:publish"


class Bundle(StrEnum):
    SUPPORT_ANALYST = "support_analyst"
    PROMPT_MANAGER = "prompt_manager"
    AUDITOR = "auditor"
    ADMINISTRATOR = "administrator"


BUNDLE_PERMISSIONS: dict[Bundle, frozenset[Permission]] = {
    Bundle.SUPPORT_ANALYST: frozenset(
        {
            Permission.TRACES_READ,
            Permission.PROMPTS_READ,
            Permission.CONFIG_READ,
            Permission.KNOWLEDGE_READ,
        }
    ),
    # Knowledge approval and publication are independent of contribution (ADR-035), so two
    # Prompt managers are needed to release a knowledge change, as with prompts (ADR-031).
    Bundle.PROMPT_MANAGER: frozenset(
        {
            Permission.PROMPTS_READ,
            Permission.PROMPTS_WRITE,
            Permission.PROMPTS_PUBLISH,
            Permission.PLAYGROUND_RUN,
            Permission.TRACES_READ,
            Permission.CONFIG_READ,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_WRITE,
            Permission.KNOWLEDGE_APPROVE,
            Permission.KNOWLEDGE_PUBLISH,
        }
    ),
    Bundle.AUDITOR: frozenset(
        {
            Permission.AUDIT_READ,
            Permission.PROMPTS_READ,
            Permission.CONFIG_READ,
            Permission.KNOWLEDGE_READ,
        }
    ),
    Bundle.ADMINISTRATOR: frozenset(Permission),
}


def effective_permissions(bundles: tuple[Bundle, ...]) -> frozenset[Permission]:
    return frozenset(permission for bundle in bundles for permission in BUNDLE_PERMISSIONS[bundle])
