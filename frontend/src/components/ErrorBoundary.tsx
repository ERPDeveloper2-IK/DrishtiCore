import * as React from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { AlertTriangle } from "lucide-react";

type Props = { children: React.ReactNode; fallbackData?: unknown };
type State = { error: Error | null };

export class ErrorBoundary extends React.Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    // eslint-disable-next-line no-console
    console.error("[DrishtiCore] render error:", error, info.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <Alert variant="destructive" className="my-2">
        <AlertTriangle className="h-4 w-4" />
        <AlertDescription>
          DrishtiCore could not render this chart. Here is the data instead:
          <pre className="mt-2 max-h-40 overflow-auto rounded bg-muted/40 p-2 text-xs">
            {JSON.stringify(this.props.fallbackData ?? {}, null, 2)}
          </pre>
        </AlertDescription>
      </Alert>
    );
  }
}
