# Core agents roadmap (2026-12-09)

Master roadmap: `docs/personal-plan/poc.md` (this file is its slice: gaps 1–7). Status lives in poc.md. This file holds the order, the lanes and the acceptance checks.

## Goal

Make the six core agents work in the **real app**, not just the console's mock client and standalone tests: light ERP, light CRM, chat, voice, procurement, collections and fraud review. Every action goes through the governed gateway (`packages/core/src/governance/index.ts`), with permissions, entitlement, metering, audit and approvals.

Done means:

- With `pnpm dev` and fixture login, every ERP, CRM and Insights tab in the console loads without "Could not load".
- An approver can clear or escalate ord-003 and ord-004 from the fraud queue.
- `/v1/bots/*` answers through the governed gateway, and the console Bots screen lists the six bots.
- The six-act walkthrough in poc.md runs as a Playwright test from a clean reset.

## Non-goals

- Category intelligence and enrichment (deferred: `docs/personal-plan/poc-category.md`).
- The Auto Ontology analytics spike (paused, saved as `archive/auto-ontology-spike.patch`).
- Real providers, live sends, paid model calls. Fixtures and fakes only.

## Constraints and owner rules

- Synthetic fixture data only. No live, production or paid calls.
- Contracts are the source of truth. Edit `packages/contracts/v1/tools.json` and `shared.json`, then run `pnpm codegen`. Never hand-edit generated files (TS types, JSON Schema, OpenAPI, `workers/bs_worker/contracts_v1.py`, `packages/contracts/fixtures/seed.sql`).
- Every new tool needs a module in `toolModules`, a gateway handler, a FakeGateway case and tests. It is audited and metered like the existing ones.
- Readers may call only read tools. Today the rule is `tool.endsWith('.read')` in `allows()` (governance/index.ts:47), so `*.list` and `fraud.queue` would be **refused for readers**, and approvers cannot call any write except `purchase.order.approve`. Lane 0 fixes this (see A0).
- Do not change the meaning of an existing tool, fixture ID or route that tests depend on.

## Work items (in order)

| ID | Item | Acceptance | Likely files | Depends on | Size |
| --- | --- | --- | --- | --- | --- |
| A0 | **Contracts and seams (one lane, before everything else).** Add the tool contracts for A1, A2, A4 and A6, plus shared defs `Contact`, `Deal`, `Consent`, `FraudReview` and `ProfileReview`. Match the shapes the console already expects in `packages/ui/src/clients/records.ts` (lines 18–73). Add contacts, deals and consents to `fixtures/demo.json` (mirror `packages/ui/src/clients/mock-records.ts`), then run `pnpm codegen`. Replace the `.endsWith('.read')` reader rule with an explicit per-tool access class (`read`, `write` or `approve`) declared in the contract. Split gateway handlers into **one file per area** (e.g. `governance/handlers/{records,fraud,intake,crm}.ts`), dispatched from `tools.ts`, so later lanes own disjoint files. | `pnpm run schema-check`, `typecheck` and the existing full suite stay green. The new tools are in `/v1/tools` OpenAPI. New stubs return `not_implemented` (or are absent from the dispatch) until their lane lands. | `packages/contracts/v1/*`, `packages/contracts/fixtures/demo.json`, `packages/core/src/governance/{index,tools}.ts`, `packages/core/src/fake-gateway.ts`, `apps/api/src/governance/catalog.ts` | - | M |
| A1 | **Light ERP and CRM read tools.** Implement `order.list` (optional `customerId`), `customer.list`, `contact.list` (optional `customerId`), `deal.list`, `invoice.list` (`customerId`), `customer.consent.read`, `purchase.request.list`, `purchase.order.list`, `purchase.order.drafts.list`, `inventory.list` and `vendor.list`. All are tenant-scoped, metered and audited, with the same behaviour as the mock client. | Unit tests per tool, including tenant isolation (`fixture-isolation` sees only spoolharbour rows) and the reader role allowed. `curl` as fixture-operator returns 200 for each. The console ERP and CRM tabs load against the real API (screenshot). | `governance/handlers/records.ts`, FakeGateway records cases, `packages/core/test/`, `apps/api/test/` | A0 | M |
| A2 | **Fraud review queue and decision**, plus profile review. `fraud.queue` (read: orders with disposition `review` and their decision). `fraud.review` (`clear` or `escalate`; **approver only**; idempotent; audited). Clear releases the order hold and escalate keeps it. Also `profile.review.read` and `profile.review`, which the Insights screen calls. | Tests: an operator's `fraud.review` is forbidden; an approver's clear on ord-003 releases the hold; replaying the same key does not double-apply; isolation holds. The console Insights fraud queue loads and a decision shows "Fraud review recorded." | `governance/handlers/fraud.ts`, FakeGateway, tests | A0 | S–M |
| A3 | **Mount the bots behind the governed gateway.** Register `botsPlugin` (`apps/api/src/bots/index.ts`) in `apps/api/src/app.ts`. Route the Python worker's tool calls (`workers/bs_worker/bots/__main__.py` → `toolCall`) through the governed gateway as the verified tenant and actor, not through `fixtureTools()` in `apps/api/src/bots/fixture.ts`. List the six bots in `/automation/bots` and on the console Bots screen. | `curl /v1/bots/definitions` returns 200 in the running app. A procurement and a collections bot run each appear in the audit log and usage ledger. The reader is refused on run routes. `apps/api/test/bots/routes.test.ts` stays green, and a new test covers governed routing. | `apps/api/src/app.ts` (hot), `apps/api/src/bots/*`, `apps/api/src/automation/runtime-routes.ts`, `packages/ui/src/screens/bots.tsx` | A0 | M–L |
| A4 | **Durable intake-bot actions.** Implement `sales.order.confirm`, `sales.quote.approve`, `ap.invoice.approve` and `service.return.approve` as governed approve-class tools. Switch `workers/bs_worker/bots/{sales,payables,customer_service,intake}.py` from in-memory records and approvals to these tools. | The 12 tests in `workers/tests/bots/test_intake_bots.py` stay green. New tests show the approval goes through the gateway, and the record survives a fresh `FixtureBots` that shares the same gateway. | `governance/handlers/intake.ts`, `workers/bs_worker/bots/*`, `workers/tests/bots/*` | A0 (A3 for the end-to-end check) | M |
| A5 | **Chat and voice routing.** Route chat intents (return, new order, quote) to the matching bot, and turn a handoff into a customer-service case instead of a dead end. Add audio fixtures `audio-return-001` and `audio-order-002`. | "I want to return two widgets from ord-001" opens a return case pending approval. Both new audio fixtures play through `/automation/voice`. Existing chat tests stay green. | `packages/adapters/src/llm/*` (router), `workers/bs_worker/chat/*`, `apps/api/src/automation/index.ts`, `packages/contracts/fixtures/demo.json` (audio only; take a window) | A3, A4 | M |
| A6 | **Light CRM writes.** `crm.activity.log`, `contact.create` and `deal.stage.update`: write class, operator only, audited, no approval. Add the console forms on the CRM screens. | Unit tests for role, isolation and idempotency. The console adds a contact and moves a deal. | `governance/handlers/crm.ts`, `packages/ui/src/screens/crm*.tsx`, `packages/ui/src/clients/records.ts` and `mock-records.ts` | A0 | M |
| A7 | **Walkthrough automation.** A Playwright test of the six acts in poc.md, from a clean reset, plus a per-agent model-use report from the usage ledger. | `tests/e2e` walkthrough passes locally from a clean reset in under 10 minutes. | `tests/e2e/*` | A1–A5 | M |

## Suggested lanes (the orchestrator decides)

Owner rule for this week: **use Codex for every lane that passes the Sonnet test**, because the ChatGPT subscription ends this week.

| Wave | Lane | Items | Suggested runner | Why |
| --- | --- | --- | --- | --- |
| 0 | L0 | A0 | Claude `opus high` | Public contracts, the reader rule and the handler split are design calls in hot files. Nothing else starts until it lands. |
| 1 | LA | A1 | **Codex** `gpt-6.2-sol high` | Fully specified by A0 and the mock client. Owns `handlers/records.ts`. |
| 1 | LB | A2 | **Codex** `gpt-6.2-sol high` | Small and specified. Owns `handlers/fraud.ts`. |
| 1 | LC | A3 | Claude `opus high` | Cross-module governed routing, with `app.ts` as a hot file. |
| 1 | LD | A4 | **Codex** `gpt-6.2-sol high` | Follows the existing bot and test patterns. Owns `handlers/intake.ts` and the intake bot files. |
| 1 | LE | A6 | **Codex** `gpt-6.2-sol high` | Specified. Owns `handlers/crm.ts` and the CRM screens. |
| 2 | LF | A5 | Claude `sonnet high`, or Codex if fully specified after A3 | Touches `automation/index.ts` and fixtures (hot). |
| 2 | LG | A7 | **Codex** `gpt-6.2-sol high` | Pattern exists in `tests/e2e`. |

FakeGateway (`packages/core/src/fake-gateway.ts`) is shared by A1, A2, A4 and A6. A0 should split its cases per area too, or Codex lanes will collide on it.

## Hot / shared files

- `packages/contracts/v1/tools.json`, `shared.json`, `fixtures/demo.json` and every codegen output: L0 only, then by window.
- `packages/core/src/governance/index.ts`, `tools.ts`, `fake-gateway.ts`: L0, then by window.
- `apps/api/src/app.ts`, `apps/api/src/automation/index.ts`: LC, then LF.
- `pnpm-lock.yaml`, `uv.lock`: no lane changes dependencies without a window.

## Test commands

- Full suite: `pnpm test` (Node `node --test`, then `pnpm --filter @bs/ui test`, then `uv run --no-sync python -m unittest discover -s workers/tests`). About 132 Node, 36 UI and 36 Python tests at `42f5ab4`, all green. It takes a few minutes.
- Checks: `pnpm run format:check && pnpm run lint && pnpm run typecheck && pnpm run schema-check`.
- Single Node test: `node --test <file>`. Single Python test: `uv run --no-sync python -m unittest workers.tests.bots.test_intake_bots`.
- Live check: `pnpm dev` (API :3000, web :5173, `VITE_FIXTURE_LOGIN=1`). Tokens: `fixture-operator`, `fixture-approver`, `fixture-reader`, `fixture-admin`, `fixture-isolation`. A curl recipe is in handover.md §2.

## Open decisions (owner)

- Fraud decision rights: approver only (recommended), or operators below a score threshold.
- Chat handoff: auto-open a customer-service case (recommended), or only notify staff.
- CRM writes (A6) in scope, or drop to keep the POC read-and-approve.
- Audience for the POC: self, design partners or investors (sets the polish level).
