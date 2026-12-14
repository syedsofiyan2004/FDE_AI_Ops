"""The shared engine's knowledge path, embedding guard and model capability filter, with doubles."""

import json
import uuid
from collections.abc import Sequence
from dataclasses import replace
from datetime import date

import pytest
from opentelemetry.sdk.trace import ReadableSpan

from app.core import semconv
from app.core.errors import LLMContractError, ModelNotPermittedError
from app.modules.ai_engine.engine import (
    ContextExhaustedError,
    ExecutionEngine,
    KnowledgeBindingRequiredError,
    KnowledgeContextTooLargeError,
    KnowledgeDraftNotPermittedError,
    KnowledgeEgressNotPermittedError,
)
from app.modules.ai_engine.grounding import cosine
from app.modules.ai_engine.ollama import OllamaChatBackend, OllamaEmbeddingBackend
from app.modules.ai_engine.policy import (
    ABSTENTION_TEXT,
    BEDROCK_KNOWLEDGE_CONTEXT_TOKENS,
    BEDROCK_MODEL,
    GROUNDING_GUIDANCE,
    SUPPRESSION_TEXT,
    KnowledgeEgressPolicy,
    bedrock_targets,
    knowledge_egress_policy,
)
from app.modules.ai_engine.types import (
    ChatCompletion,
    ChatMessage,
    ExecutionRequest,
    ExecutionResult,
    KnowledgeSelector,
    LoadedContext,
    ModelSettings,
    Passage,
    ResolvedKnowledge,
    RetrievalSettings,
    SearchResult,
)
from app.modules.audit.service import _snapshot
from app.modules.prompts.resolver import ResolvedPrompt
from tests.support import (
    CONTENT_ATTRIBUTES,
    MODEL,
    PROMPT_KEY,
    FakeOllama,
    chat_response_body,
    in_memory_tracing,
    local_model_entry,
    make_settings,
    span_named,
    span_text,
    word_vector,
)

EMBED_MODEL = "nomic-embed-text:latest"
MARKER = "passage-marker-5d0e"
QUESTION = f"What is the meal allowance for a full travel day? {MARKER}q"
MEALS = f"Meals: actual cost up to 60 for a full travel day. {MARKER}"
HOTELS = "Hotels: up to 150 per night, or up to 220 per night in a high-cost city."
BASE_ID = uuid.uuid4()


def _passage(content: str, section: str) -> Passage:
    return Passage(
        chunk_id=uuid.uuid4(),
        document_version_id=uuid.uuid4(),
        document_key="travel-expense-policy",
        document_title="Travel and Expense Policy",
        document_version=1,
        section=section,
        section_ref=None,
        effective_from=date(2026, 1, 1),
        precedence=100,
        content=content,
        content_sha256="0" * 64,
        embedding=tuple(word_vector(f"{section} {content}")),
    )


PASSAGES = (_passage(MEALS, "TE-06 Meals"), _passage(HOTELS, "TE-05 Hotels"))


class BoundPrompts:
    def __init__(self, strategy: str | None = "retrieval") -> None:
        self.strategy = strategy

    def _prompt(self, version: int) -> ResolvedPrompt:
        return ResolvedPrompt(
            prompt_id=uuid.uuid4(),
            key=PROMPT_KEY,
            version_id=uuid.uuid4(),
            version=version,
            system_prompt="Answer travel and expense questions briefly.",
            knowledge_base_id=BASE_ID if self.strategy else None,
            knowledge_strategy="retrieval"
            if self.strategy == "retrieval"
            else ("full_context" if self.strategy == "full_context" else None),
        )

    async def resolve_active(self, key: str) -> ResolvedPrompt:
        return self._prompt(2)

    async def resolve_version(self, key: str, version: int) -> ResolvedPrompt:
        return self._prompt(version)


class FakeKnowledge:
    def __init__(self, passages: Sequence[Passage] = PASSAGES, superseded: int = 0) -> None:
        self.items = tuple(passages)
        self.superseded = superseded
        self.selectors: list[KnowledgeSelector] = []
        self.searches = 0

    async def resolve(self, base_id: uuid.UUID, selector: KnowledgeSelector) -> ResolvedKnowledge:
        self.selectors.append(selector)
        return ResolvedKnowledge(
            base_id=base_id,
            base_key="business-policies",
            revision_id=uuid.uuid4(),
            revision=selector.revision or 1,
            status="published" if selector.revision is None else "in_review",
            profile_id=uuid.uuid4(),
        )

    async def search(
        self,
        knowledge: ResolvedKnowledge,
        *,
        query_text: str,
        query_vector: Sequence[float],
        settings: RetrievalSettings,
    ) -> SearchResult:
        self.searches += 1
        ranked = sorted(self.items, key=lambda p: cosine(query_vector, p.embedding), reverse=True)
        passages = tuple(
            replace(p, similarity=cosine(query_vector, p.embedding), dense_rank=i)
            for i, p in enumerate(ranked[: settings.top_k], start=1)
        )
        return SearchResult(
            passages=passages,
            dense_candidates=len(ranked),
            lexical_candidates=0,
            superseded=self.superseded,
        )

    async def passages(self, knowledge: ResolvedKnowledge) -> LoadedContext:
        return LoadedContext(passages=self.items, superseded=self.superseded)


BASE_SETTINGS = ModelSettings(
    model=MODEL,
    temperature=0.0,
    max_output_tokens=256,
    timeout_seconds=60,
    keep_alive="10m",
    version=4,
    retrieval=RetrievalSettings(min_similarity=0.2, min_support=0.3),
)


class Configuration:
    def __init__(self, settings: ModelSettings = BASE_SETTINGS) -> None:
        self.settings = settings

    async def resolve_model_settings(self) -> ModelSettings:
        return self.settings


class NeverBedrock:
    provider_name = "aws.bedrock"
    server_address = "bedrock.example"
    server_port = 443

    async def chat(
        self, *, settings: ModelSettings, messages: Sequence[ChatMessage]
    ) -> ChatCompletion:
        raise AssertionError("Bedrock must not be called")


def _models() -> list[dict[str, object]]:
    return [local_model_entry(), {**local_model_entry(EMBED_MODEL), "digest": "e" * 64}]


async def _run(
    fake: FakeOllama,
    request: ExecutionRequest,
    *,
    prompts: BoundPrompts | None = None,
    knowledge: FakeKnowledge | None = None,
    configuration: Configuration | None = None,
    egress: KnowledgeEgressPolicy | None = None,
) -> tuple[ExecutionResult | Exception, tuple[ReadableSpan, ...]]:
    provider, exporter = in_memory_tracing()
    async with fake.client() as http:
        chat = OllamaChatBackend(http, make_settings())
        engine = ExecutionEngine(
            prompts=prompts or BoundPrompts(),
            backend=chat,
            configuration=configuration or Configuration(),
            tracer_provider=provider,
            bedrock=NeverBedrock(),
            knowledge=knowledge or FakeKnowledge(),
            embeddings=OllamaEmbeddingBackend(
                chat, http, make_settings(knowledge_embedding_dimensions=64)
            ),
            egress=egress,
        )
        try:
            outcome: ExecutionResult | Exception = await engine.execute(request)
        except Exception as exc:
            outcome = exc
    return outcome, exporter.get_finished_spans()


def _employee(message: str = QUESTION) -> ExecutionRequest:
    return ExecutionRequest(
        prompt_key=PROMPT_KEY, user_message=message, channel="employee_assistant"
    )


async def test_grounded_execution_traces_retrieval_and_verifies_citations() -> None:
    fake = FakeOllama(models=_models(), chat_reply="Meals for a full travel day: up to 60 [S1].")
    result, spans = await _run(fake, _employee())

    assert isinstance(result, ExecutionResult)
    assert result.grounding is not None
    assert result.grounding.status == "verified"
    assert result.output_text == "Meals for a full travel day: up to 60 [S1]."
    assert [c.label for c in result.grounding.citations if c.supported] == ["S1"]
    execute = dict(span_named(spans, "ai_engine.execute").attributes or {})
    assert execute["aiops.knowledge.strategy"] == "retrieval"
    assert execute["aiops.knowledge.revision_state"] == "published"
    assert execute["aiops.grounding.status"] == "verified"
    assert execute["aiops.context.window"] == 8192
    retrieve = dict(span_named(spans, "knowledge.retrieve").attributes or {})
    assert retrieve["aiops.retrieval.returned"] == 2
    chunk_ids = retrieve["aiops.retrieval.chunk_ids"]
    assert isinstance(chunk_ids, tuple)
    assert len(chunk_ids) == 2
    assert [s.name for s in spans].count(f"embeddings {EMBED_MODEL}") == 2
    span_named(spans, "knowledge.resolve_revision")
    span_named(spans, "grounding.verify")
    chat = json.loads(next(r.content for r in fake.requests if r.url.path == "/api/chat"))
    assert chat["options"]["num_ctx"] == 8192
    assert "<<excerpt S1 " in chat["messages"][-1]["content"]
    for span in spans:
        assert not set(CONTENT_ATTRIBUTES) & set((span.attributes or {}).keys())
    text = span_text(spans)
    for secret in (MARKER, "Meals", "travel-expense-policy", "business-policies"):
        assert secret not in text


async def test_weak_retrieval_abstains_without_calling_the_model() -> None:
    fake = FakeOllama(models=_models())
    configuration = Configuration(
        replace(BASE_SETTINGS, retrieval=RetrievalSettings(min_similarity=0.99))
    )
    result, spans = await _run(fake, _employee(), configuration=configuration)

    assert isinstance(result, ExecutionResult)
    assert result.output_text == ABSTENTION_TEXT
    assert result.model is None
    assert result.input_tokens is None
    assert result.grounding is not None
    assert result.grounding.status == "abstained"
    assert "/api/chat" not in fake.paths
    assert (
        dict(span_named(spans, "knowledge.retrieve").attributes or {})["aiops.retrieval.outcome"]
        == "abstained"
    )


async def test_unsupported_figures_are_suppressed_and_withheld() -> None:
    reply = "Meals for a full travel day are covered up to 70 [S1]."
    result, _ = await _run(FakeOllama(models=_models(), chat_reply=reply), _employee())

    assert isinstance(result, ExecutionResult)
    assert result.output_text == SUPPRESSION_TEXT
    assert result.grounding is not None
    assert result.grounding.status == "suppressed"
    assert result.grounding.withheld_reply == reply
    assert result.grounding.unsupported_figures == ("70",)


async def test_unpublished_knowledge_is_refused_outside_the_playground() -> None:
    request = replace(_employee(), knowledge=KnowledgeSelector(revision=3))
    knowledge = FakeKnowledge()
    result, _ = await _run(FakeOllama(models=_models()), request, knowledge=knowledge)

    assert isinstance(result, KnowledgeDraftNotPermittedError)
    assert knowledge.selectors == []


async def test_playground_can_select_an_unpublished_revision() -> None:
    request = ExecutionRequest(
        prompt_key=PROMPT_KEY,
        prompt_version=3,
        user_message=QUESTION,
        channel="admin_playground",
        knowledge=KnowledgeSelector(revision=3),
    )
    fake = FakeOllama(models=_models(), chat_reply="Meals for a full travel day: up to 60 [S1].")
    result, spans = await _run(fake, request)

    assert isinstance(result, ExecutionResult)
    assert result.grounding is not None
    assert result.grounding.knowledge.revision == 3
    execute = dict(span_named(spans, "ai_engine.execute").attributes or {})
    assert execute["aiops.knowledge.revision_state"] == "unpublished"


async def test_revision_selection_requires_a_bound_prompt() -> None:
    request = ExecutionRequest(
        prompt_key=PROMPT_KEY,
        prompt_version=1,
        user_message=QUESTION,
        channel="admin_playground",
        knowledge=KnowledgeSelector(revision=1),
    )
    result, _ = await _run(FakeOllama(models=_models()), request, prompts=BoundPrompts(None))
    assert isinstance(result, KnowledgeBindingRequiredError)


async def test_bedrock_with_unlisted_knowledge_is_refused_before_retrieval() -> None:
    fake = FakeOllama(models=_models())
    knowledge = FakeKnowledge()
    configuration = Configuration(
        replace(BASE_SETTINGS, provider="bedrock", keep_alive=None, model="bedrock-model")
    )
    result, _ = await _run(
        fake,
        _employee(),
        knowledge=knowledge,
        configuration=configuration,
        egress=KnowledgeEgressPolicy(["business-policies"], ["bedrock-model"], ""),
    )

    assert isinstance(result, KnowledgeEgressNotPermittedError)
    assert knowledge.searches == 0
    assert "/api/embed" not in fake.paths


async def test_bedrock_target_outside_the_approved_routing_scope_is_refused() -> None:
    fake = FakeOllama(models=_models())
    knowledge = FakeKnowledge()
    configuration = Configuration(
        replace(BASE_SETTINGS, provider="bedrock", keep_alive=None, model="global-profile")
    )
    result, _ = await _run(
        fake,
        _employee(),
        knowledge=knowledge,
        configuration=configuration,
        egress=KnowledgeEgressPolicy(["business-policies"], ["in-region-model"], "APPROVAL-1"),
    )

    assert isinstance(result, KnowledgeEgressNotPermittedError)
    assert knowledge.searches == 0
    assert "/api/embed" not in fake.paths


def test_egress_requires_a_listed_base_an_exact_target_and_an_approval_reference() -> None:
    base, target = "business-policies", "in-region-model"
    assert not KnowledgeEgressPolicy([], [target], "APPROVAL-1").permits(base, target)
    assert not KnowledgeEgressPolicy([base], [], "APPROVAL-1").permits(base, target)
    assert not KnowledgeEgressPolicy([base], [target], "  ").permits(base, target)
    assert not KnowledgeEgressPolicy([base], [target], "APPROVAL-1").permits(base, "other")
    assert KnowledgeEgressPolicy([base], [target], "APPROVAL-1").permits(base, target)
    assert KnowledgeEgressPolicy([base], [target], "APPROVAL-1").bases_for(target) == (base,)
    assert KnowledgeEgressPolicy([base], [target], "").bases_for(target) == ()


def test_knowledge_targets_must_be_enabled_bedrock_targets() -> None:
    enabled = bedrock_targets(["apac.amazon.nova-lite-v1:0"])
    policy = knowledge_egress_policy(["kb"], ["apac.amazon.nova-lite-v1:0"], "REF", enabled)
    assert policy.permits("kb", "apac.amazon.nova-lite-v1:0")
    with pytest.raises(ValueError, match="enabled Bedrock targets"):
        knowledge_egress_policy(["kb"], ["apac.amazon.nova-pro-v1:0"], "REF", enabled)
    with pytest.raises(ValueError, match="enabled Bedrock targets"):
        knowledge_egress_policy(["kb"], [BEDROCK_MODEL], "REF", ())


class RecordingBedrock:
    provider_name = "aws.bedrock"
    server_address = "bedrock-runtime.ap-south-1.amazonaws.com"
    server_port = 443

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls: list[tuple[ModelSettings, tuple[ChatMessage, ...]]] = []

    async def chat(
        self, *, settings: ModelSettings, messages: Sequence[ChatMessage]
    ) -> ChatCompletion:
        self.calls.append((settings, tuple(messages)))
        return ChatCompletion(
            text=self.reply,
            response_model=None,
            finish_reason="end_turn",
            input_tokens=900,
            output_tokens=30,
            provider_attributes={semconv.BEDROCK_LATENCY_MS: 412},
        )


async def test_authorized_bedrock_uses_the_same_grounded_path_with_local_embeddings() -> None:
    fake = FakeOllama(models=_models())
    bedrock = RecordingBedrock("Meals for a full travel day: up to 60 [S1].")
    settings = replace(
        BASE_SETTINGS, provider="bedrock", keep_alive=None, model=BEDROCK_MODEL, version=7
    )
    provider, exporter = in_memory_tracing()
    async with fake.client() as http:
        chat = OllamaChatBackend(http, make_settings())
        engine = ExecutionEngine(
            prompts=BoundPrompts(),
            backend=chat,
            configuration=Configuration(settings),
            tracer_provider=provider,
            bedrock=bedrock,
            knowledge=FakeKnowledge(superseded=2),
            embeddings=OllamaEmbeddingBackend(
                chat, http, make_settings(knowledge_embedding_dimensions=64)
            ),
            egress=KnowledgeEgressPolicy(["business-policies"], [BEDROCK_MODEL], "APPROVAL-1"),
        )
        result = await engine.execute(_employee())

    assert result.grounding is not None
    assert result.grounding.status == "verified"
    assert result.model == BEDROCK_MODEL
    ((sent_settings, messages),) = bedrock.calls
    assert sent_settings.context_window is None
    assert GROUNDING_GUIDANCE in messages[0].content
    assert "<<excerpt S1 " in messages[-1].content
    assert "/api/chat" not in fake.paths
    assert fake.paths.count("/api/embed") == 2  # the query, then the answer for verification
    finished = exporter.get_finished_spans()
    spans = {span.name: span for span in finished}
    model_call = spans[f"chat {BEDROCK_MODEL}"].attributes or {}
    assert model_call["gen_ai.provider.name"] == "aws.bedrock"
    assert model_call["gen_ai.request.model"] == BEDROCK_MODEL
    assert "gen_ai.response.model" not in model_call
    assert model_call["gen_ai.usage.input_tokens"] == 900
    assert model_call[semconv.BEDROCK_LATENCY_MS] == 412
    execute = spans["ai_engine.execute"].attributes or {}
    assert execute["aiops.context.window"] == BEDROCK_KNOWLEDGE_CONTEXT_TOKENS
    assert execute["aiops.grounding.status"] == "verified"
    assert execute["aiops.citations.verified"] == 1
    retrieve = spans["knowledge.retrieve"].attributes or {}
    assert retrieve["aiops.retrieval.superseded"] == 2
    embeddings = [s for s in finished if s.name.startswith("embeddings ")]
    assert len(embeddings) == 2
    assert all((s.attributes or {})["gen_ai.provider.name"] == "ollama" for s in embeddings)
    assert not set(CONTENT_ATTRIBUTES) & {key for s in finished for key in (s.attributes or {})}
    assert MARKER not in span_text(finished)


async def test_full_context_over_the_budget_is_refused_not_truncated() -> None:
    fake = FakeOllama(models=_models())
    configuration = Configuration(
        replace(BASE_SETTINGS, retrieval=RetrievalSettings(max_context_chars=500))
    )
    long_passages = tuple(_passage(f"{HOTELS} " * 4, f"TE-0{n} Rule") for n in range(4))
    result, _ = await _run(
        fake,
        _employee(),
        prompts=BoundPrompts("full_context"),
        knowledge=FakeKnowledge(long_passages),
        configuration=configuration,
    )
    assert isinstance(result, KnowledgeContextTooLargeError)
    assert "/api/chat" not in fake.paths


async def test_a_filled_context_window_fails_closed() -> None:
    body = {**chat_response_body(), "prompt_eval_count": 8192}
    fake = FakeOllama(models=_models(), chat_body=json.dumps(body).encode())
    result, _ = await _run(fake, _employee())
    assert isinstance(result, ContextExhaustedError)


async def test_embedding_guard_and_contract() -> None:
    fake = FakeOllama(models=_models())
    async with fake.client() as http:
        chat = OllamaChatBackend(http, make_settings())
        backend = OllamaEmbeddingBackend(
            chat, http, make_settings(knowledge_embedding_dimensions=64)
        )
        result = await backend.embed(inputs=["meal allowance"], purpose="query")
        assert [len(vector) for vector in result.vectors] == [64]
        sent = json.loads(next(r.content for r in fake.requests if r.url.path == "/api/embed"))
        assert sent["truncate"] is False
        assert sent["input"] == ["search_query: meal allowance"]

        wrong_dims = OllamaEmbeddingBackend(chat, http, make_settings())
        with pytest.raises(LLMContractError):
            await wrong_dims.embed(inputs=["x"], purpose="document")
        cloud = OllamaEmbeddingBackend(
            chat, http, make_settings(knowledge_embedding_model="nomic-embed-text:cloud")
        )
        with pytest.raises(ModelNotPermittedError):
            await cloud.embed(inputs=["x"], purpose="query")
        customer = OllamaEmbeddingBackend(
            chat,
            http,
            make_settings(model_deployment_mode="customer", knowledge_embedding_dimensions=64),
        )
        with pytest.raises(ModelNotPermittedError):
            await customer.embed(inputs=["x"], purpose="query")


async def test_embedding_only_models_never_appear_or_run_as_generation_models() -> None:
    fake = FakeOllama(models=_models(), capabilities={EMBED_MODEL: ["embedding"]})
    async with fake.client() as http:
        chat = OllamaChatBackend(http, make_settings())
        assert await chat.local_model_names() == [MODEL]
        with pytest.raises(ModelNotPermittedError):
            await chat.ensure_generation_model(EMBED_MODEL)
        await chat.ensure_generation_model(MODEL)
        with pytest.raises(ModelNotPermittedError):
            await chat.chat(
                settings=ModelSettings(EMBED_MODEL, 0.1, 64, 30, "1m", 1),
                messages=[ChatMessage(role="user", content="hi")],
            )


def test_audit_snapshots_keep_only_safe_knowledge_fields() -> None:
    snapshot = _snapshot(
        "knowledge_revision",
        {
            "version": 3,
            "status": "in_review",
            "manifest_sha256": "a" * 64,
            "document_count": 2,
            "title": "Confidential plan",
            "status_note": "free text",
        },
    )
    assert snapshot == {
        "version": 3,
        "status": "in_review",
        "manifest_sha256": "a" * 64,
        "document_count": 2,
    }
