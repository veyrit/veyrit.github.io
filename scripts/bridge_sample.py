"""Observe the released bridge demo and check the two public receipts offline."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

LEDGER = "ledger-verification.json"
DLQ = "dlq-inspection-replay.json"


def prepare_bridge(src: Path) -> dict[str, bytes]:
    """Run only from a temporary release export in an isolated child interpreter."""
    from build_flagship_samples import run
    if not src.resolve().is_relative_to("/tmp"):
        raise ValueError("bridge demonstration requires a temporary export")
    data = run(src, sys.executable, "-I", "-B", Path(__file__).resolve())
    ledger, dlq = json.loads(data)

    def encode(record):
        return (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

    raw = encode(dlq)
    ledger["dlq_receipt_sha256"] = sha256(raw).hexdigest()
    return {LEDGER: encode(ledger), DLQ: raw}


def observe_demo():
    """Capture verified results before the demo removes its temporary database."""
    import itertools
    import types
    from unittest.mock import patch

    src = Path.cwd()
    if not src.is_relative_to("/tmp") or not (src / "scripts/demo.py").is_file():
        raise ValueError("run this helper via build_utility_samples.py")
    sys.path.insert(0, str(src))
    from scripts import demo

    # Only the fixture store's lease nonces use a deterministic sequence. The
    # signing keyring still uses OS randomness and stays in the demo's private dir.
    leases = itertools.count(1)
    store_os = types.SimpleNamespace(**vars(demo.store.os))

    def nonce(n):
        if n != 16:
            raise ValueError("unexpected lease size")
        return sha256(f"veyrit-stage9-u6-lease-{next(leases)}".encode()).digest()[:n]

    store_os.urandom = nonce
    crash_headers = []
    serve = demo.serve

    def observe_target(get=None, post=None):
        if post is None:
            return serve(get=get)

        def target(path, headers, body):
            result = post(path, headers, body)
            if json.loads(body)["idempotency_key"] == "order:crash":
                crash_headers.append(headers["Idempotency-Key"])
            return result

        return serve(post=target)

    observed = {}
    replay = demo.store.replay_dlq

    def capture(function):
        def call(*args, **kwargs):
            result = function(*args, **kwargs)
            observed[function.__name__] = result
            if function is replay:
                observed["operator"] = args[3]
            return result
        return call

    with (patch.object(demo.store, "os", store_os),
          patch.object(demo, "serve", observe_target),
          patch.object(demo.store, "inspect_dlq", capture(demo.store.inspect_dlq)),
          patch.object(demo.store, "replay_dlq", capture(demo.store.replay_dlq)),
          patch.object(demo.store, "verify_ledger", capture(demo.store.verify_ledger)),
          patch.object(demo.poll, "poll_sync", capture(demo.poll.poll_sync))):
        before, after = demo.run_demo()

    # The released demo already compares verify-ledger stdout with verify_ledger().
    # The public demo summary omits the delivery head, so retain the full result.
    ledger = dict(after, **observed["verify_ledger"], poll_sync=observed["poll_sync"],
                  source_events=before["source_events"], crash_idempotency_keys=crash_headers,
                  crash_idempotency_key_unchanged=len(crash_headers) == 2 and len(set(crash_headers)) == 1)
    dlq = {name: observed[name] for name in ("inspect_dlq", "replay_dlq", "operator")}
    return ledger, dlq


def bridge_preview(blobs):
    """Compare the signed-feed decisions, final delivery states and operator receipt."""
    from samples_gate import parse_json
    ledger = parse_json(blobs[LEDGER])
    dlq = parse_json(blobs[DLQ])
    try:
        return reconcile(ledger, dlq, sha256(blobs[DLQ]).hexdigest())
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise ValueError("invalid bridge receipt fields") from exc


def reconcile(ledger, dlq, dlq_digest):
    states, sources = ledger["delivery_states"], ledger["source_events"]
    poll, decisions = ledger["poll_sync"], ledger["decisions"]
    inspected, replay = dlq["inspect_dlq"], dlq["replay_dlq"]
    delivered, superseded, inbox = states["delivered"], states["superseded"], ledger["inbox_events"]

    counts = [inbox, *states.values(), *decisions.values(), *sources.values()]
    counts.extend(ledger[key] for key in (
        "target_attempts", "target_effects", "target_double_writes", "causal_order_regressions",
        "recovered_leases", "replayed_dlq_events", "dlq_events", "audit_records", "delivery_audit_records"))
    if any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("invalid bridge counts")
    if not (inbox == delivered + superseded == sum(states.values()) == 5 and delivered == 4):
        raise ValueError("bridge inbox conservation failed")
    if (ledger["target_effects"] != delivered or ledger["target_attempts"] != 7
            or ledger["target_double_writes"] != 0 or ledger["causal_order_regressions"] != 0):
        raise ValueError("unexpected bridge target effects")
    push_count = sources["billing_webhooks"] + sources["orders_webhooks"]
    if (push_count != 5 or sources["orders_poll"] != 3 or poll["pages_committed"] != 2
            or ledger["source_cursors"] != {poll["source_id"]: poll["cursor_after"]}
            or not (ledger["audit_records"] == sum(sources.values()) == sum(decisions.values()) == 8)
            or decisions["admitted"] != inbox or decisions["duplicate_ignored"] != 1
            or poll["admitted_superseded"] != superseded or poll["admitted_pending"] != 2):
        raise ValueError("push and poll receipts disagree")
    for head in (ledger["head_chain_sha256"], ledger["delivery_head_chain_sha256"],
                 replay["delivery_head_chain_sha256"]):
        if not re.fullmatch("[0-9a-f]{64}", head):
            raise ValueError("invalid bridge chain head")
    if poll["head_chain_sha256"] != ledger["head_chain_sha256"]:
        raise ValueError("poll checkpoint mismatch")
    keys = ledger["crash_idempotency_keys"]
    if (ledger["recovered_leases"] != 1 or ledger["crash_idempotency_key_unchanged"] is not True
            or len(keys) != 2 or keys[0] != keys[1] or not re.fullmatch(r"operations:2:[0-9a-f]{64}", keys[0])):
        raise ValueError("crash recovery mismatch")
    if ledger["dlq_receipt_sha256"] != dlq_digest:
        raise ValueError("DLQ receipt digest mismatch")
    if (inspected["idempotency_key"] != "order:poison" or inspected["last_http_status"] != 422
            or inspected["terminal_reason_code"] != "PERMANENT_TARGET_REJECTION"
            or inspected["delivery_state"] != "dead_lettered"
            or inspected["delivery_history"][-1]["http_status"] != inspected["last_http_status"]):
        raise ValueError("DLQ inspection mismatch")
    if (ledger["replayed_dlq_events"] != 1 or ledger["dlq_events"] != 0
            or replay["event_seq"] != inspected["event_seq"] or replay["state_after"] != "pending"
            or not (replay["dlq_count"] == inspected["dlq_count"] == 1)
            or not (inspected["delivery_history"][-1]["delivery_audit_seq"]
                    < replay["delivery_audit_seq"] < ledger["delivery_audit_records"])
            or dlq["operator"] != "demo-operator"):
        raise ValueError("DLQ replay mismatch")

    rows = [
        ("Push", f"{push_count} webhooks", f'{decisions["duplicate_ignored"]} duplicate ignored'),
        ("Poll", f'{sources["orders_poll"]} events on {poll["pages_committed"]} pages',
         f'Cursor {poll["cursor_after"]}'),
        ("Crash recovery", f'{ledger["recovered_leases"]} expired lease',
         f"{len(keys)} POSTs with the same Idempotency-Key"),
        ("Inspection", inspected["idempotency_key"],
         f'{inspected["last_http_status"]} {inspected["terminal_reason_code"]}'),
        ("DLQ replay", f'{ledger["replayed_dlq_events"]} replay by {dlq["operator"]}',
         f'{inspected["delivery_state"]} → {replay["state_after"]}'),
        ("Inbox", f"{inbox} events", f"{delivered} delivered + {superseded} superseded"),
        ("Target", f'{ledger["target_attempts"]} attempts for {ledger["target_effects"]} effects',
         f'{ledger["target_double_writes"]} double writes · {ledger["causal_order_regressions"]} causal regressions'),
    ]
    return "Push, poll and recovery · Synthetic run", ("Stage", "Evidence", "Result"), rows


if __name__ == "__main__":
    print(json.dumps(observe_demo(), allow_nan=False))
