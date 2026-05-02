import { useMutation } from "@tanstack/react-query";
import axios from "axios";

import { apiClient } from "@/api/client";
import type { AskRequest, BotResponse } from "@/api/types";

async function askBot(request: AskRequest): Promise<BotResponse> {
  try {
    const { data } = await apiClient.post<BotResponse>("/ask", request);
    return data;
  } catch (err) {
    if (axios.isAxiosError(err) && err.response?.data) {
      return err.response.data as BotResponse;
    }
    return {
      kind: "text",
      message:
        "Sorry — DrishtiCore cannot reach the server. Check your connection.",
    };
  }
}

export function useAskBot() {
  return useMutation<BotResponse, Error, AskRequest>({
    mutationFn: askBot,
  });
}
