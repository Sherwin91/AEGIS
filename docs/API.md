# SNOOP DOGS API: local investigation workflow

The API remains under `/api` for compatibility with AEGIS clients. Requests require the signed same-site browser identity set by the local API boundary. Request bodies are bounded by that boundary; investigation content is further limited by `UnifiedRequest`.

## Create an investigation

`POST /api/investigations` returns `202` with a unique investigation ID. The request wraps the existing analysis adapter and an explicit retention choice:

```json
{
  "request": { "kind": "conversation", "text": "A fictional message to inspect" },
  "retain": false
}
```

The local pipeline runs deterministic language detection, a category-only sensitive-value scan, evidence deduplication, and the existing deterministic analysis. Raw content is not placed in events or results. `retain` defaults to `false`; when `true`, only the redacted metadata result and event summaries are stored in SQLite under the requesting browser principal.

## Progress and results

- `GET /api/investigations/{id}` returns status and the metadata result.
- `GET /api/investigations/{id}/events` returns bounded redacted stage events.
- `WS /api/investigations/ws/{id}` streams ordered events. The WebSocket requires an owner cookie and allowed local Origin.
- `POST /api/investigations/{id}/cancel` cancels an active owner-scoped investigation.
- `GET /api/cases` lists retained metadata cases for the requesting browser.
- `DELETE /api/cases/{id}` deletes a retained case owned by that browser.

Event objects carry a monotonic per-investigation event ID, UTC timestamp, investigation ID, agent name, event type, concise summary, status, and redacted category data. Event types include `investigation.started`, `plan.created`, `agent.started`, `agent.completed`, `risk.updated`, `investigation.completed`, `investigation.failed`, and `investigation.cancelled`.

The current investigation pipeline does not call Olostep. It returns `externalVerification: not_requested`, no web sources, and no extracted factual claims. The existing Olostep service remains an owner-controlled advisory refresh; it is not a general claim verification service. The score is heuristic, not calibrated.
