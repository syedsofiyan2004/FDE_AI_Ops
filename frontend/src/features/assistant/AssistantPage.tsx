import { Info, LoaderCircle, RotateCcw, Send } from "lucide-react";
import { useId, useState, type FormEvent, type KeyboardEvent } from "react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  AssistantApiError,
  MAX_MESSAGE_CHARS,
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

function formatLatency(latencyMs: number): string {
  return `${(latencyMs / 1000).toFixed(1)} s`;
}

function AssistantReplyCard({ turn }: { turn: AssistantTurn }) {
  const { meta } = turn;
  return (
    <Card className="gap-4 py-4">
      <CardContent>
        <p className="text-sm leading-relaxed whitespace-pre-wrap">{turn.content}</p>
      </CardContent>
      <CardFooter className="border-t pt-4 [.border-t]:pt-4">
        <dl className="grid w-full grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs text-muted-foreground sm:grid-cols-[auto_1fr_auto_1fr]">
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
          <dt>Reference ID</dt>
          <dd className="sm:col-span-3">
            <code data-testid="reply-trace-id" className="text-foreground break-all select-all">
              {meta.trace_id}
            </code>
          </dd>
        </dl>
      </CardFooter>
    </Card>
  );
}

export function AssistantPage() {
  const questionId = useId();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<DisplayedError | null>(null);
  const [nextId, setNextId] = useState(1);

  const trimmedDraft = draft.trim();
  const canSend = !pending && trimmedDraft.length > 0;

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

  return (
    <div className="min-h-svh bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-4 px-4 py-4">
          <div>
            <h1 className="text-lg font-semibold">Halcyon Freight IT Help</h1>
            <p className="text-sm text-muted-foreground">Employee IT support assistant</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="ghost"><a href="/admin">Admin workspace</a></Button>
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

      <main className="mx-auto flex max-w-3xl flex-col gap-4 px-4 py-6">
        <Alert role="note">
          <Info aria-hidden="true" />
          <AlertTitle>Answers are AI-generated and may be inaccurate</AlertTitle>
          <AlertDescription>
            Do not enter passwords, one-time codes or personal information. For urgent issues,
            contact the IT service desk.
          </AlertDescription>
        </Alert>

        <section aria-label="Conversation" aria-live="polite" className="flex flex-col gap-3">
          {turns.length === 0 && !pending ? (
            <p className="text-sm text-muted-foreground">
              Ask a question about passwords, VPN access, software requests or other workplace IT
              topics.
            </p>
          ) : null}
          {turns.map((turn) =>
            turn.role === "user" ? (
              <div
                key={turn.id}
                className="ml-auto max-w-[85%] rounded-lg bg-primary px-4 py-2 text-sm whitespace-pre-wrap text-primary-foreground"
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
              <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
              Generating an answer. This can take up to a minute.
            </p>
          ) : null}
          {error ? (
            <Alert variant="destructive">
              <AlertTitle>The assistant could not answer</AlertTitle>
              <AlertDescription>
                <p>{error.message}</p>
                {error.traceId ? (
                  <p>
                    Reference ID:{" "}
                    <code data-testid="error-trace-id" className="break-all select-all">
                      {error.traceId}
                    </code>
                  </p>
                ) : null}
              </AlertDescription>
            </Alert>
          ) : null}
        </section>

        <form onSubmit={handleSubmit} className="flex flex-col gap-2">
          <Label htmlFor={questionId}>Your question</Label>
          <Textarea
            id={questionId}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
            maxLength={MAX_MESSAGE_CHARS}
            rows={3}
            disabled={pending}
            className="bg-background"
            placeholder="For example: How do I connect to the VPN?"
          />
          <div className="flex items-center justify-between gap-4">
            <span className="text-xs text-muted-foreground">
              {draft.length}/{MAX_MESSAGE_CHARS} characters. Press Ctrl+Enter to send.
            </span>
            <Button type="submit" disabled={!canSend}>
              <Send aria-hidden="true" />
              Send
            </Button>
          </div>
        </form>
      </main>
    </div>
  );
}
