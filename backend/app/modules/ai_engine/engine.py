import math
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from typing import Protocol
from uuid import UUID

from opentelemetry import trace
from opentelemetry.trace import Span, SpanKind, TracerProvider
from opentelemetry.util.types import AttributeValue

from app.core import semconv
from app.core.errors import AppError, ModelNotPermittedError
from app.core.telemetry import format_trace_id, mark_span_error
from app.modules.ai_engine import grounding
from app.modules.ai_engine.policy import (
    ABSTENTION_TEXT,
    BEDROCK_KNOWLEDGE_CONTEXT_TOKENS,
    CONTEXT_HEADROOM_TOKENS,
    DEFAULT_KNOWLEDGE_CONTEXT_WINDOW,
    GROUNDING_GUIDANCE,
    MAX_RETRIEVAL_QUERY_CHARS,
    SUPPRESSION_TEXT,
    SYSTEM_GUIDANCE,
    KnowledgeEgressPolicy,
)
from app.modules.ai_engine.types import (
    ChatBackend,
    ChatCompletion,
    ChatMessage,
    EmbeddingBackend,
    EmbeddingPurpose,
    EmbeddingResult,
    ExecutionRequest,
    ExecutionResult,
    Grounding,
    KnowledgeBinding,
    KnowledgeSelector,
    KnowledgeSource,
    ModelSettings,
    Passage,
    ResolvedKnowledge,
    RetrievalPreview,
)
from app.modules.prompts.resolver import ResolvedPrompt


class PromptSource(Protocol):
    async def resolve_active(self, key: str) -> ResolvedPrompt: ...

    async def resolve_version(self, key: str, version: int) -> ResolvedPrompt: ...


class ModelSettingsSource(Protocol):
    async def resolve_model_settings(self) -> ModelSettings: ...


class KnowledgeUnavailableError(AppError):
    status_code = 503
    code = "knowledge_unavailable"
    public_message = "Knowledge retrieval is not available. Contact the local operator."


class KnowledgeBindingRequiredError(AppError):
    status_code = 422
    code = "knowledge_binding_required"
    public_message = "This prompt version does not use a knowledge base, so no revision applies."
    field_path = ("body", "knowledge_revision")


class KnowledgeDraftNotPermittedError(AppError):
    status_code = 403
    code = "knowledge_draft_not_permitted"
    public_message = "Unpublished knowledge can only be tested in the Playground."


class KnowledgeEgressNotPermittedError(AppError):
    status_code = 503
    code = "knowledge_egress_not_permitted"
    public_message = (
        "This knowledge base may not be sent to the selected cloud model. Contact the operator."
    )


class KnowledgeContextTooLargeError(AppError):
    status_code = 503
    code = "knowledge_context_too_large"
    public_message = (
        "The knowledge for this request does not fit the configured context. Use retrieval or "
        "raise the context settings."
    )


class ContextExhaustedError(AppError):
    status_code = 502
    code = "ai_context_exhausted"
    public_message = "The request filled the model's context window, so no answer was used."


@contextmanager
def _span_errors(span: Span) -> Iterator[None]:
    """Record failures as a stable `error.type` code instead of an exception event."""
    try:
        yield
    except AppError as exc:
        mark_span_error(span, exc.code)
        raise
    except Exception:
        mark_span_error(span, AppError.code)
        raise


def _binding(prompt: ResolvedPrompt) -> KnowledgeBinding | None:
    if prompt.knowledge_base_id is None or prompt.knowledge_strategy is None:
        return None
    return KnowledgeBinding(base_id=prompt.knowledge_base_id, strategy=prompt.knowledge_strategy)


def _retrieval_query(request: ExecutionRequest) -> tuple[str, int]:
    """The current question plus the previous user turn, so follow-ups keep their subject."""
    previous = next(
        (turn.content for turn in reversed(request.history) if turn.role == "user"), None
    )
    if previous is None:
        return request.user_message[:MAX_RETRIEVAL_QUERY_CHARS], 1
    return f"{previous}\n{request.user_message}"[-MAX_RETRIEVAL_QUERY_CHARS:], 2


class ExecutionEngine:
    """The single AI execution path shared by the employee assistant and the admin portal.

    It resolves the active prompt version, optionally grounds it in a knowledge revision, calls
    the model backend and records OpenTelemetry spans for each step. Message content, passage
    text and query text are never attached to spans (ADR-007, ADR-037).
    """

    def __init__(
        self,
        *,
        prompts: PromptSource,
        backend: ChatBackend,
        configuration: ModelSettingsSource,
        tracer_provider: TracerProvider | None = None,
        bedrock: ChatBackend | None = None,
        knowledge: KnowledgeSource | None = None,
        embeddings: EmbeddingBackend | None = None,
        egress: KnowledgeEgressPolicy | None = None,
    ) -> None:
        self._prompts = prompts
        self._backend = backend
        self._bedrock = bedrock
        self._configuration = configuration
        self._knowledge = knowledge
        self._embeddings = embeddings
        self._egress = egress
        self._tracer = trace.get_tracer("aiops_hub.ai_engine", tracer_provider=tracer_provider)

    async def execute(self, request: ExecutionRequest) -> ExecutionResult:
        with (
            self._tracer.start_as_current_span(
                semconv.EXECUTE_SPAN,
                attributes={
                    semconv.AIOPS_CHANNEL: request.channel,
                    semconv.AIOPS_PROMPT_KEY: request.prompt_key,
                    semconv.AIOPS_HISTORY_MESSAGES: len(request.history),
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            started = time.perf_counter()
            prompt = (
                await self._prompts.resolve_active(request.prompt_key)
                if request.prompt_version is None
                else await self._prompts.resolve_version(request.prompt_key, request.prompt_version)
            )
            settings = await self._configuration.resolve_model_settings()
            execution_attributes: dict[str, AttributeValue] = {
                semconv.AIOPS_CHANNEL: request.channel,
                semconv.AIOPS_PROMPT_KEY: prompt.key,
                semconv.AIOPS_PROMPT_VERSION: prompt.version,
                semconv.AIOPS_PROMPT_VERSION_ID: str(prompt.version_id),
                semconv.AIOPS_CONFIG_VERSION: settings.version,
                semconv.AIOPS_CONFIG_TIMEOUT_SECONDS: settings.timeout_seconds,
                semconv.GEN_AI_REQUEST_MODEL: settings.model,
                semconv.GEN_AI_REQUEST_MAX_TOKENS: settings.max_output_tokens,
            }
            if settings.temperature is not None:
                execution_attributes[semconv.GEN_AI_REQUEST_TEMPERATURE] = settings.temperature
            if settings.keep_alive is not None:
                execution_attributes[semconv.AIOPS_CONFIG_KEEP_ALIVE] = settings.keep_alive
            if settings.version_id is not None:
                execution_attributes[semconv.AIOPS_CONFIG_VERSION_ID] = str(settings.version_id)
            binding = _binding(prompt)
            if binding is None:
                if request.knowledge is not None and request.knowledge.revision is not None:
                    raise KnowledgeBindingRequiredError()
                span.set_attributes(execution_attributes)
                system = f"{SYSTEM_GUIDANCE}\n\nBusiness instructions:\n{prompt.system_prompt}"
                messages = [
                    ChatMessage(role="system", content=system),
                    *request.history,
                    ChatMessage(role="user", content=request.user_message),
                ]
                completion = await self._invoke_model(settings, messages, execution_attributes)
                return self._result(prompt, settings, completion, completion.text, started, span)
            return await self._execute_grounded(
                request, prompt, binding, settings, execution_attributes, span, started
            )

    async def preview_retrieval(
        self, base_id: UUID, selector: KnowledgeSelector, query: str
    ) -> RetrievalPreview:
        """Retrieval without generation, for Playground inspection. Same path as executions."""
        with (
            self._tracer.start_as_current_span(
                semconv.PREVIEW_RETRIEVAL_SPAN,
                attributes={semconv.AIOPS_CHANNEL: "admin_playground"},
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            if self._knowledge is None or self._embeddings is None:
                raise KnowledgeUnavailableError()
            settings = await self._configuration.resolve_model_settings()
            knowledge = await self._resolve_knowledge(
                KnowledgeBinding(base_id=base_id, strategy="retrieval"), selector
            )
            request = ExecutionRequest(
                prompt_key="", user_message=query, channel="admin_playground"
            )
            passages, best, abstained = await self._retrieve(knowledge, request, settings)
            return RetrievalPreview(
                knowledge=knowledge,
                passages=passages,
                best_similarity=best,
                abstained=abstained,
                settings=settings.retrieval,
                trace_id=format_trace_id(span.get_span_context().trace_id),
            )

    async def _execute_grounded(
        self,
        request: ExecutionRequest,
        prompt: ResolvedPrompt,
        binding: KnowledgeBinding,
        settings: ModelSettings,
        execution_attributes: dict[str, AttributeValue],
        span: Span,
        started: float,
    ) -> ExecutionResult:
        if self._knowledge is None or self._embeddings is None:
            raise KnowledgeUnavailableError()
        selector = request.knowledge or KnowledgeSelector()
        if selector.revision is not None and request.channel != "admin_playground":
            raise KnowledgeDraftNotPermittedError()
        knowledge = await self._resolve_knowledge(binding, selector)
        execution_attributes.update(
            {
                semconv.AIOPS_KNOWLEDGE_BASE_ID: str(knowledge.base_id),
                semconv.AIOPS_KNOWLEDGE_REVISION: knowledge.revision,
                semconv.AIOPS_KNOWLEDGE_REVISION_ID: str(knowledge.revision_id),
                semconv.AIOPS_KNOWLEDGE_REVISION_STATE: knowledge.state,
                semconv.AIOPS_KNOWLEDGE_STRATEGY: binding.strategy,
            }
        )
        if settings.provider == "ollama":
            window = settings.context_window or DEFAULT_KNOWLEDGE_CONTEXT_WINDOW
            settings = replace(settings, context_window=window)
        else:
            window = BEDROCK_KNOWLEDGE_CONTEXT_TOKENS
        execution_attributes[semconv.AIOPS_CONTEXT_WINDOW] = window
        span.set_attributes(execution_attributes)
        # Checked before retrieval, so no excerpt is read or sent for an unauthorized route.
        if settings.provider != "ollama" and not (
            self._egress is not None and self._egress.permits(knowledge.base_key, settings.model)
        ):
            raise KnowledgeEgressNotPermittedError()

        retrieval = settings.retrieval
        best: float | None = None
        if binding.strategy == "retrieval":
            passages, best, abstain = await self._retrieve(knowledge, request, settings)
        else:
            passages = await self._load_context(knowledge)
            abstain = not passages
        if abstain:
            outcome = Grounding(
                status="abstained",
                knowledge=knowledge,
                strategy=binding.strategy,
                retrieval_mode=retrieval.mode if binding.strategy == "retrieval" else None,
                passages=(),
                reasons=("no_relevant_passage",),
                best_similarity=best,
                min_similarity=retrieval.min_similarity
                if binding.strategy == "retrieval"
                else None,
            )
            self._record_grounding(span, outcome)
            return ExecutionResult(
                output_text=ABSTENTION_TEXT,
                prompt_key=prompt.key,
                prompt_version=prompt.version,
                configuration=settings,
                model=None,
                finish_reason=None,
                input_tokens=None,
                output_tokens=None,
                latency_ms=round((time.perf_counter() - started) * 1000),
                trace_id=format_trace_id(span.get_span_context().trace_id),
                grounding=outcome,
            )

        system = (
            f"{SYSTEM_GUIDANCE}\n\n{GROUNDING_GUIDANCE}\n\n"
            f"Business instructions:\n{prompt.system_prompt}"
        )
        history = list(request.history)
        passages, dropped, estimated = self._fit_budget(
            system, history, request.user_message, passages, settings, binding, window
        )
        span.set_attribute(semconv.AIOPS_CONTEXT_ESTIMATED_TOKENS, estimated)
        labelled = grounding.label_passages(passages)
        context = grounding.context_block(labelled, grounding.new_nonce())
        messages = [
            ChatMessage(role="system", content=system),
            *history,
            ChatMessage(
                role="user",
                content=grounding.grounded_user_turn(context, request.user_message),
            ),
        ]
        completion = await self._invoke_model(settings, messages, execution_attributes)
        if completion.input_tokens is not None and completion.input_tokens >= window:
            raise ContextExhaustedError()
        outcome = await self._verify(
            completion.text, request.user_message, labelled, knowledge, binding, settings
        )
        outcome = replace(
            outcome,
            best_similarity=best,
            min_similarity=retrieval.min_similarity if binding.strategy == "retrieval" else None,
            context_chars=sum(len(passage.content) for passage in passages),
            dropped_for_budget=dropped,
        )
        self._record_grounding(span, outcome)
        output = SUPPRESSION_TEXT if outcome.status == "suppressed" else completion.text
        return self._result(prompt, settings, completion, output, started, span, outcome)

    def _result(
        self,
        prompt: ResolvedPrompt,
        settings: ModelSettings,
        completion: ChatCompletion,
        output: str,
        started: float,
        span: Span,
        outcome: Grounding | None = None,
    ) -> ExecutionResult:
        return ExecutionResult(
            output_text=output,
            prompt_key=prompt.key,
            prompt_version=prompt.version,
            configuration=settings,
            model=completion.response_model or settings.model,
            finish_reason=semconv.safe_finish_reason(completion.finish_reason),
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            latency_ms=round((time.perf_counter() - started) * 1000),
            trace_id=format_trace_id(span.get_span_context().trace_id),
            grounding=outcome,
        )

    async def _resolve_knowledge(
        self, binding: KnowledgeBinding, selector: KnowledgeSelector
    ) -> ResolvedKnowledge:
        assert self._knowledge is not None  # noqa: S101  # checked by the caller
        with (
            self._tracer.start_as_current_span(
                semconv.KNOWLEDGE_RESOLVE_SPAN,
                attributes={semconv.AIOPS_KNOWLEDGE_BASE_ID: str(binding.base_id)},
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            knowledge = await self._knowledge.resolve(binding.base_id, selector)
            span.set_attributes(
                {
                    semconv.AIOPS_KNOWLEDGE_REVISION: knowledge.revision,
                    semconv.AIOPS_KNOWLEDGE_REVISION_ID: str(knowledge.revision_id),
                    semconv.AIOPS_KNOWLEDGE_REVISION_STATE: knowledge.state,
                    semconv.AIOPS_KNOWLEDGE_PROFILE_ID: str(knowledge.profile_id),
                }
            )
            return knowledge

    async def _retrieve(
        self, knowledge: ResolvedKnowledge, request: ExecutionRequest, settings: ModelSettings
    ) -> tuple[tuple[Passage, ...], float | None, bool]:
        assert self._knowledge is not None  # noqa: S101  # checked by the caller
        retrieval = settings.retrieval
        query, turns = _retrieval_query(request)
        with (
            self._tracer.start_as_current_span(
                semconv.KNOWLEDGE_RETRIEVE_SPAN,
                attributes={
                    semconv.AIOPS_KNOWLEDGE_REVISION_ID: str(knowledge.revision_id),
                    semconv.AIOPS_KNOWLEDGE_PROFILE_ID: str(knowledge.profile_id),
                    semconv.AIOPS_RETRIEVAL_MODE: retrieval.mode,
                    semconv.AIOPS_RETRIEVAL_TOP_K: retrieval.top_k,
                    semconv.AIOPS_RETRIEVAL_CANDIDATES: retrieval.candidates,
                    semconv.AIOPS_RETRIEVAL_MIN_SIMILARITY: retrieval.min_similarity,
                    semconv.AIOPS_RETRIEVAL_QUERY_TURNS: turns,
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            embedded = await self._embed([query], "query")
            result = await self._knowledge.search(
                knowledge, query_text=query, query_vector=embedded.vectors[0], settings=retrieval
            )
            passages = result.passages
            similarities = [p.similarity for p in passages if p.similarity is not None]
            best = max(similarities, default=None)
            lexical = any(p.lexical_rank is not None for p in passages)
            weak = best is None or best < retrieval.min_similarity
            abstain = not passages or (weak and (retrieval.mode == "dense" or not lexical))
            span.set_attributes(
                {
                    semconv.AIOPS_RETRIEVAL_DENSE_CANDIDATES: result.dense_candidates,
                    semconv.AIOPS_RETRIEVAL_LEXICAL_CANDIDATES: result.lexical_candidates,
                    semconv.AIOPS_RETRIEVAL_RETURNED: len(passages),
                    semconv.AIOPS_RETRIEVAL_SUPERSEDED: result.superseded,
                    semconv.AIOPS_RETRIEVAL_CHUNK_IDS: [str(p.chunk_id) for p in passages],
                    semconv.AIOPS_RETRIEVAL_SIMILARITIES: [
                        round(p.similarity or 0.0, 4) for p in passages
                    ],
                    semconv.AIOPS_RETRIEVAL_OUTCOME: "abstained" if abstain else "passages",
                }
            )
            if best is not None:
                span.set_attribute(semconv.AIOPS_RETRIEVAL_BEST_SIMILARITY, round(best, 4))
            return passages, best, abstain

    async def _load_context(self, knowledge: ResolvedKnowledge) -> tuple[Passage, ...]:
        assert self._knowledge is not None  # noqa: S101  # checked by the caller
        with (
            self._tracer.start_as_current_span(
                semconv.KNOWLEDGE_CONTEXT_SPAN,
                attributes={semconv.AIOPS_KNOWLEDGE_REVISION_ID: str(knowledge.revision_id)},
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            loaded = await self._knowledge.passages(knowledge)
            passages = loaded.passages
            span.set_attributes(
                {
                    semconv.AIOPS_RETRIEVAL_RETURNED: len(passages),
                    semconv.AIOPS_RETRIEVAL_SUPERSEDED: loaded.superseded,
                    semconv.AIOPS_RETRIEVAL_CONTEXT_CHARS: sum(len(p.content) for p in passages),
                }
            )
            return passages

    def _fit_budget(
        self,
        system: str,
        history: Sequence[ChatMessage],
        question: str,
        passages: tuple[Passage, ...],
        settings: ModelSettings,
        binding: KnowledgeBinding,
        window: int,
    ) -> tuple[tuple[Passage, ...], int, int]:
        """Fit whole passages before inference; source text is never cut (ADR-036)."""
        limit = settings.retrieval.max_context_chars
        chosen: list[Passage] = []
        used = 0
        for passage in passages:
            size = len(grounding.passage_header(passage)) + len(passage.content)
            if used + size > limit:
                if binding.strategy == "full_context":
                    raise KnowledgeContextTooLargeError()
                continue
            chosen.append(passage)
            used += size

        def estimate(selected: Sequence[Passage]) -> int:
            context = grounding.context_block(grounding.label_passages(selected), "00000000")
            turn = grounding.grounded_user_turn(context, question)
            return grounding.estimate_tokens(system, turn, *(m.content for m in history))

        estimated = estimate(chosen)
        budget = window - settings.max_output_tokens - CONTEXT_HEADROOM_TOKENS
        while chosen and estimated > budget:
            if binding.strategy == "full_context":
                raise KnowledgeContextTooLargeError()
            chosen.pop()
            estimated = estimate(chosen)
        if estimated > budget or not chosen:
            raise KnowledgeContextTooLargeError()
        return tuple(chosen), len(passages) - len(chosen), estimated

    async def _verify(
        self,
        reply: str,
        question: str,
        labelled: dict[str, Passage],
        knowledge: ResolvedKnowledge,
        binding: KnowledgeBinding,
        settings: ModelSettings,
    ) -> Grounding:
        min_support = settings.retrieval.min_support
        with (
            self._tracer.start_as_current_span(
                semconv.GROUNDING_VERIFY_SPAN,
                attributes={semconv.AIOPS_GROUNDING_MIN_SUPPORT: min_support},
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            units = grounding.answer_units(reply)
            vectors: Sequence[Sequence[float]] = ()
            if units:
                vectors = (await self._embed([unit.plain for unit in units], "query")).vectors
            assessment = grounding.assess(
                reply=reply,
                question=question,
                labelled=labelled,
                units=units,
                vectors=vectors,
                min_support=min_support,
            )
            span.set_attributes(
                {
                    semconv.AIOPS_GROUNDING_STATUS: assessment.status,
                    semconv.AIOPS_GROUNDING_SENTENCES: assessment.sentences,
                    semconv.AIOPS_GROUNDING_SUPPORTED_SENTENCES: assessment.supported_sentences,
                }
            )
            return Grounding(
                status=assessment.status,
                knowledge=knowledge,
                strategy=binding.strategy,
                retrieval_mode=(
                    settings.retrieval.mode if binding.strategy == "retrieval" else None
                ),
                passages=tuple(labelled.values()),
                citations=assessment.citations,
                invalid_labels=assessment.invalid_labels,
                unsupported_figures=assessment.unsupported_figures,
                reasons=assessment.reasons,
                withheld_reply=reply if assessment.status == "suppressed" else None,
                min_support=min_support,
                sentences=assessment.sentences,
                supported_sentences=assessment.supported_sentences,
            )

    def _record_grounding(self, span: Span, outcome: Grounding) -> None:
        cited = [citation for citation in outcome.citations if citation.supported]
        attributes: dict[str, AttributeValue] = {
            semconv.AIOPS_GROUNDING_STATUS: outcome.status,
            semconv.AIOPS_GROUNDING_REASONS: list(outcome.reasons),
            semconv.AIOPS_GROUNDING_SENTENCES: outcome.sentences,
            semconv.AIOPS_GROUNDING_SUPPORTED_SENTENCES: outcome.supported_sentences,
            semconv.AIOPS_GROUNDING_UNSUPPORTED_FIGURES: len(outcome.unsupported_figures),
            semconv.AIOPS_CITATIONS_TOTAL: len(outcome.citations) + len(outcome.invalid_labels),
            semconv.AIOPS_CITATIONS_VERIFIED: sum(
                1 for c in outcome.citations if c.origin == "model" and c.supported
            ),
            semconv.AIOPS_CITATIONS_MATCHED: sum(
                1 for c in outcome.citations if c.origin == "matched"
            ),
            semconv.AIOPS_CITATIONS_INVALID: len(outcome.invalid_labels),
            semconv.AIOPS_CITATIONS_UNSUPPORTED: sum(
                1 for c in outcome.citations if not c.supported
            ),
            semconv.AIOPS_CITATIONS_CHUNK_IDS: [str(c.passage.chunk_id) for c in cited],
            semconv.AIOPS_RETRIEVAL_CONTEXT_CHARS: outcome.context_chars,
            semconv.AIOPS_RETRIEVAL_DROPPED_FOR_BUDGET: outcome.dropped_for_budget,
        }
        if outcome.min_support is not None:
            attributes[semconv.AIOPS_GROUNDING_MIN_SUPPORT] = outcome.min_support
        span.set_attributes(attributes)

    async def _embed(self, inputs: list[str], purpose: EmbeddingPurpose) -> EmbeddingResult:
        assert self._embeddings is not None  # noqa: S101  # checked by the caller
        backend = self._embeddings
        with (
            self._tracer.start_as_current_span(
                f"{semconv.OPERATION_EMBEDDINGS} {backend.model}",
                kind=SpanKind.CLIENT,
                attributes={
                    semconv.GEN_AI_OPERATION_NAME: semconv.OPERATION_EMBEDDINGS,
                    semconv.GEN_AI_PROVIDER_NAME: backend.provider_name,
                    semconv.GEN_AI_REQUEST_MODEL: backend.model,
                    semconv.SERVER_ADDRESS: backend.server_address,
                    semconv.SERVER_PORT: backend.server_port,
                    semconv.AIOPS_EMBEDDING_PURPOSE: purpose,
                    semconv.AIOPS_EMBEDDING_INPUTS: len(inputs),
                    semconv.AIOPS_EMBEDDING_DIMENSIONS: backend.dimensions,
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            result = await backend.embed(inputs=inputs, purpose=purpose)
            if result.model == backend.model:
                span.set_attribute(semconv.GEN_AI_RESPONSE_MODEL, result.model)
            if result.input_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_INPUT_TOKENS, result.input_tokens)
            span.set_attributes(_safe_timings(result.provider_attributes, "ollama"))
            return result

    async def _invoke_model(
        self,
        settings: ModelSettings,
        messages: Sequence[ChatMessage],
        execution_attributes: dict[str, AttributeValue],
    ) -> ChatCompletion:
        backend = self._backend if settings.provider == "ollama" else self._bedrock
        if backend is None:
            raise ModelNotPermittedError()

        with (
            self._tracer.start_as_current_span(
                f"{semconv.OPERATION_CHAT} {settings.model}",
                kind=SpanKind.CLIENT,
                attributes={
                    semconv.GEN_AI_OPERATION_NAME: semconv.OPERATION_CHAT,
                    semconv.GEN_AI_PROVIDER_NAME: backend.provider_name,
                    semconv.SERVER_ADDRESS: backend.server_address,
                    semconv.SERVER_PORT: backend.server_port,
                    **execution_attributes,
                },
                record_exception=False,
                set_status_on_exception=False,
            ) as span,
            _span_errors(span),
        ):
            completion = await backend.chat(settings=settings, messages=messages)
            if completion.response_model == settings.model:
                span.set_attribute(semconv.GEN_AI_RESPONSE_MODEL, settings.model)
            reason = semconv.safe_finish_reason(completion.finish_reason)
            if reason is not None:
                span.set_attribute(semconv.GEN_AI_RESPONSE_FINISH_REASONS, [reason])
            if completion.input_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_INPUT_TOKENS, completion.input_tokens)
            if completion.output_tokens is not None:
                span.set_attribute(semconv.GEN_AI_USAGE_OUTPUT_TOKENS, completion.output_tokens)
            span.set_attributes(_safe_timings(completion.provider_attributes, settings.provider))
            return completion


def _safe_timings(
    attributes: Mapping[str, AttributeValue], provider: str
) -> dict[str, AttributeValue]:
    allowed = semconv.PROVIDER_TIMING_ATTRIBUTES[provider]
    return {
        key: value
        for key, value in attributes.items()
        if key in allowed
        and type(value) in (int, float)
        and isinstance(value, int | float)
        and 0 <= value <= 1e15
        and math.isfinite(value)
    }
