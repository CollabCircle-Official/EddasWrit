"""Validation utilities for browser research bundles.

Validation is deliberately read-only. It checks the exported contract without
replaying or mutating a game save.
"""
import argparse
import json
from pathlib import Path


REQUIRED_TOP_LEVEL = {"export_schema", "exported_at", "save_id", "current_state",
                      "history", "beliefs", "state_events", "trace"}


def validate_bundle(bundle):
    errors = []
    if not isinstance(bundle, dict):
        return {"ok": False, "errors": ["bundle must be a JSON object"]}
    if bundle.get("export_schema") != "eddas-writ-research-v2":
        errors.append("unsupported export_schema")
    missing = sorted(REQUIRED_TOP_LEVEL - set(bundle))
    if missing:
        errors.append(f"missing top-level fields: {', '.join(missing)}")
    if not isinstance(bundle.get("save_id"), str) or not bundle.get("save_id"):
        errors.append("save_id must be a non-empty string")
    if not isinstance(bundle.get("current_state"), dict):
        errors.append("current_state must be an object")

    history = bundle.get("history", [])
    if not isinstance(history, list):
        errors.append("history must be an array")
        history = []
    turns = [row.get("turn") for row in history if isinstance(row, dict)]
    if len(turns) != len(history) or any(type(turn) is not int for turn in turns):
        errors.append("history turns must be integers")
    if turns != sorted(set(turns)):
        errors.append("history turns must be strictly increasing")
    if any(not isinstance(row.get("state"), dict) or not isinstance(row.get("message"), str)
           or not isinstance(row.get("action"), str) or not isinstance(row.get("input_text"), str)
           for row in history if isinstance(row, dict)):
        errors.append("each history row needs state, message, action and input_text")
    if history and isinstance(bundle.get("current_state"), dict):
        if history[-1].get("state") != bundle["current_state"]:
            errors.append("current_state does not match the last history state")

    beliefs = bundle.get("beliefs", [])
    if not isinstance(beliefs, list):
        errors.append("beliefs must be an array")
        beliefs = []
    belief_ids = [row.get("id") for row in beliefs if isinstance(row, dict)]
    if len(belief_ids) != len(beliefs) or any(type(bid) is not int for bid in belief_ids):
        errors.append("belief ids must be integers")
    if len(belief_ids) != len(set(belief_ids)):
        errors.append("belief ids must be unique")

    events = bundle.get("state_events", [])
    if not isinstance(events, list):
        errors.append("state_events must be an array")
        events = []
    sequences = [row.get("seq") for row in events if isinstance(row, dict)]
    if len(sequences) != len(events) or any(type(seq) is not int for seq in sequences):
        errors.append("state event sequences must be integers")
    if sequences != sorted(set(sequences)):
        errors.append("state event sequences must be strictly increasing")

    trace = bundle.get("trace", [])
    if not isinstance(trace, list):
        errors.append("trace must be an array")
        trace = []
    if any(not isinstance(row, dict) or not isinstance(row.get("corr_id"), str)
           or not row.get("corr_id") or not isinstance(row.get("hop"), str)
           or not row.get("hop") or not isinstance(row.get("payload"), dict)
           for row in trace):
        errors.append("each trace row needs corr_id, hop and object payload")

    event_by_seq = {row.get("seq"): row for row in events if isinstance(row, dict)}
    linked_sequences = []
    for row in trace:
        if not isinstance(row, dict) or row.get("hop") != "state_mutation":
            continue
        seqs = row.get("payload", {}).get("seqs") if isinstance(row.get("payload"), dict) else None
        if not isinstance(seqs, list) or not seqs:
            errors.append("state_mutation trace rows need a non-empty seqs array")
            continue
        for seq in seqs:
            linked_sequences.append(seq)
            event = event_by_seq.get(seq)
            if event is None:
                errors.append(f"state_mutation references missing event seq={seq}")
            elif event.get("corr_id") != row.get("corr_id"):
                errors.append(f"state event correlation mismatch seq={seq}")
    if len(linked_sequences) != len(set(linked_sequences)):
        errors.append("state events must be linked exactly once")
    missing_events = sorted(set(event_by_seq) - set(linked_sequences))
    if missing_events:
        errors.append("unreferenced state events: " + ", ".join(map(str, missing_events)))

    return {
        "ok": not errors,
        "errors": errors,
        "history_rows": len(history),
        "beliefs": len(beliefs),
        "state_events": len(events),
        "trace_rows": len(trace),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate an Edda's Writ research export")
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args(argv)
    try:
        result = validate_bundle(json.loads(args.bundle.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as exc:
        result = {"ok": False, "errors": [str(exc)]}
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
