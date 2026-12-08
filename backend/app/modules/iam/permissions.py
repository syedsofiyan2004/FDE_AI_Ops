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


class Bundle(StrEnum):
    SUPPORT_ANALYST = "support_analyst"
    PROMPT_MANAGER = "prompt_manager"
    AUDITOR = "auditor"
    ADMINISTRATOR = "administrator"


BUNDLE_PERMISSIONS: dict[Bundle, frozenset[Permission]] = {
    Bundle.SUPPORT_ANALYST: frozenset(
        {Permission.TRACES_READ, Permission.PROMPTS_READ, Permission.CONFIG_READ}
    ),
    Bundle.PROMPT_MANAGER: frozenset(
        {
            Permission.PROMPTS_READ,
            Permission.PROMPTS_WRITE,
            Permission.PROMPTS_PUBLISH,
            Permission.PLAYGROUND_RUN,
            Permission.TRACES_READ,
            Permission.CONFIG_READ,
        }
    ),
    Bundle.AUDITOR: frozenset(
        {Permission.AUDIT_READ, Permission.PROMPTS_READ, Permission.CONFIG_READ}
    ),
    Bundle.ADMINISTRATOR: frozenset(Permission),
}


def effective_permissions(bundles: tuple[Bundle, ...]) -> frozenset[Permission]:
    return frozenset(permission for bundle in bundles for permission in BUNDLE_PERMISSIONS[bundle])
