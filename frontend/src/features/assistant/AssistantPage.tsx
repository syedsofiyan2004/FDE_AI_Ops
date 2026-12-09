import { ArrowUpRight, RotateCcw, Send } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { BrandMark, PRODUCT_NAME } from "@/components/brand";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { StatusPill } from "@/components/ui/status-pill";
import { Textarea } from "@/components/ui/textarea";
import { AiMessage, ReferenceLine, ThinkingBubble, UserBubble } from "@/features/assistant/ConversationParts";
import { looksLikeCredentialOffer } from "@/features/assistant/safety";
import { SUGGESTED_QUESTIONS } from "@/features/assistant/suggestions";
import type { Turn, UserTurn } from "@/features/assistant/turns";
import {
  AssistantApiError,
  MAX_MESSAGE_CHARS,
  capCharacters,
  sendAssistantMessage,
  type ChatTurn,
} from "@/lib/api";
import { cn } from "@/lib/utils";

interface DisplayedError {
  message: string;
  traceId: string | null;
}

function toHistory(turns: readonly Turn[]): ChatTurn[] {
  return turns.flatMap((turn): ChatTurn[] => {
    if (turn.role === "ai") return [{ role: "assistant", content: turn.content }];
    return turn.variant === "typed" ? [{ role: "user", content: turn.content }] : [];
  });
}

/** The reference application: a small policy assistant that produces genuine executions for the admin workspace. */
export function AssistantPage() {
  const questionId = useId();
  const composer = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const nextId = useRef(1);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<DisplayedError | null>(null);

  const trimmedDraft = draft.trim();
  const canSend = !pending && trimmedDraft.length > 0;
  const welcome = turns.length === 0 && !pending && error === null;

  useEffect(() => {
    document.title = `Policy Assistant · Reference Application · ${PRODUCT_NAME}`;
  }, []);

  useEffect(() => {
    const target = end.current;
    if (turns.length > 0 && target && typeof target.scrollIntoView === "function") {
      target.scrollIntoView({ block: "end", behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }
  }, [turns, pending, error]);

  function userTurn(variant: UserTurn["variant"], content: string): UserTurn {
    return { id: nextId.current++, role: "user", variant, content };
  }

  async function submit() {
    if (!canSend) return;
    const message = trimmedDraft;
    if (looksLikeCredentialOffer(message)) {
      // The text is never added to the conversation, sent to the API or kept anywhere.
      setTurns([...turns, userTurn("withheld", "")]);
      setDraft("");
      setError(null);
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
      setTurns((current) => [...current, { id: nextId.current++, role: "ai", content: reply.reply, meta: reply }]);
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

  function suggest(question: string) {
    setDraft(question);
    composer.current?.focus();
  }

  function startNewConversation() {
    setTurns([]);
    setError(null);
    setDraft("");
    nextId.current = 1;
  }

  return (
    <div className="flex min-h-svh flex-col bg-background">
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-3">
          <div className="flex min-w-0 items-center gap-3">
            <BrandMark />
            <div className="min-w-0">
              <p className="text-[0.6875rem] leading-tight font-semibold tracking-widest text-muted-foreground uppercase">
                {PRODUCT_NAME} · Reference Application
              </p>
              <h1 className="text-lg leading-tight font-semibold">Policy Assistant</h1>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusPill tone="warning">Preview</StatusPill>
            <Button variant="outline" size="sm" onClick={startNewConversation} disabled={pending || (turns.length === 0 && error === null)}>
              <RotateCcw aria-hidden="true" /> New conversation
            </Button>
            <Button asChild variant="ghost" size="sm">
              <a href="/admin">Admin workspace <ArrowUpRight aria-hidden="true" /></a>
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-5 px-4 py-6 sm:py-8">
        {welcome && (
          <section aria-labelledby="welcome-title" className="space-y-4">
            <div>
              <h2 id="welcome-title" className="text-2xl font-semibold tracking-tight sm:text-3xl">Ask about the travel and expense policy</h2>
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-muted-foreground">
                Answers are generated from the reference policy (TE) by the same execution engine the admin workspace
                manages. Each answer has a reference ID that administrators can investigate in Observability.
              </p>
            </div>
            <div role="group" aria-label="Suggested questions" className="flex flex-wrap gap-2">
              {SUGGESTED_QUESTIONS.map((question) => (
                <button key={question} type="button" onClick={() => suggest(question)}
                  className="rounded-full border bg-card px-3.5 py-1.5 text-sm shadow-xs transition-colors duration-150 hover:border-primary/60 hover:bg-accent">
                  {question}
                </button>
              ))}
            </div>
          </section>
        )}

        {!welcome && (
          <section aria-label="Conversation" aria-live="polite" className="flex flex-col gap-4">
            {turns.map((turn) => (turn.role === "user" ? <UserBubble key={turn.id} turn={turn} /> : <AiMessage key={turn.id} turn={turn} />))}
            {pending && <ThinkingBubble />}
            {error && (
              <Alert variant="destructive">
                <AlertTitle>The assistant could not answer</AlertTitle>
                <AlertDescription>
                  <p>{error.message}</p>
                  {error.traceId ? (
                    <>
                      <ReferenceLine traceId={error.traceId} testId="error-trace-id" />
                      <p>An administrator can open this reference ID to see what failed. Your question is still in the box below.</p>
                    </>
                  ) : (
                    <p>No reference ID is available for this error. Your question is still in the box below; try again shortly.</p>
                  )}
                </AlertDescription>
              </Alert>
            )}
            <div ref={end} aria-hidden="true" />
          </section>
        )}

        <div className={cn("space-y-2", !welcome && "sticky bottom-0 z-10 -mx-4 bg-background/95 px-4 pt-2 pb-3 backdrop-blur")}>
          <form onSubmit={handleSubmit} className="space-y-2">
            <Label htmlFor={questionId} className="sr-only">Your question</Label>
            <div className="flex items-end gap-2 rounded-2xl border border-input bg-card p-2 shadow-xs transition-[border-color,box-shadow] focus-within:border-ring focus-within:ring-[3px] focus-within:ring-ring/50">
              <Textarea ref={composer} id={questionId} value={draft} rows={1} readOnly={pending} aria-busy={pending}
                onChange={(event) => setDraft(capCharacters(event.target.value, MAX_MESSAGE_CHARS))}
                onKeyDown={handleKeyDown}
                className="max-h-40 min-h-11 resize-none border-0 bg-transparent px-2 shadow-none focus-visible:ring-0"
                placeholder="Ask a question, for example: Do I need a receipt for a 12 euro taxi ride?" />
              <Button type="submit" disabled={!canSend} className="h-11 shrink-0 rounded-xl px-4">
                <Send aria-hidden="true" /> <span>Send</span>
              </Button>
            </div>
            <p className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs text-muted-foreground">
              <span>Press Enter to send, Shift+Enter for a new line.</span>
              <span>{Array.from(draft).length}/{MAX_MESSAGE_CHARS}</span>
            </p>
          </form>
        </div>

        <p className="text-xs text-muted-foreground">
          Answers come from a local model and can be wrong. The assistant cannot book travel or handle claims, and
          conversations are not saved.
        </p>
      </main>
    </div>
  );
}
