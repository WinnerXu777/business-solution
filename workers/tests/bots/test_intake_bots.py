from datetime import datetime, timedelta
import unittest

from workers.bs_worker.bots.service import FixtureBots
from workers.bs_worker.chat.gateway import fake_gateway_stdio


def scope(key, actor="actor-operator", tenant="tenant-rivetquay"):
    return {
        "version": "v1", "tenantId": tenant, "actor": {"id": actor, "kind": "person"},
        "source": "rest", "traceId": "trace-intake", "correlationId": "correlation-intake",
        "idempotencyKey": key,
    }


def body(text, key, source="email", **extra):
    return {"text": text, "sourceId": key, "source": source, "route": "native", **extra}


def output(run):
    if run["status"] != "completed":
        raise AssertionError(run)
    return run["result"]["output"]


def approve(host, run, key="approve"):
    approval = {"approvalId": run["pending"]["approval"]["id"]}
    return host.dispatch("resume", scope(key, "actor-approver"), "approver", run["id"], approval)


class IntakeCase(unittest.TestCase):
    def setUp(self):
        self.gateway_context = fake_gateway_stdio()
        self.host = FixtureBots(self.gateway_context.__enter__(), lambda *_: False)

    def tearDown(self):
        self.gateway_context.__exit__(None, None, None)

    def start(self, command, key, payload, actor="actor-operator", role="operator", tenant="tenant-rivetquay"):
        return self.host.dispatch(command, scope(key, actor, tenant), role, body=payload)


class OrderEntryTests(IntakeCase):
    def test_order_needs_approval_then_reserves_stock_and_credit(self):
        text = "customer: cust-001; ship-to: dock-a\n2 x RV-GL100"
        run = self.start("order-entry", "oe", body(text, "email-1"))
        self.assertEqual(run["status"], "pending_approval", run)
        draft = run["pending"]["draft"]
        self.assertEqual(draft["shipToId"], "dock-a")
        self.assertEqual(draft["lines"][0]["skuId"], "sku-001")
        self.assertEqual(draft["lines"][0]["priceSource"], "contract")
        self.assertEqual(draft["subtotalCents"], 1200)
        self.assertEqual(run["pending"]["approval"]["tool"], "sales.order.confirm")

        with self.assertRaises(KeyError):
            self.host.dispatch("resume", scope("self", "actor-admin"), "admin", run["id"],
                               {"approvalId": run["pending"]["approval"]["id"]})
        order = output(approve(self.host, run))
        self.assertEqual(order["status"], "confirmed_fixture")
        sales = self.host.workspace(scope("ws")).intake.sales
        self.assertEqual(sales.inventory["sku-001"], 3)
        self.assertEqual(sales.exposure["cust-001"], 1200)

        repeat = self.start("order-entry", "oe-repeat", body(text, "email-1"))
        self.assertEqual(output(repeat), {"state": "duplicate", "recordId": order["id"]})
        changed = self.start("order-entry", "oe-changed", body(text.replace("2 x", "3 x"), "email-1"))
        self.assertEqual(changed["result"]["code"], "idempotency_conflict")

    def test_ambiguous_requests_become_clarifying_questions(self):
        two_docks = output(self.start("order-entry", "dock", body("customer: cust-001\n2 x RV-GL100", "c-1")))
        self.assertEqual(two_docks["reasons"], ["ship_to_unresolved"])
        self.assertEqual(set(two_docks["shipToOptions"]), {"dock-a", "dock-b"})

        unknown = output(self.start("order-entry", "who", body("customer: Nobody Ltd\n2 x RV-GL100", "c-2")))
        self.assertEqual(unknown["reasons"], ["customer_unresolved"])

        vague = output(self.start("order-entry", "what", body("customer: cust-002\n2 x widgets", "c-3")))
        self.assertEqual(vague["reasons"], ["sku_clarification"])

        over_limit = output(self.start("order-entry", "credit", body("customer: cust-002\n500 x RV-HW600", "c-4")))
        self.assertEqual(over_limit["reasons"], ["credit_limit_exceeded"])
        self.assertEqual(over_limit["credit"]["currentExposureCents"], 67300)

        on_hold = output(self.start("order-entry", "hold", body("customer: cust-003\n1 x RV-GL100", "c-5")))
        self.assertEqual(on_hold["reasons"], ["credit_hold"])

    def test_readers_cannot_start_and_other_workspaces_have_no_terms(self):
        with self.assertRaises(PermissionError):
            self.start("order-entry", "reader", body("customer: cust-001\n1 x RV-GL100", "r-1"),
                       actor="actor-reader", role="reader")
        foreign = self.start("order-entry", "foreign", body("customer: cust-isolation\n1 x sku-isolation", "f-1"),
                             actor="actor-isolation", tenant="tenant-spoolharbour")
        self.assertEqual(output(foreign)["reasons"], ["customer_terms_unavailable"])


class QuoteTests(IntakeCase):
    def test_quote_issues_within_margin_and_schedules_a_reminder(self):
        quote = output(self.start("quote", "q", body("customer: cust-001\n20 x RV-GL100", "rfq-1")))
        self.assertEqual(quote["status"], "issued_fixture")
        line = quote["lines"][0]
        self.assertFalse(line["marginException"])
        self.assertGreaterEqual(line["marginBps"], line["marginFloorBps"])
        self.assertEqual(line["backorderQuantity"], 15)
        self.assertEqual(line["substitutes"], [{"skuId": "sku-005", "availableQuantity": 48}])
        self.assertEqual((quote["expiresOn"], quote["remindOn"]), ("2026-12-09", "2026-12-06"))

        self.assertEqual(self.host.dispatch("quote-reminders", scope("early"), "reader"), [])
        self.host.now = lambda: datetime.fromisoformat("2026-12-06T15:00:00+00:00")
        [reminder] = self.host.dispatch("quote-reminders", scope("due"), "reader")
        self.assertEqual(reminder["quoteId"], quote["id"])
        self.assertEqual(reminder["status"], "draft")

    def test_a_target_price_below_the_margin_floor_needs_approval(self):
        run = self.start("quote", "low", body("customer: cust-001\n20 x RV-GL100 at 300", "rfq-2"))
        self.assertEqual(run["status"], "pending_approval", run)
        self.assertTrue(run["pending"]["draft"]["marginException"])
        self.assertEqual(run["pending"]["approval"]["tool"], "sales.quote.approve")
        self.assertEqual(output(approve(self.host, run))["status"], "issued_fixture")


class PayablesTests(IntakeCase):
    def received_order(self):
        run = self.host.dispatch("purchase", scope("buy"), "operator",
                                 body=body("Draft pr-001", "chat-1", source="chat"))
        order = output(approve(self.host, run, "approve-po"))["id"]
        self.host.dispatch("receipt", scope("receive"), "operator", order,
                           {"id": "receipt-1", "lines": [{"skuId": "sku-001", "quantity": 60}]})
        return order

    def invoice(self, order, number="INV-77", hst=3276, total=28476, date="2026-11-24", po=None):
        # Vendors name themselves on invoices; resolve by the vendor's display name.
        vendor = self.host.workspace(scope("ws")).intake.ap.vendors["vendor-002"]["name"]
        return (f"vendor: {vendor}\ninvoice: {number}\ndate: {date}\npo: {po or order}\n"
                f"currency: CAD\nhst cents: {hst}\ntotal cents: {total}\nline: sku-001, 60, 420")

    def test_matched_invoice_is_approved_once_with_a_gl_suggestion(self):
        order = self.received_order()
        text = self.invoice(order)
        run = self.start("ap-invoice", "ap", body(text, "ap-1"))
        self.assertEqual(run["status"], "pending_approval", run)
        draft = run["pending"]["draft"]
        self.assertEqual((draft["vendorId"], draft["match"]["state"]), ("vendor-002", "matched"))
        self.assertEqual(draft["lines"][0]["glSuggestion"]["accountCode"], "5100")
        bill = output(approve(self.host, run))
        self.assertEqual(bill["status"], "approved_fixture")

        again = self.start("ap-invoice", "ap-again", body(text, "ap-2"))
        self.assertEqual(output(again), {"state": "duplicate", "billId": bill["id"]})
        conflict = self.start("ap-invoice", "ap-conflict",
                              body(text.replace("total cents: 28476", "total cents: 28477")
                                       .replace("hst cents: 3276", "hst cents: 3277"), "ap-3"))
        self.assertEqual(output(conflict)["reasons"], ["invoice_number_amount_conflict"])

    def test_accounting_checks_route_exceptions_to_the_queue(self):
        order = self.received_order()

        def submit(key, **changes):
            text = self.invoice(order, number=key.upper(), **changes)
            return output(self.start("ap-invoice", key, body(text, key)))

        self.assertEqual(submit("hst", hst=3000, total=28200)["reasons"], ["hst_mismatch"])
        self.assertEqual(submit("sum", total=99999)["reasons"], ["invoice_total_mismatch"])
        self.assertEqual(submit("future", date="2026-12-31")["reasons"], ["future_invoice_date"])
        self.assertEqual(submit("nopo", po="po-missing")["reasons"], ["po_unresolved"])
        queue = self.host.dispatch("ap-exceptions", scope("queue"), "approver")
        self.assertEqual(sorted(row["reasons"][0] for row in queue),
                         ["future_invoice_date", "hst_mismatch", "invoice_total_mismatch", "po_unresolved"])

    def test_an_invoice_before_receipt_is_an_exception(self):
        run = self.host.dispatch("purchase", scope("buy"), "operator",
                                 body=body("Draft pr-001", "chat-1", source="chat"))
        order = output(approve(self.host, run, "approve-po"))["id"]
        early = output(self.start("ap-invoice", "early", body(self.invoice(order), "early")))
        self.assertEqual(early["reasons"], ["insufficient_receipts:sku-001"])


class CustomerServiceTests(IntakeCase):
    def ask(self, key, text, customer="cust-001"):
        return self.start("customer-service", key, body(
            text, key, source="chat", conversationId="conv-" + customer, verifiedCustomerId=customer,
        ))

    def test_status_and_tracking_are_scoped_to_the_verified_customer(self):
        status = output(self.ask("status", "What's the status of ord-001?"))
        self.assertEqual((status["state"], status["orderStatus"]), ("order_status", "fulfilled"))
        tracking = output(self.ask("track", "Tracking for ord-001 please"))
        self.assertEqual(tracking["shipment"]["trackingNumber"], "FIX-FABLE-0001")
        self.assertNotIn("unitPricesCents", tracking["shipment"])

        other = output(self.ask("other", "status of ord-001", customer="cust-002"))
        self.assertEqual((other["state"], other["reasons"]), ("staff_review", ["order_unavailable"]))
        [queued] = self.host.dispatch("service-queue", scope("queue"), "operator")
        self.assertEqual(queued["id"], other["id"])

    def test_returns_need_approval_and_cannot_exceed_the_purchase(self):
        run = self.ask("return", "I want to return 1 sku-001 from ord-001, unopened")
        self.assertEqual(run["status"], "pending_approval", run)
        memo = run["pending"]["draft"]["creditMemo"]
        self.assertEqual(memo, {"status": "draft", "currency": "CAD", "merchandiseCents": 24125,
                                "restockingFeeCents": 3619, "creditCents": 20506})
        self.assertEqual(output(approve(self.host, run))["status"], "rma_approved_fixture")

        too_many = output(self.ask("more", "Return 2 sku-001 from ord-001, unopened"))
        self.assertEqual(too_many["reasons"], ["return_quantity_exceeds_eligible"])
        damaged = output(self.ask("damaged", "Return 1 sku-001 from ord-001, damaged"))
        self.assertEqual(damaged["reasons"], ["return_condition_needs_review"])
        negated = output(self.ask("negated", "Return 1 sku-001 from ord-001, not unopened"))
        self.assertEqual(negated["reasons"], ["return_condition_needs_review"])


class ControlsAndMetricsTests(IntakeCase):
    def test_an_admin_can_pause_a_single_bot(self):
        policies = self.host.dispatch("policy", scope("read", "actor-admin"), "admin")
        bots = policies["bots"]
        bots["controls"]["quote"] = {"enabled": False}
        self.host.dispatch("policy-update", scope("pause", "actor-admin"), "admin", body={
            "expectedVersion": policies["version"], "procurement": policies["procurement"],
            "collections": policies["collections"], "bots": bots,
        })
        with self.assertRaises(PermissionError):
            self.start("quote", "paused", body("customer: cust-001\n1 x RV-GL100", "rfq-p"))
        status = output(self.start("customer-service", "still-on", body(
            "status of ord-001", "cs-on", source="chat", conversationId="c", verifiedCustomerId="cust-001",
        )))
        self.assertEqual(status["state"], "order_status")

    def test_metrics_ignore_pending_approvals_in_the_rate(self):
        self.start("quote", "pending", body("customer: cust-001\n20 x RV-GL100 at 300", "rfq-m"))
        output(self.start("quote", "issued", body("customer: cust-001\n20 x RV-GL100", "rfq-n")))
        report = {row["botId"]: row for row in self.host.dispatch("metrics", scope("m"), "reader")}
        quote = report["quote"]
        self.assertEqual((quote["handled"], quote["approvalRequested"], quote["approved"]), (1, 1, 0))
        self.assertIsNone(quote["approvalRate"], "an undecided approval is not a rejection")


if __name__ == "__main__":
    unittest.main()
