# Phase 2 (deferred): category intelligence and enrichment

> Deferred. The current POC is [core agents first](poc.md). This phase builds on it once the agents run end to end in the real app.

One fictional Toronto industrial distributor goes from messy imported data to a governed, AI-assisted operation in a single 30–35 minute walkthrough. The POC uses every module in the plan, adds **category intelligence and enrichment**, and runs from a clean reset on the existing stack. It builds on what Milestone 1 and the platform lanes already deliver: governed gateway, REST and MCP, ERP/CRM records, six bots, workflows, fraud, forecast and profile fixtures, the native LLM API, connectors, billing and the console.

## What the POC must prove

The [owner's market report](../../reports/SMB%20ERP%20CRM%20AI%20bot%20bundle.md) says labour, not software, limits the business, and that growth depends on templates replacing bespoke work. The POC is built to test that claim along with value and control.

| # | Hypothesis | Evidence the POC produces |
| --- | --- | --- |
| H1 | **Onboarding is cheap.** Messy accounting exports and supplier price files become a clean, categorised catalog with less than a day of staff review. | Staff minutes per 100 SKUs in the review queue, enrichment accuracy against hidden gold labels, and duplicates found. |
| H2 | **The AI earns its fee.** Bots and category insights produce decisions a distributor would pay for: cash (collections), margin (quotes, category pricing) and working capital (reorder). | Planted problems found, money at stake per insight, and approvals accepted versus edited. |
| H3 | **Every AI action stays under control.** | Each external effect needs an approval, every action is in the audit chain, a paused bot stops, and cross-workspace requests fail. |
| H4 | **The unit economics hold.** | Per-workspace model tokens, compute and provider cost by module, next to the module price. |

## Category intelligence and enrichment

Distributors live and die by their catalog. Supplier files describe the same glove five ways, units and pack sizes disagree, and few small distributors can say what they make per category. This module has two halves. Enrichment cleans the master data. Category intelligence turns the clean data into decisions.

### Enrichment

| Target | What it fills in | How |
| --- | --- | --- |
| Products (SKUs) | Category in the workspace's merchandising tree, attributes (material, size, thread or standard, colour, grade, pack quantity, unit of measure), normalised description, unit and pack conversions | Rules first (regex for sizes, standards such as `M8`, `ANSI Z87.1`, `EN 388`, pack and UoM patterns). Embedding nearest-neighbour to category exemplars next. The native LLM API with structured output only for what is still unresolved. Every model call goes through the gateway and is metered. |
| Supplier items | Match each supplier line to an existing SKU, a new SKU, or a duplicate of another supplier's item | Attribute and description similarity with a blocking key (category plus key attributes), then a confidence score. |
| Customers and vendors | Industry (NAICS sector), size band, and each customer's category mix from order history | Order history is first-party and always available. External firmographics go through an **enrichment provider adapter** (native fixture now, BYO provider later), following the existing native/BYO pattern. |

Every suggestion carries its value, confidence, the source text it came from and the method (rule, match or model). Suggestions land in a **review queue**. Low-risk fields can auto-apply above a per-field threshold the admin sets. Category changes on SKUs that have open quotes or price rules always need review. Accepted values are versioned, so a bad batch can be rolled back.

### Category intelligence

Built on enriched records, refreshed as a batch snapshot, with each insight citing the rows behind it:

- **Margin and price corridors.** Realised price and margin per category, the spread per SKU, quotes and orders below the category floor, and customers priced outside the corridor.
- **Spend cube.** Purchases by category and vendor, supplier concentration, tail spend and consolidation opportunities, with price benchmarks across vendors for equivalent items.
- **Whitespace and lapse.** Customers who buy in one category but not its usual companions (gloves without eye protection), and customers who stopped buying a category they used to buy.
- **Demand and stock risk.** Category-level forecasts that support sparse SKUs (the hierarchy the [data plan](../master-plan/04-data-ml-plan.md) asks for), and categories at risk of stock-out before the vendor lead time.

### How it feeds the rest of the platform

| Module | Today | With categories and enrichment |
| --- | --- | --- |
| Quote bot | Margin floors keyed to two hard-coded categories (`ppe`, `hardware`) in `sales.py` | Floors and price corridors from the category policy and snapshot |
| Order entry, chat and voice | SKU matching on part number, alias or exact description | Attribute-aware matching ("M8 zinc hex bolt"), and substitutes from the same category with compatible attributes |
| PR-to-PO | Vendor ranking per SKU | Consolidation within a category, and price checked against the category benchmark |
| AP invoice | GL suggestion from a hard-coded bill history | GL suggestion by category, with history as evidence |
| Workflow builder | Win-back on overall inactivity | Triggers for "lapsed in category" and "whitespace" cross-sell |
| Forecasting | SKU series only | Category hierarchy for sparse SKUs and category stock risk |
| Profiling | Recency segments | Segments by category mix and industry |
| Fraud | Order value and signals | "Unusual category for this customer" as an explainable signal |
| Ask your data (paused Auto Ontology spike) | — | Category and attribute terms in the semantic layer, if that work resumes |

## The walkthrough

Each act runs in the console, with bots reached through chat, email fixtures and the API. Times are targets.

| Act | Minutes | What happens | Modules |
| --- | --- | --- | --- |
| 0. Onboarding | 6 | Connect the QuickBooks-shaped and HubSpot-shaped fixtures and upload two supplier price files. The enrichment run categorises and attributes the catalog, matches supplier items and flags duplicates. Review the queue, bulk-accept high-confidence rows, fix a few and see the minutes spent. | Connectors, enrichment, records, governance |
| 1. Monday cockpit | 4 | Category dashboard: a margin leak in safety gloves, eye protection at stock-out risk, overdue receivables and whitespace in three accounts. Each card opens its evidence. | Category intelligence, forecasting, reporting |
| 2. Selling | 6 | An emailed RFQ becomes a quote at the category floor with an in-stock substitute. A below-floor target price waits for approval. A customer emails an order: drafted, credit-checked and approved. Chat and browser voice answer an order-status question. | Quote, order entry, chat, voice |
| 3. Buying | 6 | The stock-risk card becomes a requisition. PR-to-PO consolidates two vendors in the category, gets approval and receives in two parts. The vendor's emailed invoice is three-way matched with a category GL suggestion. A wrong HST amount goes to exceptions. | Forecasting, PR-to-PO, AP invoice |
| 4. Cash | 4 | Collections drafts reminders by aging bucket. Email goes to Mailpit, voice and SMS are simulated, a dispute holds the account, and STOP suppresses every channel. | Collections, CRM consent |
| 5. Growth | 4 | Build a cross-sell workflow from the whitespace insight, preview it without side effects, publish and inspect the run. A customer profile cites its category mix. | Workflow builder, profiling |
| 6. Control and cost | 4 | Approval inbox and audit export, a cross-workspace attempt rejected, a bot paused mid-demo, a fraud flag for an unusual category, and usage and cost per module. | Governance, fraud, billing |

The same script runs as an automated end-to-end test from a clean reset, so the demo cannot silently rot.

## Real versus simulated

| Real in the POC | Simulated or fixture |
| --- | --- |
| Governed gateway, approvals, audit chain, isolation, entitlements and metering | Customers, vendors, prices and balances (synthetic) |
| ERP/CRM records in PostgreSQL, enrichment pipeline, category snapshot | Firmographic enrichment provider (fixture adapter) |
| Native LLM API calls with structured output (local model, or a BYO test route) | Voice calls and SMS delivery; email goes to Mailpit |
| Rules, embeddings, forecast baselines, fraud rules and model | Accounting and CRM connectors (fixture HTTP providers) |
| Durable bot records and approvals (see gap 4 below) | Payment settlement (none) |

## What has to be built

| # | Gap | Notes |
| --- | --- | --- |
| 1 | **POC dataset generator** | Seeded and deterministic. Roughly 1,500 SKUs across about 40 leaf categories, 3 messy supplier price files (typos, mixed UoM and pack sizes, cross-supplier duplicates), 250 customers in 8 industries, 24 months of orders with seasonality (winter gloves, spring hi-vis), category-specific margins, and planted problems: one margin leak, three whitespace accounts, one stock-out risk, aging and disputes. **Gold labels** (true category, attributes, duplicate pairs) stay hidden from the pipeline to score it. A second workspace stays for isolation. The current 26-SKU fixtures stay for unit tests; the POC data is a separate dataset profile. |
| 2 | **Catalog contracts and storage** | Category tree (own tree, with an optional UNSPSC mapping column), product attributes, supplier items, enrichment suggestions and their review state, and category policy (floors, companions). New governed tools, for example `catalog.enrich.run` (asynchronous batch job), `catalog.suggestion.review`, `category.insights.read` and `category.whitespace.read`. A new `catalog` module ID so it can be sold and metered separately. |
| 3 | **Enrichment pipeline and review queue** | Python worker for rules, then embeddings, then model. Console screen for the queue with bulk accept, per-field thresholds, evidence and rollback. |
| 4 | **Durable intake-bot actions** | Order entry, quotes, AP invoices and returns still keep records and approvals in process memory. Add `sales.order.confirm`, `sales.quote.approve`, `ap.invoice.approve` and `service.return.approve` to the governed catalog so the demo survives a restart. |
| 5 | **Category analytics and dashboard** | Batch snapshot job and console cockpit. The typed analytics views from the paused spike (`infra/migrations/006_analytics_views.sql` in the stash) are a ready starting point for the SQL layer. |
| 6 | **Wiring into the bots** | Replace the hard-coded categories, matching, substitutes and GL history listed in the table above, and add the workflow triggers and forecast hierarchy. |
| 7 | **Demo automation and cost report** | Playwright run of the walkthrough, a five-minute reset, and a per-workspace cost report. |

## Measures of success

| Area | Target to beat |
| --- | --- |
| Enrichment | At least 90% top-1 category accuracy on auto-applied rows and at least 97% after review. Attribute F1 of at least 0.85. At least 80% recall on planted duplicates. Review time of 10 minutes or less per 100 SKUs. |
| Category intelligence | Finds every planted problem with no more than two false alarms per category view. Every insight cites its rows and states the money at stake. |
| Bots and control | The automated walkthrough passes from a clean reset. 100% of external effects need approval. Zero cross-workspace reads in the isolation suite. |
| Economics | Model and compute cost per workspace per month is reported for each module. |
| Demo | 35 minutes or less, with a reset of 5 minutes or less. |

These are proposed thresholds for a synthetic dataset. Real supplier files will be messier, so treat the first design-partner import as the real test of H1.

## Plan

About 8–10 weeks at 15–25 owner hours per week, with Codex lanes in parallel, the same way the milestones run.

| Weeks | Lane A | Lane B | Lane C | Owner |
| --- | --- | --- | --- | --- |
| 1 | Dataset generator and gold labels | Catalog contracts, migration and tools | Durable intake-bot actions (gap 4) | Taxonomy, thresholds, planted scenarios |
| 2–4 | Enrichment pipeline | Review queue screen | Category analytics snapshot | Review accuracy on gold labels |
| 4–6 | Bot wiring (gap 6) | Category cockpit screen | Workflow triggers and forecast hierarchy | Margin and companion rules |
| 7–8 | Walkthrough automation | Cost report | Reset and recovery checks | Rehearse, measure, cut what drags |

Cut scope before slipping: firmographic enrichment and the fraud category signal are the first to drop.

## Decisions for the owner

1. **Taxonomy.** Own merchandising tree with a UNSPSC mapping column (recommended), or ETIM, which is richer for electrical and industrial attributes but heavier. Check the licence terms of whichever standard is used.
2. **Auto-apply.** Which fields may change without review. The recommendation is attributes and descriptions only; categories always reviewed in the POC.
3. **External enrichment.** Fixture-only in the POC (recommended), or a real firmographic provider, which needs a privacy and contract review first.
4. **Data.** Synthetic only, or one design partner's anonymised supplier files to test H1 for real.
5. **Packaging.** Category intelligence as its own paid module, or part of Insights.
6. **Audience.** Self-validation, design partners or investors. This changes how much polish the cockpit needs.

See the [overview](README.md), [roadmap](roadmap.md), [architecture](architecture.md), [module scopes](modules.md) and [bot API](bots/api.md).
