# Capability Map: Control Plane Hardening (Incremental)

Status: implemented

| Module id | Responsibility | Depends on |
|---|---|---|
| `control-ws-transport` | Replace File Manager & Terminal PTY HTTP long-polling between Go Agent (`agent-go`) and FastAPI (`server`) with a persistent multiplexed WebSocket control tunnel (`/api/agent/control/ws`), with heartbeat, exponential-backoff reconnect, clean session/request cancellation, and temporary HTTP fallback for legacy agents. | — |
| `frontend-strict-ts-control` | Migrate `useWorkspaceTerminal`, `useFileManagerOps`, and `useWorkspaceActions` to strict TypeScript (`.ts` under `strict: true` in `frontend/tsconfig.json`) with typed WebSocket/API contracts and explicit error/state handling. | `control-ws-transport` |
| `control-integration-tests` | Add automated integration tests covering Terminal PTY lifecycle, File Manager RPC/path-guardrails, and strict TS control composables, wired into `tools/run_ci.py`. | `control-ws-transport`, `frontend-strict-ts-control` |

Build order: `control-ws-transport` → `frontend-strict-ts-control` → `control-integration-tests`
