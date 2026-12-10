"""Single-region Amazon Bedrock Converse backend using AWS bearer authentication."""

import asyncio
from collections.abc import Sequence
from urllib.parse import quote

import httpx
from pydantic import SecretStr

from app.core import semconv
from app.core.errors import (
    LLMContractError,
    LLMTimeoutError,
    LLMUnavailableError,
    ModelNotPermittedError,
)
from app.modules.ai_engine.bedrock_contract import (
    build_converse_request,
    converse_failure_category,
    parse_converse_response,
)
from app.modules.ai_engine.policy import (
    BEDROCK_DEFAULT_TARGET,
    BEDROCK_MAX_OUTPUT_TOKENS,
    BEDROCK_MAX_TIMEOUT_SECONDS,
    BEDROCK_REGION,
    BEDROCK_SONNET_5,
    BedrockTarget,
    ensure_bedrock_model,
)
from app.modules.ai_engine.types import ChatCompletion, ChatMessage, ModelSettings

BEDROCK_HOST = f"bedrock-runtime.{BEDROCK_REGION}.amazonaws.com"


class BedrockAuthenticationError(LLMUnavailableError):
    code = "bedrock_authentication_failed"
    public_message = "Amazon Bedrock credentials could not be authenticated. Contact the operator."


class BedrockAccessDeniedError(LLMUnavailableError):
    code = "bedrock_access_denied"
    public_message = "Amazon Bedrock denied access to the selected model. Contact the operator."


class BedrockThrottledError(LLMUnavailableError):
    code = "bedrock_throttled"
    public_message = "Amazon Bedrock is rate-limiting requests. Try again shortly."


def _check_response(response: httpx.Response) -> None:
    if response.status_code == 200:
        return
    # The AWS exception type header is mapped to fixed codes and never recorded.
    error_type = response.headers.get("x-amzn-errortype", "").split(":", 1)[0]
    category = converse_failure_category(error_type)
    if response.status_code == 401 or category == "authentication":
        raise BedrockAuthenticationError()
    if response.status_code == 403 or category == "access_denied":
        raise BedrockAccessDeniedError()
    if response.status_code == 429 or category == "throttled":
        raise BedrockThrottledError()
    if response.status_code in (408, 504) or category == "timeout":
        raise LLMTimeoutError()
    if response.status_code in (400, 404) or category in ("invalid_request", "target_not_found"):
        raise ModelNotPermittedError()
    raise LLMUnavailableError()


class BedrockChatBackend:
    provider_name = "aws.bedrock"
    server_address = BEDROCK_HOST
    server_port = 443

    def __init__(
        self,
        client: httpx.AsyncClient,
        api_key: SecretStr,
        targets: tuple[BedrockTarget, ...] = (BEDROCK_DEFAULT_TARGET,),
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._targets = targets

    async def chat(
        self, *, settings: ModelSettings, messages: Sequence[ChatMessage]
    ) -> ChatCompletion:
        ensure_bedrock_model(settings.model, self._targets)
        if settings.max_output_tokens > BEDROCK_MAX_OUTPUT_TOKENS:
            raise ModelNotPermittedError()
        request = build_converse_request(
            model_id=settings.model,
            messages=messages,
            temperature=None if settings.model == BEDROCK_SONNET_5 else settings.temperature,
            max_output_tokens=settings.max_output_tokens,
            disable_thinking=settings.model == BEDROCK_SONNET_5,
        )
        body = request.sdk_arguments()
        body.pop("modelId")  # Converse takes the model ID from its path.
        timeout = min(settings.timeout_seconds, BEDROCK_MAX_TIMEOUT_SECONDS)
        model_path = quote(settings.model, safe="")
        try:
            async with asyncio.timeout(timeout):
                response = await self._client.post(
                    f"https://{BEDROCK_HOST}/model/{model_path}/converse",
                    json=body,
                    headers={"Authorization": f"Bearer {self._api_key.get_secret_value()}"},
                    timeout=httpx.Timeout(timeout, connect=min(timeout, 5)),
                    follow_redirects=False,
                )
        except (TimeoutError, httpx.TimeoutException):
            raise LLMTimeoutError() from None
        except httpx.HTTPError:
            raise LLMUnavailableError() from None
        _check_response(response)
        try:
            raw: object = response.json()
        except ValueError:
            raise LLMContractError() from None
        result = parse_converse_response(raw)
        return ChatCompletion(
            text=result.text,
            response_model=None,
            finish_reason=result.stop_reason,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            provider_attributes={semconv.BEDROCK_LATENCY_MS: result.service_latency_ms},
        )
