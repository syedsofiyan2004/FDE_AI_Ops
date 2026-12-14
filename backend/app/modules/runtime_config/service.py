from typing import Protocol
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.errors import AppError, ModelNotPermittedError
from app.modules.ai_engine.ollama import ModelNotInstalledError
from app.modules.ai_engine.policy import (
    BEDROCK_DEFAULT_TARGET,
    BEDROCK_MAX_OUTPUT_TOKENS,
    BEDROCK_MAX_TIMEOUT_SECONDS,
    BEDROCK_MODEL,
    BEDROCK_REGION,
    BedrockTarget,
    KnowledgeEgressPolicy,
    bedrock_uses_temperature,
    ensure_bedrock_model,
)
from app.modules.ai_engine.types import ModelSettings
from app.modules.audit.service import record_event
from app.modules.runtime_config.models import RuntimeConfigVersion
from app.modules.runtime_config.schemas import (
    BedrockModelOption,
    BedrockOption,
    RuntimeValues,
    RuntimeVersion,
)

CONFIG_LOCK = 420003


class LocalModelRegistry(Protocol):
    async def ensure_generation_model(self, model: str) -> None: ...


class RuntimeNotConfiguredError(AppError):
    status_code = 503
    code = "runtime_not_configured"
    public_message = "Runtime configuration is unavailable. Contact the local operator."


class ConfigurationVersionNotFoundError(AppError):
    status_code = 404
    code = "configuration_version_not_found"
    public_message = "That configuration version does not exist."


class ConfigurationConflictError(AppError):
    status_code = 409
    code = "configuration_conflict"
    public_message = "Configuration has changed or is already selected. Refresh and retry."


class ConfigurationModelUnavailableError(AppError):
    status_code = 422
    code = "configuration_model_not_installed"
    public_message = "The selected model is not installed locally. Select an installed model."
    field_path = ("body", "settings", "model")


class ConfigurationModelNotPermittedError(AppError):
    status_code = 422
    code = "configuration_model_not_permitted"
    public_message = "This model is not eligible. Select an available deployment model."
    field_path = ("body", "settings", "model")


def initial_runtime_values(settings: Settings) -> RuntimeValues:
    return RuntimeValues(
        model=settings.ollama_model,
        temperature=settings.llm_temperature,
        max_output_tokens=settings.llm_max_output_tokens,
        timeout_seconds=settings.llm_timeout_seconds,
        keep_alive=settings.ollama_keep_alive,
    )


async def _lock(session: AsyncSession) -> None:
    await session.execute(select(func.pg_advisory_xact_lock(CONFIG_LOCK)))


async def _active(session: AsyncSession) -> RuntimeConfigVersion:
    row = await session.scalar(
        select(RuntimeConfigVersion).where(RuntimeConfigVersion.is_active.is_(True))
    )
    if row is None:
        raise RuntimeNotConfiguredError()
    return row


def _view(row: RuntimeConfigVersion) -> RuntimeVersion:
    return RuntimeVersion(
        id=row.id,
        version=row.version,
        is_active=row.is_active,
        settings=RuntimeValues.model_validate(row.settings),
        change_note=row.change_note,
        created_by=row.created_by,
        created_at=row.created_at,
        restored_from_version=row.restored_from_version,
    )


async def seed_runtime_config(
    sessions: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> bool:
    """Use bootstrap defaults only when the configuration registry is initially empty."""
    async with sessions.begin() as session:
        await _lock(session)
        if await session.scalar(select(RuntimeConfigVersion.id).limit(1)) is not None:
            return False
        session.add(
            RuntimeConfigVersion(
                version=1,
                is_active=True,
                settings=initial_runtime_values(settings).model_dump(),
                change_note="Initial local runtime configuration.",
            )
        )
        return True


class RuntimeConfiguration:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        registry: LocalModelRegistry,
        *,
        bedrock_enabled: bool = False,
        bedrock_targets: tuple[BedrockTarget, ...] = (BEDROCK_DEFAULT_TARGET,),
        knowledge_egress: KnowledgeEgressPolicy | None = None,
    ) -> None:
        self.sessions = sessions
        self.registry = registry
        self.bedrock_targets = bedrock_targets if bedrock_enabled else ()
        self.knowledge_egress = knowledge_egress

    def ensure_bedrock_model(self, model: str) -> None:
        ensure_bedrock_model(model, self.bedrock_targets)

    def bedrock_option(self) -> BedrockOption | None:
        if not self.bedrock_targets:
            return None
        return BedrockOption(
            model=BEDROCK_MODEL,
            models=[
                BedrockModelOption(
                    id=target.id,
                    label=target.label,
                    routing=target.routing,
                    temperature_supported=bedrock_uses_temperature(target.id),
                    knowledge_bases=list(
                        self.knowledge_egress.bases_for(target.id)
                        if self.knowledge_egress is not None
                        else ()
                    ),
                )
                for target in self.bedrock_targets
            ],
            region=BEDROCK_REGION,
            max_output_tokens=BEDROCK_MAX_OUTPUT_TOKENS,
            max_timeout_seconds=BEDROCK_MAX_TIMEOUT_SECONDS,
        )

    async def resolve_model_settings(self) -> ModelSettings:
        current = await self.current()
        values = current.settings
        return ModelSettings(
            model=values.model,
            temperature=values.temperature,
            max_output_tokens=values.max_output_tokens,
            timeout_seconds=values.timeout_seconds,
            keep_alive=values.keep_alive,
            version=current.version,
            version_id=current.id,
            provider=values.provider,
            context_window=values.context_window,
            seed=values.seed,
            retrieval=values.retrieval.to_settings(),
        )

    async def current(self) -> RuntimeVersion:
        async with self.sessions() as session:
            return _view(await _active(session))

    async def history(self) -> list[RuntimeVersion]:
        async with self.sessions() as session:
            rows = await session.scalars(
                select(RuntimeConfigVersion).order_by(RuntimeConfigVersion.version.desc())
            )
            return [_view(row) for row in rows]

    async def save(
        self,
        values: RuntimeValues,
        note: str,
        expected_version: int,
        actor: UUID,
    ) -> RuntimeVersion:
        return await self._replace(values, note, expected_version, actor)

    async def restore(
        self,
        version: int,
        note: str,
        expected_version: int,
        actor: UUID,
    ) -> RuntimeVersion:
        if version == expected_version:
            raise ConfigurationConflictError()
        async with self.sessions() as session:
            row = await session.scalar(
                select(RuntimeConfigVersion).where(RuntimeConfigVersion.version == version)
            )
            if row is None:
                raise ConfigurationVersionNotFoundError()
            values = RuntimeValues.model_validate(row.settings)
        return await self._replace(values, note, expected_version, actor, restored_from=version)

    async def _replace(
        self,
        values: RuntimeValues,
        note: str,
        expected_version: int,
        actor: UUID,
        *,
        restored_from: int | None = None,
    ) -> RuntimeVersion:
        try:
            if values.provider == "bedrock":
                self.ensure_bedrock_model(values.model)
            else:
                await self.registry.ensure_generation_model(values.model)
        except ModelNotInstalledError:
            raise ConfigurationModelUnavailableError() from None
        except ModelNotPermittedError:
            raise ConfigurationModelNotPermittedError() from None
        async with self.sessions.begin() as session:
            await _lock(session)
            current = await _active(session)
            if current.version != expected_version:
                raise ConfigurationConflictError()
            latest = await session.scalar(select(func.max(RuntimeConfigVersion.version)))
            if latest is None:
                raise RuntimeNotConfiguredError()
            before = {
                "version": current.version,
                "settings": RuntimeValues.model_validate(current.settings).model_dump(),
            }
            current.is_active = False
            await session.flush()  # Release the partial unique index before inserting.
            row = RuntimeConfigVersion(
                version=latest + 1,
                is_active=True,
                settings=values.model_dump(),
                change_note=note,
                created_by=actor,
                restored_from_version=restored_from,
            )
            session.add(row)
            await session.flush()
            record_event(
                session,
                actor_id=actor,
                target_type="runtime_config_version",
                target_id=row.id,
                action="config.restored" if restored_from is not None else "config.updated",
                before=before,
                after={
                    "version": row.version,
                    "settings": row.settings,
                    "restored_from_version": restored_from,
                },
                change_note=note,
            )
            return _view(row)
