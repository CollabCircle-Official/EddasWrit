"""Deterministic replay verification for versioned research exports."""
import argparse
import json
import tempfile
from pathlib import Path

from .research_export import validate_bundle


VOLATILE_STATE_FIELDS = {"last_corr", "last_chain"}


def _stable_state(state):
    return {key: value for key, value in state.items() if key not in VOLATILE_STATE_FIELDS}


def replay_bundle(bundle):
    validation = validate_bundle(bundle)
    if not validation["ok"]:
        return {"ok": False, "status": "invalid_bundle", "errors": validation["errors"]}
    provider = bundle["current_state"].get("provider", "rules")
    if provider != "rules":
        return {
            "ok": False,
            "status": "unsupported_provider",
            "provider": provider,
            "reason": "Exact replay of model proposals requires recorded proposal replay; rules journeys are deterministic.",
        }
    history = bundle["history"]
    initial = history[0]["state"] if history else bundle["current_state"]
    with tempfile.TemporaryDirectory(prefix="eddas_writ_replay_") as directory:
        from .web import WebSession

        session = WebSession(Path(directory), initial.get("role", "courier"),
                             initial.get("gate", "D"), "rules", initial.get("model", "qwen3:4b"))
        try:
            replayed = 0
            for row in history[1:]:
                action = row.get("action", "")
                if not action:
                    return {"ok": False, "status": "missing_action", "turn": row.get("turn")}
                session.action(action, row.get("input_text", ""))
                replayed += 1
            actual = _stable_state(session.state)
            expected = _stable_state(bundle["current_state"])
            return {
                "ok": actual == expected,
                "status": "matched" if actual == expected else "state_mismatch",
                "replayed_turns": replayed,
                "expected_state": expected,
                "actual_state": actual,
            }
        finally:
            session.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Replay-check an Edda's Writ research export")
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args(argv)
    try:
        bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
        result = replay_bundle(bundle)
    except (OSError, json.JSONDecodeError) as exc:
        result = {"ok": False, "status": "read_error", "errors": [str(exc)]}
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
