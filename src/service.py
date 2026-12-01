"""Shared logging path for the app and evaluation. AI-assisted with OpenAI Codex."""
import re

from src.parser import parse
from src.workout import apply_action


def log_turn(message, sets, default_unit, pending=None, **parser_options):
    action = parse(message, sets, default_unit, pending, **parser_options)
    try:
        updated, reply = apply_action(sets, action)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ValueError("I couldn't apply that entry. Check the exercise, load, unit, and reps.") from exc
    unresolved = None
    if action["action"] == "ask_clarification":
        unresolved = message
        if pending and re.fullmatch(r"set\s+\d+", message.strip(), re.I):
            unresolved = re.sub(r"\bthat\b", message.strip(), pending, count=1, flags=re.I)

    return updated, reply, unresolved
