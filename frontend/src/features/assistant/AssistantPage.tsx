import {
  ArrowUpRight, ChevronRight, Clock, KeyRound, Laptop, MailWarning, Network, PackagePlus, RotateCcw, Send,
  ShieldAlert, ShieldCheck, Sparkles, type LucideIcon,
} from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { BrandMark } from "@/components/brand";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { StatusPill } from "@/components/ui/status-pill";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import {
  AiMessage, GuidedMessage, ReferenceLine, ThinkingBubble, UserBubble,
} from "@/features/assistant/ConversationParts";
import {
  SCENARIOS, getNode, getScenario, guidedHistoryText, suggestScenario, type GuidedOption, type ScenarioId,
} from "@/features/assistant/guided-support";
import { looksLikeActionRequest, looksLikeCredentialOffer } from "@/features/assistant/safety";
import { buildSupportSummary } from "@/features/assistant/support-summary";
import type { GuidedTurn, Turn, UserTurn } from "@/features/assistant/turns";
import {
  AssistantApiError,
  MAX_MESSAGE_CHARS,
  capCharacters,
  sendAssistantMessage,
  type ChatTurn,
} from "@/lib/api";

interface DisplayedError {
  message: string;
  traceId: string | null;
}

const scenarioIcons: Record<ScenarioId, LucideIcon> = {
  signin: KeyRound,
  vpn: Network,
  software: PackagePlus,
  laptop: Laptop,
  phishing: MailWarning,
  hours: Clock,
};

/** Replies that navigate or close a conversation rather than describe the problem; they stay out of the support summary. */
const NAVIGATION_LABELS = new Set([
  "That fixed it", "That solved it", "I still need help", "Choose another topic", ...SCENARIOS.map((scenario) => scenario.title),
]);

function isNavigation(label: string): boolean {
  return NAVIGATION_LABELS.has(label) || label.startsWith("Guided help: ");
}

function greeting(now: Date): string {
  const hour = now.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function toHistory(turns: readonly Turn[]): ChatTurn[] {
  const history: ChatTurn[] = [];
  for (const turn of turns) {
    if (turn.role === "ai") {
      history.push({ role: "assistant", content: turn.content });
    } else if (turn.role === "guided") {
      history.push({ role: "assistant", content: guidedHistoryText(getNode(turn.nodeId)) });
    } else if (turn.variant !== "withheld") {
      history.push({ role: "user", content: turn.content });
    }
  }
  return history;
}

/** Facts for the support summary, taken only from fixed options, reviewed sources and genuine references. */
function summaryFor(turns: readonly Turn[]): string {
  const guidedNodes = turns.flatMap((turn) => (turn.role === "guided" ? [getNode(turn.nodeId)] : []));
  const lastGuidedScenario = [...guidedNodes].reverse().find((node) => node.scenario !== null)?.scenario ?? null;
  const lastSuggested = [...turns].reverse().flatMap((turn) => (turn.role === "ai" && turn.suggested ? [turn.suggested] : []))[0] ?? null;
  const scenario = lastGuidedScenario ?? lastSuggested;
  return buildSupportSummary({
    topic: scenario ? getScenario(scenario).title : "General IT question",
    choices: turns.flatMap((turn) =>
      turn.role === "user" && turn.variant === "choice" && !isNavigation(turn.content) ? [turn.content] : [],
    ),
    guidance: guidedNodes.map((node) => node.source).filter((source) => source.startsWith("Demo IT policy")),
    references: turns.flatMap((turn) => (turn.role === "ai" ? [turn.meta.trace_id] : [])),
    now: new Date(),
  });
}

export function AssistantPage() {
  const questionId = useId();
  const composer = useRef<HTMLTextAreaElement>(null);
  const transcript = useRef<HTMLElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const nextId = useRef(1);
  const focusOptions = useRef(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<DisplayedError | null>(null);

  const trimmedDraft = draft.trim();
  const canSend = !pending && trimmedDraft.length > 0;
  const welcome = turns.length === 0 && !pending && error === null;
  const started = !welcome;
  const lastTurn = turns.at(-1);

  useEffect(() => {
    document.title = "ResolveIT Assistant";
  }, []);

  useEffect(() => {
    if (turns.length === 0) return;
    if (focusOptions.current && !pending) {
      focusOptions.current = false;
      transcript.current?.querySelector<HTMLElement>("[data-latest-options] [data-reply-option]")?.focus({ preventScroll: true });
    }
    const target = end.current;
    if (target && typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ block: "end", behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }
  }, [turns, pending, error]);

  function userTurn(variant: UserTurn["variant"], content: string): UserTurn {
    return { id: nextId.current++, role: "user", variant, content };
  }

  function guidedTurn(nodeId: string, before: readonly Turn[]): GuidedTurn {
    const node = getNode(nodeId);
    return { id: nextId.current++, role: "guided", nodeId, summary: node.handoff ? summaryFor(before) : null };
  }

  function chooseOption(option: GuidedOption) {
    if (pending) return;
    const before = [...turns, userTurn("choice", option.label)];
    focusOptions.current = true;
    setError(null);
    setTurns([...before, guidedTurn(option.next, before)]);
  }

  function startTopics() {
    if (pending) return;
    focusOptions.current = true;
    setError(null);
    setTurns([...turns, guidedTurn("general.topics", turns)]);
  }

  async function submit() {
    if (!canSend) {
      return;
    }
    const message = trimmedDraft;
    if (looksLikeCredentialOffer(message)) {
      // The text is never added to the conversation, sent to the API or kept anywhere.
      const before = [...turns, userTurn("withheld", "")];
      setDraft("");
      setError(null);
      setTurns([...before, guidedTurn("general.credential-offer", before)]);
      return;
    }
    if (looksLikeActionRequest(message)) {
      const before = [...turns, userTurn("typed", message)];
      setDraft("");
      setError(null);
      setTurns([...before, guidedTurn("general.action-request", before)]);
      return;
    }
    const previousTurns = toHistory(turns);
    const asked = userTurn("typed", message);
    setTurns([...turns, asked]);
    setDraft("");
    setError(null);
    setPending(true);
    try {
      const reply = await sendAssistantMessage(message, previousTurns);
      const answer: Turn = {
        id: nextId.current++, role: "ai", content: reply.reply, meta: reply, suggested: suggestScenario(message),
      };
      setTurns((current) => [...current, answer]);
    } catch (caught) {
      setTurns((current) => current.filter((turn) => turn.id !== asked.id));
      setDraft(message);
      setError(
        caught instanceof AssistantApiError
          ? { message: caught.message, traceId: caught.traceId }
          : { message: "Something unexpected went wrong. Try again.", traceId: null },
      );
    } finally {
      setPending(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submit();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void submit();
    }
  }

  function startNewConversation() {
    setTurns([]);
    setError(null);
    setDraft("");
    nextId.current = 1;
  }

  const composerForm = (
    <form
      onSubmit={handleSubmit}
      className="space-y-2"
    >
      <Label htmlFor={questionId} className="sr-only">Your question</Label>
      <div className="flex items-end gap-2 rounded-2xl border border-input bg-card p-2 shadow-xs transition-[border-color,box-shadow] focus-within:border-ring focus-within:ring-[3px] focus-within:ring-ring/50">
        <Textarea
          ref={composer}
          id={questionId}
          value={draft}
          onChange={(event) => setDraft(capCharacters(event.target.value, MAX_MESSAGE_CHARS))}
          onKeyDown={handleKeyDown}
          rows={1}
          readOnly={pending}
          aria-busy={pending}
          className="max-h-40 min-h-11 resize-none border-0 bg-transparent px-2 shadow-none focus-visible:ring-0"
          placeholder="Describe the problem in your own words, for example: Outlook keeps asking for my password"
        />
        <Button type="submit" disabled={!canSend} className="h-11 shrink-0 rounded-xl px-4">
          <Send aria-hidden="true" />
          <span>Send</span>
        </Button>
      </div>
      <p className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-muted-foreground">
        <span>Press Enter to send, Shift+Enter for a new line. Please don&apos;t type passwords or one-time codes.</span>
        <span>{Array.from(draft).length}/{MAX_MESSAGE_CHARS}</span>
      </p>
    </form>
  );

  return (
    <div className="flex min-h-svh flex-col bg-background">
      <header className="bg-navy text-navy-foreground">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-3.5">
          <div className="flex min-w-0 items-center gap-3">
            <BrandMark />
            <div className="min-w-0">
              <p className="text-[0.6875rem] leading-tight font-semibold tracking-widest text-navy-foreground/70 uppercase">ResolveIT · IT support</p>
              <h1 className="text-lg leading-tight font-semibold">ResolveIT Assistant</h1>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill tone="warning">Synthetic demo</StatusPill>
            <Button asChild variant="ghost" size="sm" className="text-navy-foreground hover:bg-white/10 hover:text-navy-foreground">
              <a href="/admin">Admin Centre <ArrowUpRight aria-hidden="true" /></a>
            </Button>
            <Button
              variant="outline"
              size="sm"
              className="border-white/30 bg-transparent text-navy-foreground hover:bg-white/10 hover:text-navy-foreground"
              onClick={startNewConversation}
              disabled={pending || (turns.length === 0 && error === null)}
            >
              <RotateCcw aria-hidden="true" />
              New conversation
            </Button>
          </div>
        </div>
        <div className="border-t border-white/10 bg-black/15">
          <p className="mx-auto flex max-w-4xl items-start gap-2 px-4 py-2 text-xs leading-relaxed">
            <ShieldAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            <span>
              Synthetic demonstration with fictional data. Never type passwords or one-time codes. This assistant gives
              guidance only: it cannot reset a password, raise a ticket or change anything for you.
            </span>
          </p>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-5 px-4 py-6 sm:py-8">
        {welcome ? (
          <section aria-labelledby="welcome-title" className="motion-safe:animate-in motion-safe:fade-in motion-safe:duration-200">
            <p className="text-xs font-semibold tracking-widest text-primary uppercase">{greeting(new Date())}</p>
            <h2 id="welcome-title" className="mt-1.5 text-3xl font-semibold tracking-tight sm:text-4xl">How can we help?</h2>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground">
              Describe the problem in your own words, or choose a common issue for step-by-step guided help.
            </p>
          </section>
        ) : null}

        {started ? (
          <section
            ref={transcript}
            aria-label="Conversation"
            aria-live="polite"
            className="flex flex-col gap-4"
          >
            {turns.map((turn) => {
              const latest = turn.id === lastTurn?.id && !pending;
              if (turn.role === "user") return <UserBubble key={turn.id} turn={turn} />;
              if (turn.role === "guided") return <GuidedMessage key={turn.id} turn={turn} latest={latest} onChoose={chooseOption} />;
              return <AiMessage key={turn.id} turn={turn} latest={latest} onChoose={chooseOption} />;
            })}
            {pending ? <ThinkingBubble /> : null}
            {error ? (
              <Alert variant="destructive">
                <AlertTitle>The assistant could not answer</AlertTitle>
                <AlertDescription>
                  <p>{error.message}</p>
                  {error.traceId ? (
                    <>
                      <ReferenceLine traceId={error.traceId} testId="error-trace-id" />
                      <p>Give this reference ID to IT support so they can find out what happened. Your question is still in the box below.</p>
                    </>
                  ) : (
                    <p>No reference ID is available for this error. Your question is still in the box below; try again shortly.</p>
                  )}
                </AlertDescription>
              </Alert>
            ) : null}
            <div ref={end} aria-hidden="true" />
          </section>
        ) : null}

        <div className={cn("space-y-2", !welcome && "sticky bottom-0 z-10 -mx-4 bg-background/95 px-4 pt-2 pb-3 backdrop-blur")}>
          {!welcome && lastTurn && lastTurn.role !== "user" ? (
            <Button variant="link" size="sm" className="h-auto p-0 text-xs" onClick={startTopics} disabled={pending}>
              Browse all topics
            </Button>
          ) : null}
          {composerForm}
        </div>

        {welcome ? (
          <>
            <div className="grid gap-2 text-xs sm:grid-cols-2">
              <p className="flex items-start gap-2 rounded-lg border border-info-border bg-info-soft px-3 py-2">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" />
                <span><strong>Guided help</strong> uses reviewed demo policy. No AI is involved.</span>
              </p>
              <p className="flex items-start gap-2 rounded-lg border border-warning-border bg-warning-soft px-3 py-2">
                <Sparkles className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
                <span><strong>Typed questions</strong> go to a local AI model. <strong>Answers are AI-generated and may be inaccurate</strong></span>
              </p>
            </div>
            <section aria-labelledby="common-title" className="space-y-3">
              <h3 id="common-title" className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">Common issues</h3>
              <div role="group" aria-label="Common issues" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {SCENARIOS.map((scenario) => {
                  const Icon = scenarioIcons[scenario.id];
                  return (
                    <button
                      key={scenario.id}
                      type="button"
                      onClick={() => chooseOption({ label: scenario.title, next: scenario.start })}
                      className="group flex items-start gap-3 rounded-xl border bg-card p-4 text-left shadow-xs transition-[border-color,box-shadow,transform] duration-150 hover:border-primary/50 hover:shadow-sm motion-safe:hover:-translate-y-px"
                    >
                      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-secondary text-secondary-foreground">
                        <Icon className="size-4" aria-hidden="true" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm leading-snug font-semibold">{scenario.title}</span>
                        <span className="mt-0.5 block text-xs text-muted-foreground">{scenario.blurb}</span>
                      </span>
                      <ChevronRight className="mt-1 size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
                    </button>
                  );
                })}
              </div>
            </section>
          </>
        ) : null}

        <p className="text-xs text-muted-foreground">
          Need more help? Contact the IT service desk. Conversations are not saved: keep the reference ID of an
          AI-generated answer if you need to report a problem. Guided help has no reference ID because no AI is used.
        </p>
      </main>
    </div>
  );
}
