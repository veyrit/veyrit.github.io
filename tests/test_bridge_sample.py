"""Target the receipt relationships without relying on the outer manifest digest."""
from hashlib import sha256
import json
import unittest

from support import ROOT
from bridge_sample import DLQ, LEDGER, bridge_preview


class BridgeTests(unittest.TestCase):
    def setUp(self):
        directory = ROOT / "site/assets/samples/webhook-sync-bridge"
        self.blobs = {name: (directory / name).read_bytes() for name in (LEDGER, DLQ)}
        self.ledger = json.loads(self.blobs[LEDGER])
        self.dlq = json.loads(self.blobs[DLQ])

    def reject(self, reason, *, dlq=None, **changes):
        blobs = self.blobs.copy()
        if dlq is not None:
            blobs[DLQ] = json.dumps(dlq).encode()
            changes["dlq_receipt_sha256"] = sha256(blobs[DLQ]).hexdigest()
        blobs[LEDGER] = json.dumps(self.ledger | changes).encode()
        with self.assertRaisesRegex(ValueError, reason):
            bridge_preview(blobs)

    def test_demo(self):
        _, headers, rows = bridge_preview(self.blobs)
        self.assertTrue(all(len(row) == len(headers) for row in rows))
        visible = " ".join(" ".join(row) for row in rows)
        for value in ("4 delivered + 1 superseded", "422 PERMANENT_TARGET_REJECTION", "order:poison",
                      "same Idempotency-Key", "0 double writes", "0 causal regressions"):
            self.assertIn(value, visible)

    def test_conservation(self):
        self.reject("inbox conservation", inbox_events=6)
        for state in ("delivered", "superseded", "pending"):
            with self.subTest(state=state):
                states = self.ledger["delivery_states"].copy()
                states[state] += 1
                self.reject("inbox conservation", delivery_states=states)

    def test_target(self):
        for field in ("target_double_writes", "causal_order_regressions", "target_effects"):
            with self.subTest(field=field):
                self.reject("target effects", **{field: 1})
        self.reject("invalid bridge counts", target_double_writes=False)

    def test_heads(self):
        for field in ("head_chain_sha256", "delivery_head_chain_sha256"):
            for digest in ("f"*63, "x"*64):
                with self.subTest(field=field, digest=digest):
                    self.reject("chain head", **{field: digest})

    def test_crash(self):
        self.reject("crash recovery", recovered_leases=0)
        self.reject("crash recovery", crash_idempotency_key_unchanged=False)
        self.reject("crash recovery", crash_idempotency_keys=[self.ledger["crash_idempotency_keys"][0], "other"])

    def test_poll(self):
        self.reject("push and poll", source_cursors={"orders_poll": "page:1"})
        self.reject("poll checkpoint", poll_sync=self.ledger["poll_sync"] | {"head_chain_sha256": "a"*64})

    def test_dlq_binding(self):
        self.reject("DLQ receipt digest", dlq_receipt_sha256="f"*64)

    def test_inspection(self):
        for key, value in (("last_http_status", 503), ("idempotency_key", "order:other"),
                           ("terminal_reason_code", "ACCEPTED")):
            with self.subTest(key=key):
                inspected = self.dlq["inspect_dlq"] | {key: value}
                self.reject("DLQ inspection", dlq=self.dlq | {"inspect_dlq": inspected})

    def test_replay(self):
        self.reject("DLQ replay", replayed_dlq_events=0)
        for key, value in (("event_seq", 1), ("state_after", "delivered"), ("delivery_audit_seq", 1)):
            with self.subTest(key=key):
                replay = self.dlq["replay_dlq"] | {key: value}
                self.reject("DLQ replay", dlq=self.dlq | {"replay_dlq": replay})
