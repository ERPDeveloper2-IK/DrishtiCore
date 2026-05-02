export type ChatTurn = { role: "user" | "assistant"; content: string };

export type ChartType = "bar" | "line" | "pie" | "kpi";

export type ChartRow = Record<string, string | number | null>;

export type TextResponse = { kind: "text"; message: string };

export type ChartResponse = {
  kind: "chart";
  message: string;
  chartType: ChartType;
  data: ChartRow[];
  xKey: string;
  yKey: string;
  sql?: string;
};

export type BotResponse = TextResponse | ChartResponse;

export type AskRequest = { question: string; history: ChatTurn[] };
