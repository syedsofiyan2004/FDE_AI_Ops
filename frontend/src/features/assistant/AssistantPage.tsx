import { ArrowUpRight, KeyRound, Laptop, LoaderCircle, MessageCircleQuestion, Network, PackagePlus, RotateCcw, Send } from "lucide-react";
import { useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { CopyButton } from "@/components/ui/copy-button";
import { Label } from "@/components/ui/label";
import { Notice } from "@/components/ui/notice";
import { StatusPill } from "@/components/ui/status-pill";
import { Textarea } from "@/components/ui/textarea";
import {
  AssistantApiError,
  MAX_MESSAGE_CHARS,
  capCharacters,
  sendAssistantMessage,
  type AssistantReply,
  type ChatTurn,
} from "@/lib/api";

interface UserTurn {
  id: number;
  role: "user";
  content: string;
}

interface AssistantTurn {
  id: number;
  role: "assistant";
  content: string;
  meta: AssistantReply;
}

type Turn = UserTurn | AssistantTurn;

interface DisplayedError {
  message: string;
  traceId: string | null;
}

/**
 * Starter questions. Each one is covered by the seeded IT support policy (VPN, password reset, laptop faults
 * and software requests). Choosing one only fills the question box; the employee still presses Send.
 */
const suggestions = [
  { icon: Network, title: "Connect to the VPN", question: "How do I connect to the VPN?" },
  { icon: KeyRound, title: "Reset my password", question: "How do I reset my password?" },
  { icon: Laptop, title: "Laptop problem", question: "What should I do if my laptop is faulty?" },
  { icon: PackagePlus, title: "Request software", question: "How do I request new software?" },
] as const;

function formatLatency(latencyMs: number): string {
  return `${(latencyMs / 1000).toFixed(1)} s`;
}

function ReferenceLine({ traceId, testId }: { traceId: string; testId: string }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
      <span className="text-xs font-medium text-muted-foreground">Reference ID</span>
      <code data-testid={testId} className="rounded bg-muted px-1.5 py-0.5 text-xs break-all select-all">{traceId}</code>
      <CopyButton value={traceId} />
    </div>
  );
}

function AssistantReplyCard({ turn }: { turn: AssistantTurn }) {
  const { meta } = turn;
  return (
    <Card className="gap-3 py-4">
      <CardContent className="space-y-3">
        <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">IT Help assistant</p>
        <p className="text-[0.9375rem] leading-relaxed whitespace-pre-wrap">{turn.content}</p>
        {meta.finish_reason === "length" && (
          <Notice tone="warning" title="This answer may be cut short">
            <p>It reached the length limit. Ask a narrower question, or contact the IT service desk.</p>
          </Notice>
        )}
        <p className="text-xs text-muted-foreground">
          Guidance only. Nothing has been changed, requested or reported for you.
        </p>
      </CardContent>
      <CardFooter className="flex-col items-stretch gap-2 border-t pt-4 [.border-t]:pt-4">
        <ReferenceLine traceId={meta.trace_id} testId="reply-trace-id" />
        <details className="text-xs text-muted-foreground">
          <summary className="w-fit cursor-pointer rounded py-1 select-none hover:text-foreground">Technical details</summary>
          <dl className="mt-2 grid w-full grid-cols-[auto_1fr] gap-x-4 gap-y-1 sm:grid-cols-[auto_1fr_auto_1fr]">
            <dt>Prompt</dt>
            <dd data-testid="reply-prompt" className="text-foreground">
              {meta.prompt.key} v{meta.prompt.version}
            </dd>
            <dt>Model</dt>
            <dd data-testid="reply-model" className="text-foreground">
              {meta.model}
            </dd>
            <dt>Latency</dt>
            <dd data-testid="reply-latency" className="text-foreground">
              {formatLatency(meta.latency_ms)}
            </dd>
            <dt>Tokens</dt>
            <dd data-testid="reply-tokens" className="text-foreground">
              {meta.usage.input_tokens ?? "?"} in / {meta.usage.output_tokens ?? "?"} out
            </dd>
          </dl>
        </details>
      </CardFooter>
    </Card>
  );
}

export function AssistantPage() {
  const questionId = useId();
  const composer = useRef<HTMLTextAreaElement>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<DisplayedError | null>(null);
  const [nextId, setNextId] = useState(1);

  const trimmedDraft = draft.trim();
  const canSend = !pending && trimmedDraft.length > 0;
  const welcome = turns.length === 0 && !pending && error === null;

  async function submit() {
    if (!canSend) {
      return;
    }
    const message = trimmedDraft;
    const previousTurns: ChatTurn[] = turns.map(({ role, content }) => ({ role, content }));
    const userTurn: UserTurn = { id: nextId, role: "user", content: message };
    setNextId(nextId + 2);
    setTurns([...turns, userTurn]);
    setDraft("");
    setError(null);
    setPending(true);
    try {
      const reply = await sendAssistantMessage(message, previousTurns);
      setTurns((current) => [
        ...current,
        { id: userTurn.id + 1, role: "assistant", content: reply.reply, meta: reply },
      ]);
    } catch (caught) {
      setTurns((current) => current.filter((turn) => turn.id !== userTurn.id));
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
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      void submit();
    }
  }

  function startNewConversation() {
    setTurns([]);
    setError(null);
    setDraft("");
  }

  function chooseSuggestion(question: string) {
    setDraft(question);
    composer.current?.focus();
  }

  return (
    <div className="min-h-svh bg-background">
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
              <MessageCircleQuestion className="size-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-base leading-tight font-semibold">Halcyon Freight IT Help</h1>
              <p className="text-xs text-muted-foreground">Employee IT support assistant</p>
            </div>
            <StatusPill tone="warning" className="hidden sm:inline-flex">Synthetic demo</StatusPill>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="ghost">
              <a href="/admin">Admin workspace <ArrowUpRight aria-hidden="true" /></a>
            </Button>
            <Button
              variant="outline"
              onClick={startNewConversation}
              disabled={pending || (turns.length === 0 && error === null)}
            >
              <RotateCcw aria-hidden="true" />
              New conversation
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-3xl flex-col gap-5 px-4 py-6 sm:py-8">
        <Notice tone="warning" title="Answers are AI-generated and may be inaccurate">
          <p>
            Do not enter passwords, one-time codes or personal information. This assistant gives guidance only:
            it cannot reset a password, raise a ticket or change anything for you. For urgent issues, contact the
            IT service desk.
          </p>
        </Notice>

        {welcome ? (
          <section aria-labelledby="welcome-title" className="space-y-4 motion-safe:animate-in motion-safe:fade-in motion-safe:duration-200">
            <div>
              <p className="text-xs font-semibold tracking-widest text-primary uppercase">Workplace IT support</p>
              <h2 id="welcome-title" className="mt-1.5 text-2xl font-semibold tracking-tight sm:text-3xl">
                How can we help you today?
              </h2>
              <p className="mt-1.5 text-sm text-muted-foreground">
                Ask about the IT support policy, or choose a starting point. Choosing one only fills in the
                question box; nothing is sent until you do.
              </p>
            </div>
            <div role="group" aria-label="Suggested questions" className="grid gap-3 sm:grid-cols-2">
              {suggestions.map(({ icon: Icon, title, question }) => (
                <button
                  key={title}
                  type="button"
                  onClick={() => chooseSuggestion(question)}
                  className="group flex items-start gap-3 rounded-xl border bg-card p-4 text-left shadow-xs transition-[border-color,box-shadow,transform] duration-150 hover:border-primary/50 hover:shadow-sm motion-safe:hover:-translate-y-px"
                >
                  <span className="grid size-9 shrink-0 place-items-center rounded-md bg-secondary text-secondary-foreground">
                    <Icon className="size-4" aria-hidden="true" />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold">{title}</span>
                    <span className="block text-sm text-muted-foreground">{question}</span>
                  </span>
                </button>
              ))}
            </div>
          </section>
        ) : null}

        <section aria-label="Conversation" aria-live="polite" className="flex flex-col gap-3 empty:hidden">
          {turns.map((turn) =>
            turn.role === "user" ? (
              <div
                key={turn.id}
                className="ml-auto max-w-[85%] rounded-xl rounded-br-sm bg-primary px-4 py-2.5 text-sm whitespace-pre-wrap text-primary-foreground"
              >
                <span className="sr-only">You asked: </span>
                {turn.content}
              </div>
            ) : (
              <AssistantReplyCard key={turn.id} turn={turn} />
            ),
          )}
          {pending ? (
            <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
              <LoaderCircle className="size-4 motion-safe:animate-spin" aria-hidden="true" />
              Generating an answer. This can take up to a minute.
            </p>
          ) : null}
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
        </section>

        <form onSubmit={handleSubmit} className="flex flex-col gap-2 rounded-xl border bg-card p-4 shadow-xs">
          <Label htmlFor={questionId}>Your question</Label>
          <Textarea
            ref={composer}
            id={questionId}
            value={draft}
            onChange={(event) => setDraft(capCharacters(event.target.value, MAX_MESSAGE_CHARS))}
            onKeyDown={handleKeyDown}
            rows={3}
            readOnly={pending}
            aria-busy={pending}
            className="min-h-24 bg-background"
            placeholder="Describe your IT issue. Do not share passwords or personal details."
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs text-muted-foreground">
              {Array.from(draft).length}/{MAX_MESSAGE_CHARS} characters. Press Ctrl+Enter to send.
            </span>
            <Button type="submit" disabled={!canSend}>
              <Send aria-hidden="true" />
              Send
            </Button>
          </div>
        </form>

        <p className="text-xs text-muted-foreground">
          Need more help? Contact the IT service desk. Conversations are not saved: keep the reference ID if you
          need to report a problem.
        </p>
      </main>
    </div>
  );
}
