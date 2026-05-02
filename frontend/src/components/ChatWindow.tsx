import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { v4 as uuid } from "uuid";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { Message } from "@/components/Message";
import { useAskBot } from "@/hooks/useAskBot";
import { useChatStorage } from "@/hooks/useChatStorage";
import {
  EXAMPLE_QUESTIONS,
  MAX_HISTORY_TURNS_SENT,
} from "@/lib/constants";
import type {
  BotResponse,
  ChartResponse,
  ChatTurn,
  TextResponse,
} from "@/api/types";

export type ChatMessage =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; response: BotResponse; isReplay?: boolean };

export function ChatWindow({
  onClearRequest,
  registerClear,
}: {
  onClearRequest?: () => void;
  registerClear?: (clear: () => void) => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [shake, setShake] = useState(false);

  const inputRef = useRef<HTMLInputElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const isHydrated = useRef(false);

  const { load, save, clear } = useChatStorage();
  const { mutateAsync, isPending } = useAskBot();

  // Hydrate from localStorage once.
  useEffect(() => {
    if (isHydrated.current) return;
    isHydrated.current = true;
    const restored = load();
    if (restored.length > 0) {
      setMessages(
        restored.map((m) =>
          m.role === "assistant"
            ? { ...m, isReplay: m.response.kind === "chart" }
            : m,
        ),
      );
    }
  }, [load]);

  // Persist on every message change.
  useEffect(() => {
    if (!isHydrated.current) return;
    save(messages);
  }, [messages, save]);

  // Auto-scroll on new message / pending state.
  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [messages, isPending]);

  // Expose clear() to parent via ref-callback.
  useEffect(() => {
    if (!registerClear) return;
    registerClear(() => {
      setMessages([]);
      clear();
      inputRef.current?.focus();
    });
  }, [registerClear, clear]);

  // Imperative external trigger
  useEffect(() => {
    if (onClearRequest === undefined) return;
  }, [onClearRequest]);

  const lastTurns = useMemo<ChatTurn[]>(() => {
    const turns: ChatTurn[] = [];
    for (const m of messages) {
      if (m.role === "user") {
        turns.push({ role: "user", content: m.text });
      } else {
        const content =
          m.response.kind === "text" ? m.response.message : m.response.message;
        turns.push({ role: "assistant", content });
      }
    }
    return turns.slice(-MAX_HISTORY_TURNS_SENT);
  }, [messages]);

  const handleSubmit = useCallback(
    async (raw: string) => {
      const question = raw.trim();
      if (!question) {
        setShake(true);
        window.setTimeout(() => setShake(false), 350);
        return;
      }
      if (isPending) return;

      const userMsg: ChatMessage = {
        id: uuid(),
        role: "user",
        text: question,
      };
      setMessages((m) => [...m, userMsg]);
      setDraft("");

      try {
        const response = await mutateAsync({
          question,
          history: lastTurns,
        });
        const assistantMsg: ChatMessage = {
          id: uuid(),
          role: "assistant",
          response,
        };
        setMessages((m) => [...m, assistantMsg]);
      } catch (err) {
        const fallback: TextResponse = {
          kind: "text",
          message:
            "Sorry — DrishtiCore could not reach the server. Try again in a moment.",
        };
        setMessages((m) => [
          ...m,
          { id: uuid(), role: "assistant", response: fallback },
        ]);
      } finally {
        inputRef.current?.focus();
      }
    },
    [isPending, lastTurns, mutateAsync],
  );

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSubmit(draft);
    }
  };

  return (
    <div className="flex h-[calc(100vh-7rem)] flex-col gap-3">
      <ScrollArea className="flex-1 rounded-lg border bg-background">
        <div
          ref={scrollRef}
          role="log"
          aria-live="polite"
          aria-label="DrishtiCore conversation"
          className="flex h-full flex-col gap-3 overflow-auto p-4"
        >
          {messages.length === 0 && !isPending && <EmptyState onPick={setDraft} />}
          {messages.map((m) =>
            m.role === "user" ? (
              <Message key={m.id} role="user" text={m.text} />
            ) : (
              <Message
                key={m.id}
                role="assistant"
                response={m.response}
                isHistoryReplay={m.isReplay}
              />
            ),
          )}
          {isPending && <ThinkingDots />}
          {messages.length === 0 && isPending && <SkeletonRows />}
        </div>
      </ScrollArea>

      <form
        className={shake ? "animate-shake" : ""}
        onSubmit={(e) => {
          e.preventDefault();
          void handleSubmit(draft);
        }}
      >
        <div className="flex items-center gap-2">
          <Input
            ref={inputRef}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Ask DrishtiCore about dispatches, branches, totals..."
            aria-label="Type your question for DrishtiCore"
            disabled={isPending}
          />
          <Button
            type="submit"
            disabled={isPending}
            aria-label="Send question to DrishtiCore"
          >
            {isPending ? "Thinking..." : "Send"}
          </Button>
        </div>
      </form>
    </div>
  );
}

function EmptyState({ onPick }: { onPick: (q: string) => void }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3 text-center">
      <p className="text-sm text-muted-foreground">
        Welcome to DrishtiCore. Ask me about dispatches, branches, trends, or totals.
      </p>
      <div className="flex flex-wrap justify-center gap-2">
        {EXAMPLE_QUESTIONS.map((q) => (
          <Button
            key={q}
            variant="outline"
            size="sm"
            onClick={() => onPick(q)}
            aria-label={`Use example question: ${q}`}
          >
            {q}
          </Button>
        ))}
      </div>
    </div>
  );
}

function ThinkingDots() {
  return (
    <div
      className="flex justify-start"
      aria-live="polite"
      aria-label="DrishtiCore is thinking"
    >
      <div className="rounded-lg border bg-card px-3 py-2 text-sm">
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-1.5 w-1.5 animate-pulseDot rounded-full bg-muted-foreground" />
          <span
            className="inline-block h-1.5 w-1.5 animate-pulseDot rounded-full bg-muted-foreground"
            style={{ animationDelay: "0.2s" }}
          />
          <span
            className="inline-block h-1.5 w-1.5 animate-pulseDot rounded-full bg-muted-foreground"
            style={{ animationDelay: "0.4s" }}
          />
        </span>
      </div>
    </div>
  );
}

function SkeletonRows() {
  return (
    <div className="space-y-3">
      <Skeleton className="h-12 w-3/4" />
      <Skeleton className="h-12 w-1/2" />
    </div>
  );
}

// Type guards (kept for future use)
export function isChartResponse(r: BotResponse): r is ChartResponse {
  return r.kind === "chart";
}
