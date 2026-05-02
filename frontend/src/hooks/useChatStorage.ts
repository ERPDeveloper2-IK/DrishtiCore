import { useCallback } from "react";

import { MAX_PERSISTED_MESSAGES, STORAGE_KEY } from "@/lib/constants";
import type { BotResponse, ChartType } from "@/api/types";

type StoredUser = { id: string; role: "user"; text: string };
type StoredAssistantText = {
  id: string;
  role: "assistant";
  response: { kind: "text"; message: string };
};
type StoredAssistantChart = {
  id: string;
  role: "assistant";
  response: {
    kind: "chart";
    message: string;
    chartType: ChartType;
    data: [];
    xKey: string;
    yKey: string;
  };
};

export type StoredMessage =
  | StoredUser
  | StoredAssistantText
  | StoredAssistantChart;

type LiveMessage =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; response: BotResponse; isReplay?: boolean };

function serialize(messages: LiveMessage[]): StoredMessage[] {
  return messages.slice(-MAX_PERSISTED_MESSAGES).map((m) => {
    if (m.role === "user") {
      return { id: m.id, role: "user", text: m.text };
    }
    if (m.response.kind === "text") {
      return {
        id: m.id,
        role: "assistant",
        response: { kind: "text", message: m.response.message },
      };
    }
    return {
      id: m.id,
      role: "assistant",
      response: {
        kind: "chart",
        message: m.response.message,
        chartType: m.response.chartType,
        data: [],
        xKey: m.response.xKey,
        yKey: m.response.yKey,
      },
    };
  });
}

export function useChatStorage() {
  const load = useCallback((): LiveMessage[] => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw) as StoredMessage[];
      if (!Array.isArray(parsed)) return [];
      return parsed.map((m) =>
        m.role === "user"
          ? { id: m.id, role: "user", text: m.text }
          : {
              id: m.id,
              role: "assistant",
              response: m.response as BotResponse,
            },
      );
    } catch {
      return [];
    }
  }, []);

  const save = useCallback((messages: LiveMessage[]) => {
    try {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(serialize(messages)),
      );
    } catch {
      // localStorage may be unavailable (private mode, quota) — silently skip.
    }
  }, []);

  const clear = useCallback(() => {
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
  }, []);

  return { load, save, clear };
}
