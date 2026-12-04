"""Shared logging path for the app and evaluation. AI-assisted with OpenAI Codex."""
from src.parser import parse, resolve_followup
from src.workout import apply_action


def log_turn(message, sets, default_unit, pending=None, **parser_options):
    if pending and message.strip().casefold().rstrip("?.!") in {"what do you mean", "what do you mean by that"}:
        return sets, "I’m still working from your previous entry. You can answer with the missing detail or send the full set again, like “DB bench 40 lb x 10”.", pending
    action = parse(message, sets, default_unit, pending, **parser_options)
    try:
        updated, reply = apply_action(sets, action)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ValueError("I couldn't apply that entry. Check the exercise, load, unit, and reps.") from exc
    unresolved = None
    if action["action"] == "ask_clarification":
        unresolved, _ = resolve_followup(message, pending, default_unit)

    return updated, reply, unresolved
