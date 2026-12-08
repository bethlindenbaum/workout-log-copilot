"""Replay annotated conversations and report field and turn metrics. AI-assisted with Codex."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from src.service import log_turn

FIELDS = ("exercise", "load", "unit", "reps", "set_type", "note")


def evaluate(cases, *, include_chat=True, **options):
    total = exact = correct_fields = all_fields = correct_decisions = 0
    timings = []
    failures = []
    for case in cases:
        sets, pending = [], None
        recent_chat = []
        for turn in case["turns"]:
            total += 1
            start = perf_counter()
            error = None
            try:
                sets, reply, pending = log_turn(
                    turn["message"], sets, case["default_unit"], pending,
                    recent_chat=recent_chat if include_chat else (), **options,
                )
            except ValueError as exc:
                error = reply = str(exc)
            recent_chat = [*recent_chat[-4:], ("user", turn["message"]), ("assistant", reply)]
            timings.append(1000 * (perf_counter() - start))
            expected = turn["expected"]
            actual = [{key: value for key, value in asdict(row).items() if key in FIELDS} for row in sets]
            wants_clarification = turn.get("clarify", False)
            got_clarification = pending is not None
            decision_ok = error is None and got_clarification == wants_clarification
            correct_decisions += decision_ok
            match = decision_ok and expected == actual
            exact += match
            all_fields += max(len(expected), len(actual)) * len(FIELDS)
            if error is None:
                correct_fields += sum(
                    left[key] == right[key]
                    for left, right in zip(expected, actual) for key in FIELDS
                )
            if not match:
                failures.append({
                    "case": case["id"],
                    "message": turn["message"],
                    "expected": expected,
                    "actual": actual,
                    "expected_clarification": wants_clarification,
                    "actual_clarification": got_clarification,
                    "error": error,
                })
    if not total:
        raise ValueError("The evaluation file must contain at least one annotated turn.")
    return {
        "mode": options["mode"],
        "history": options["use_history"],
        "recent_chat": include_chat,
        "json_mode": options["constrained"],
        "turns": total,
        "exact_turn_accuracy": exact / total,
        "field_accuracy": correct_fields / all_fields if all_fields else None,
        "clarification_decision_accuracy": correct_decisions / total,
        "median_latency_ms": round(median(timings), 3),
        "failures": failures,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=Path("data/smoke.json"))
    cli.add_argument("--mode", choices=["baseline", "zero-shot", "few-shot"], default="baseline")
    cli.add_argument("--no-history", action="store_true")
    cli.add_argument("--no-chat", action="store_true", help="Omit previous chat while retaining structured workout state.")
    cli.add_argument("--json-mode", action="store_true", help="Request JSON object mode from a compatible endpoint.")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    cases = json.loads(args.data.read_text(encoding="utf-8"))
    result = evaluate(
        cases, mode=args.mode, use_history=not args.no_history,
        constrained=args.json_mode, include_chat=not args.no_chat,
    )
    report = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
