# Proof of concept: core agents first

One fictional Toronto industrial distributor runs its day through the core agents, all inside the real app: light ERP and CRM, chat, voice, procurement, collections and fraud review. Every action goes through the governed gateway, so it is approved, audited and metered. Category intelligence and enrichment move to [phase 2](poc-category.md), which builds on this once the agents run end to end.

## What the POC must prove

| # | Hypothesis | Evidence |
| --- | --- | --- |
| H1 | **The agents do real work.** Chat, voice, procurement, collections and fraud review each finish a business task, not just a demo reply. | Tasks completed per agent, handoffs to staff, and approvals accepted versus edited. |
| H2 | **Every AI action stays under control.** | Each external effect needs an approval, every action is in the audit chain, a paused bot stops, and cross-workspace requests fail. |
| H3 | **Light ERP and CRM are enough to run on.** Staff can find and act on orders, customers, invoices, requests and purchase orders in the console without another system. | The walkthrough finishes without leaving the console. |
| H4 | **The unit economics hold.** | Model calls and cost per agent and workspace, next to the module price. |

## Where each agent stands today

I checked this on 2026-12-08 against the running dev stack (`pnpm dev`, fixture logins), by calling the API directly and taking screenshots of the console. "Governed" means the call goes through the gateway in `apps/api/src/app.ts`, with permissions, entitlement, metering and audit.

| Agent | Works in the real app (governed) | Missing or broken |
| --- | --- | --- |
| **Light ERP** | `order.read`, `purchase.request.read`. The order detail screen loads. | Every list tool the console calls returns 404: `order.list`, `purchase.request.list`, `purchase.order.list`, `purchase.order.drafts.list`, `inventory.list` and `vendor.list`. The ERP tabs show "Could not load". They only work against the console's mock client. There are no write tools apart from purchase orders. |
| **Light CRM** | `customer.read`, `invoice.read`. The customer header loads. | `customer.list`, `contact.list`, `deal.list`, `invoice.list` and `customer.consent.read` return 404. The customer list, contacts, pipeline and consent panels fail. Contacts, deals and activities cannot be written. |
| **Chat** | Order status. "Draft a PO for pr-001" creates a pending approval, and approving it resumes the run. | Anything else gets a generic "Ask for an order number…" reply with `handoff: true`, and the handoff goes nowhere. No case is opened, and nothing reaches the customer-service, order-entry or quote bots. |
| **Voice** | Browser voice replays a transcript through the same path as chat. | There is only one audio fixture (`audio-order-001`, order status). Outbound voice exists only as a simulated collections channel. |
| **Procurement** | Purchase request, then draft (vendor ranked), then approval by a second person, then purchase order. The reader role is refused. | Receipts, three-way match and exceptions exist only in the bots plugin, which is not mounted (see below). |
| **Collections** | Preview, then request, then approval, then a simulated SMS, email or voice send. A disputed invoice is suppressed. | Dunning cadence, reply handling, promise-to-pay and payment plans exist only in the unmounted bots plugin. |
| **Fraud review** | `fraud.score` returns rule and model scores with reasons. ord-003 and ord-004 come back with disposition `review`, and the score screen renders. | The review queue (`fraud.queue`) and the clear or escalate decision (`fraud.review`) return 404, so the queue screen fails. Clearing a held order does not release it. |
| **Bots surface** | `/automation/bots` lists one bot, `fixture-chat`. | `botsPlugin` (`apps/api/src/bots/index.ts`) contains order entry, quote, AP invoice, customer service, procurement and collections. It is fully tested but **not registered in `app.ts`**, so `/v1/bots/*` returns 404. Its backend also calls its own fake tools rather than the governed gateway. Once mounted, its actions would still skip audit, entitlement and metering until that is fixed. |

In short, the governed core works (approvals, audit, isolation and metering), and so do the PO and collections happy paths. What's missing is breadth: the console's ERP and CRM lists, fraud review decisions, and the six bots, which are built but not wired into the app.

## The walkthrough

Each act runs in the console and the customer portal. Times are targets.

| Act | Minutes | What happens | Agents |
| --- | --- | --- | --- |
| 1. Morning | 3 | Overview, then the ERP orders list and the CRM customers, contacts and pipeline. Open an overdue customer and see their invoices and consent. | Light ERP, light CRM |
| 2. Customer contact | 6 | In the portal, chat asks for order status (answered). A customer asks to return two items: the customer-service bot opens a return case that waits for approval. Voice asks the same by audio. An emailed order becomes a draft order through order entry. | Chat, voice, customer service, order entry |
| 3. Buying | 6 | A purchase request becomes a draft PO with a ranked vendor, then is approved by the approver and received in two parts. The three-way match flags a quantity variance into exceptions. | Procurement |
| 4. Cash | 5 | The dunning run drafts reminders by aging bucket. One approval sends a batch (simulated). A customer reply promising payment is recorded. A dispute holds the account, and STOP suppresses every channel. | Collections, CRM consent |
| 5. Risk | 4 | The fraud queue shows ord-003 and ord-004 with their reasons. The approver clears one, which releases the held order, and escalates the other. | Fraud review, light ERP |
| 6. Control and cost | 4 | Approval inbox and audit export, a cross-workspace attempt rejected, a bot paused mid-run, and model use per agent. | Governance, billing |

The same script runs as an automated end-to-end test from a clean reset.

## What has to be built

In priority order. Each gap closes a broken console screen or a dead end in the walkthrough.

| # | Gap | Notes |
| --- | --- | --- |
| 1 | **Light ERP and CRM read tools** | Add these as governed `records` and `procurement` read tools: `order.list`, `customer.list`, `contact.list`, `deal.list`, `invoice.list`, `customer.consent.read`, `purchase.request.list`, `purchase.order.list`, `purchase.order.drafts.list`, `inventory.list` and `vendor.list`. Add contacts and deals to the fixtures. This fixes the ERP and CRM tabs in the real app. |
| 2 | **Fraud review queue and decision** | `fraud.queue` (read) and `fraud.review` (clear or escalate). Only an approver may decide. Each decision is audited and idempotent. Clear releases the order hold and escalate keeps it. |
| 3 | **Mount the bots behind the governed gateway** | Register `botsPlugin` in `app.ts`, and send its tool calls through the governed gateway as the verified tenant and actor instead of its fake tools. List the six bots in `/automation/bots` and on the console Bots screen. |
| 4 | **Durable intake-bot actions** | Add `sales.order.confirm`, `sales.quote.approve`, `ap.invoice.approve` and `service.return.approve` to the governed catalog, so the records and approvals for order entry, quote, AP and returns survive a restart. |
| 5 | **Chat and voice routing** | Route chat intents (return, order, quote) to the matching bot, and turn a handoff into a customer-service case. Add audio fixtures for a return and an order. |
| 6 | **Light CRM writes** | Log an activity on a customer, add a contact, move a deal stage. These are governed, audited and need no approval. |
| 7 | **Walkthrough automation** | Playwright run of the six acts from a clean reset, and a per-agent model-use report. |

## Plan

About 4–5 weeks at 15–25 owner hours per week, with lanes in parallel.

| Week | Lane A | Lane B | Owner |
| --- | --- | --- | --- |
| 1 | Gap 1: ERP and CRM read tools | Gap 2: fraud review | Contacts and deals in the fixtures, fraud thresholds |
| 2 | Gap 3: mount the bots, governed | Gap 4: durable intake actions | Approval rules per bot |
| 3 | Gap 5: chat and voice routing | Gap 6: CRM writes | Chat intents and handoff wording |
| 4–5 | Gap 7: walkthrough automation | Fixes from rehearsal | Rehearse, measure, cut what drags |

Cut scope before slipping: CRM writes and the extra audio fixtures are the first to drop.

## Real versus simulated

| Real | Simulated or fixture |
| --- | --- |
| Governed gateway, approvals, audit chain, isolation, entitlements and metering | Customers, vendors, orders and balances (synthetic) |
| Records in PostgreSQL, bot runs and approvals | Voice calls and SMS delivery; email goes to Mailpit |
| Native LLM API calls through the gateway (local model or a BYO test route) | Browser voice audio (recorded fixtures) |
| Fraud rules and the synthetic model | Payment settlement (none) |

## Decisions for the owner

1. **Fraud decision rights.** Approver only (recommended), or operators too, below a score threshold.
2. **Chat handoff.** Should a handoff open a customer-service case automatically (recommended), or only notify staff?
3. **CRM writes in scope.** Keep gap 6, or drop it so the POC stays read-and-approve only.
4. **Audience.** Self-validation, design partners or investors. This decides how much polish the portal and console need.

See the [overview](README.md), [roadmap](roadmap.md), [module scopes](modules.md), [bot API](bots/api.md) and the deferred [category phase](poc-category.md).
