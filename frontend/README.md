# DrishtiCore — Frontend

Vite + React + TypeScript chat UI for the DrishtiCore insight chatbot. Talks to the FastAPI backend via `POST /ask` and renders text replies, KPI tiles, bar/line/pie charts, and the underlying T-SQL.

## Setup

```bash
cd frontend
npm install
cp .env.example .env     # set VITE_API_BASE_URL if backend is not on :8000
```

## Run

```bash
npm run dev
# → http://localhost:5173
```

The header shows a status pill driven by `GET /health`:

| pill | meaning |
|---|---|
| green / `ready` | backend reachable, DB up, LLM key set |
| amber / `db down` | backend reachable but SQL Server is down |
| red / `offline` | backend unreachable |

## Build

```bash
npm run build
npm run preview
```

## Tests

```bash
npm test
```

`vitest` + `@testing-library/react`. The Recharts test mocks `ResizeObserver` (jsdom does not ship one).

## Structure

```
src/
  api/           axios client + BotResponse types (mirrors backend)
  components/
    ui/          local shadcn-style primitives (Button, Card, ...)
    ChatWindow.tsx   conversation surface
    ChartRenderer.tsx  bar/line/pie/kpi switch
    Message.tsx       user / assistant bubble
    ErrorBoundary.tsx
  hooks/
    useAskBot.ts      TanStack Query mutation
    useChatStorage.ts localStorage persistence (text + chart metadata only)
  lib/
    constants.ts      APP_NAME, STORAGE_KEY, CHART_COLORS, EXAMPLE_QUESTIONS
    utils.ts          cn() helper
  App.tsx        header + status pill + clear-history dialog + ChatWindow
  main.tsx       QueryClientProvider wrapper
```

## Persistence behaviour

- Last 50 messages are stored in `localStorage` under `drishticore.history.v1`.
- **Chart `data` is NOT persisted** — too large, and it goes stale. Restored chart messages render as a tombstone with text "Chart history not stored — re-run the question".
- "Clear chat" wipes both the in-memory state and the localStorage key.

## Accessibility

- Conversation list is `role="log"` with `aria-live="polite"`.
- All buttons have `aria-label`s.
- Focus returns to the input after each send.
- Empty submit shakes the input rather than silently no-op'ing.

## Configuration

Set `VITE_API_BASE_URL` in `.env` to point at your backend. The API key for Gemini lives **only in the backend** — the browser never sees it.
