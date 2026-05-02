import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";

import { apiClient } from "@/api/client";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ChatWindow } from "@/components/ChatWindow";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { APP_NAME, APP_TAGLINE } from "@/lib/constants";
import { cn } from "@/lib/utils";

type HealthState = {
  status: string;
  service: string;
  version: string;
  db: "ok" | "down";
  llm: "configured" | "missing";
};

async function fetchHealth(): Promise<HealthState> {
  const { data } = await apiClient.get<HealthState>("/health");
  return data;
}

export default function App() {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const clearRef = useRef<(() => void) | null>(null);

  const health = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    refetchInterval: 30_000,
    refetchOnWindowFocus: true,
    retry: 0,
  });

  let pillClass = "bg-muted text-muted-foreground";
  let pillLabel = "checking...";
  if (health.isError) {
    pillClass = "bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-200";
    pillLabel = "offline";
  } else if (health.data) {
    if (health.data.db === "ok") {
      pillClass =
        "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200";
      pillLabel = "ready";
    } else {
      pillClass =
        "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200";
      pillLabel = "db down";
    }
  }

  return (
    <div className="container py-6">
      <header className="mb-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight">{APP_NAME}</h1>
          <span className="text-sm text-muted-foreground">{APP_TAGLINE}</span>
          <span
            className={cn(
              "rounded-full px-2 py-0.5 text-xs font-medium",
              pillClass,
            )}
            title={
              health.data
                ? `db=${health.data.db} llm=${health.data.llm}`
                : "service unreachable"
            }
          >
            {pillLabel}
          </span>
        </div>

        <Button
          variant="ghost"
          size="icon"
          aria-label="Clear DrishtiCore chat"
          onClick={() => setConfirmOpen(true)}
        >
          <RefreshCw className="h-4 w-4" />
        </Button>
      </header>

      <ErrorBoundary>
        <ChatWindow
          registerClear={(fn) => {
            clearRef.current = fn;
          }}
        />
      </ErrorBoundary>

      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Clear DrishtiCore chat history?</DialogTitle>
            <DialogDescription>
              This wipes the conversation in this browser. Server data is not
              affected.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={() => {
                clearRef.current?.();
                setConfirmOpen(false);
              }}
            >
              Clear
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
