import { AlertCircle } from "lucide-react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { ChartRenderer } from "@/components/ChartRenderer";
import { cn } from "@/lib/utils";
import type { BotResponse } from "@/api/types";

type Props = {
  role: "user" | "assistant";
  response?: BotResponse;
  text?: string;
  isHistoryReplay?: boolean;
};

export function Message({ role, response, text, isHistoryReplay }: Props) {
  if (role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[75%] rounded-lg bg-primary px-3 py-2 text-sm text-primary-foreground">
          {text}
        </div>
      </div>
    );
  }

  // Assistant
  const message =
    response?.kind === "text"
      ? response.message
      : response?.kind === "chart"
        ? response.message
        : (text ?? "");

  const isError =
    response?.kind === "text" && response.message.startsWith("Sorry");

  if (isError) {
    return (
      <div className="flex justify-start">
        <Alert variant="destructive" className="max-w-[85%]">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>{message}</AlertDescription>
        </Alert>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <Card className={cn("max-w-[85%]")}>
        <CardContent className="space-y-3">
          <div className="text-sm leading-relaxed">{message}</div>
          {response?.kind === "chart" && !isHistoryReplay && (
            <ChartRenderer response={response} />
          )}
          {response?.kind === "chart" && isHistoryReplay && (
            <div className="rounded-md border bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
              Chart history not stored in DrishtiCore — re-run the question to
              see it.
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
