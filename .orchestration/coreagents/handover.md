# HANDOVER: cloud session (Claude Code on the web) -> first local orchestrator (written 2026-12-09)

Project `coreagents`. Repo `business-solution` on branch `claude/ontology-integration-approach-jx2pmd`. State folder `.orchestration/coreagents/`. This is a pre-kickoff handover: **no `config.json` yet**. Kickoff's `init` creates it, and this folder already holds the roadmap.

## 0. Owner rules (standing; carry forward verbatim, add new ones with a date)

- 2026-12-09: **Use Codex heavily, with multiple lanes.** The owner's ChatGPT subscription ends this week, so give Codex every lane that passes the Sonnet test, run them in parallel, and keep Claude for the hot-file and design lanes.
- 2026-12-09: Category intelligence and enrichment are deferred. Build the core agents first: light ERP and CRM, chat, voice, procurement, collections and fraud review.
- Synthetic fixture data only. No live, production or paid provider calls.
- Commit and push only on the owner's yes in the session that does it.

## 1. Where things stand

- HEAD `42f5ab4` "Refocus the POC on the core agents and defer category work", pushed. This handover commit follows it. The tree is otherwise clean.
- Main checkout. No worktree yet.
- Last full suite (cloud session, at `3191fba`/`d851994`): 132 Node, 36 UI and 36 Python tests green, plus format, lint, typecheck and schema-check. Docs-only commits since then. Not re-run after `42f5ab4` (believed green).
- Nothing deployed.
- Master docs: `docs/personal-plan/poc.md` (core-agent POC, with an evidence table of each agent's state as of 2026-12-08), `docs/personal-plan/poc-category.md` (deferred phase 2) and `docs/personal-plan/README.md`. No `Current to commit` stamps yet. The owner picks the master docs at kickoff.
- **The paused Auto Ontology spike** was a git stash in the cloud container. It is saved here as `archive/auto-ontology-spike.patch` (24 files: the `analytics.answer.read` contract, analytics adapters, migration `006_analytics_views.sql`, evals). To restore it: `git apply .orchestration/coreagents/archive/auto-ontology-spike.patch` on a separate branch. Not part of this roadmap.

## 2. Check first (before assigning anything)

- `pnpm install && uv sync` (if needed), then `pnpm test`. Expect it all green.
- `pnpm dev`, then confirm the gaps are still there:
  - `curl -s -X POST localhost:3000/v1/tools/order.list -H 'authorization: Bearer fixture-operator' -H 'content-type: application/json' -d '{}'` returns **404** (gap A1);
  - `curl -s localhost:3000/v1/bots/definitions -H 'authorization: Bearer fixture-operator'` returns **404** (gap A3).
- Envelope for `/v1/tools/<tool>`: `{"envelope":{"version":"v1","tenantId":"tenant-rivetquay","actor":{"id":"actor-operator","kind":"person"},"source":"portal","traceId":"t1","correlationId":"c1","idempotencyKey":"k1"},"tool":"<tool>","input":{...}}`. The actor kind is `person`, not `human`.
- Codex availability: `node "<companion>" setup --json` reports `ready: true` (caleb-workflow `references/external-agents.md`).

## 3. Sessions today

| Session | Lane | Final status | Handover |
| --- | --- | --- | --- |
| cloud session (no caleb name) | exploration and POC re-scope | done | this file |

## 4. What landed today

| Item | Session | Files | Tests | Verified by me |
| --- | --- | --- | --- | --- |
| Intake bots fixed and reviewed | cloud | `workers/bs_worker/bots/{payables,intake,metrics}.py`, `workers/tests/bots/test_intake_bots.py` (`d851994`) | 4 fail before → 12 pass after | yes |
| Demo AI allowance 12 → 200 per month | cloud | `packages/contracts/fixtures/demo.json`, `seed.sql` (`3191fba`) | schema-check green | yes |
| POC re-scoped to the core agents | cloud | `docs/personal-plan/poc.md`, `poc-category.md`, `README.md` (`42f5ab4`) | docs only | yes |

## 5. Open queue (in order, with lane hints and hot files)

Everything is in `roadmap.md` (items A0–A7, waves, suggested runners, hot files). In short:

1. **A0, contracts and seams (Claude, alone, first).** New tool contracts, fixtures for contacts, deals and consents, an explicit access class per tool replacing the `.endsWith('.read')` reader rule, and gateway handlers and FakeGateway cases split one file per area so Codex lanes don't collide.
2. **Wave 1, in parallel:**
   - A1 ERP and CRM read tools (Codex);
   - A2 fraud and profile review (Codex);
   - A3 mount the bots behind the governed gateway (Claude, `app.ts` hot);
   - A4 durable intake actions (Codex);
   - A6 CRM writes (Codex, if the owner keeps it).
3. **Wave 2:** A5 chat and voice routing (Claude or Codex), then A7 Playwright walkthrough (Codex).

## 6. Owner decisions on record

- 2026-12-08: AI allowance raised to 200 per month for both demo tenants.
- 2026-12-08: Don't build Auto Ontology now. It is paused.
- 2026-12-08: Defer the category part. Explore and build the core agents first.
- 2026-12-09: Go heavy on Codex (GPT) with multiple lanes this week.

## 7. Waiting on the owner

- Fraud decision rights: approver only (recommended). A2 needs this.
- Chat handoff: auto-open a customer-service case (recommended). A5 needs this.
- Keep or drop CRM writes (A6).
- POC audience: self, design partners or investors.
- Whether `.orchestration/` stays tracked in git. It is committed now so this handover reaches the local session.
- Which docs are master docs, for the doc pass (suggested: `docs/personal-plan/poc.md` and `docs/personal-plan/roadmap.md`).

## 8. Shared docs I edited

- `docs/personal-plan/poc.md` rewritten (core agents). The old content moved to `poc-category.md`, and the README link was updated.

## 9. Lessons / gotchas from today

- **The console's real client calls tools the API never had.** `packages/ui/src/clients/records.ts` calls about 13 tools that exist only in `mock-records.ts`, so UI tests pass while the real app shows "Could not load". A1 and A2 should verify against `pnpm dev`, not only against UI specs.
- **`botsPlugin` is tested in isolation** (`apps/api/test/bots/routes.test.ts`) but never registered in `app.ts`, and its backend (`createFixtureBotsBackend`) calls `fixtureTools()`, its own fake world. Mounting it without rerouting would skip audit, entitlement and metering.
- **Reader rule:** `allows()` is `tool.endsWith('.read') || role === 'operator'`, with `purchase.order.approve` approver-only. New names like `order.list`, `fraud.queue` and `fraud.review` will not behave as intended without A0's change.
- Each bot run makes one `llm.complete` call against the `ai` allowance. The old allowance of 12 caused `quota_exceeded` mid-demo; it is now 200.
- The console uses hash routing (`#/erp`), so Playwright should navigate with `location.hash`.
- `pnpm` warns about the Node engine on Node 22 (it wants 24). The warning is harmless.

## 10. Start tomorrow

In a local Claude Code session in `business-solution` (where the Codex plugin is installed), check out `claude/ontology-integration-approach-jx2pmd` and say **"start caleb-workflow for project coreagents; the state folder and roadmap are in .orchestration/coreagents"**.

- Kickoff finds no `config.json`, so it runs the setup questions (session mode, peers, worktree), `init -StateDir <repo>/.orchestration/coreagents --roadmap .orchestration/coreagents/roadmap.md`, and starts the orchestrator.
- The orchestrator reads this handover and the roadmap, runs §2, asks the owner the §7 decisions with AskUserQuestion, and asks which lanes go to Codex, suggesting LA, LB, LD, LE and LG. It then starts L0 (A0) first and fans out wave 1 once A0 lands.
