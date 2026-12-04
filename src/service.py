"""Shared logging path for the app and evaluation. AI-assisted with OpenAI Codex."""
import re

from src.parser import parse, resolve_followup
from src.workout import EXERCISES, apply_action, normalize_exercise

DENIAL = re.compile(r"i (?:didn['’]?t|did not|never) (?:do )?(?P<exercise>[a-z -]{1,80})")


def log_turn(message, sets, default_unit, pending=None, **parser_options):
    text = message.strip().casefold().rstrip("?.!")
    if text in {"hi", "hey", "hello", "hi there", "hey there"}:
        return sets, "Hey! Tell me what you lifted, or ask me to change a set in your current workout.", pending
    if denial := DENIAL.fullmatch(text):
        if normalize_exercise(denial["exercise"]) in EXERCISES:
            return sets, "Got it. What did you do instead? If there’s a set you want me to remove, tell me which one.", None
    if pending and text in {"what do you mean", "what do you mean by that"}:
        return sets, "I’m still working from your previous entry. You can answer with the missing detail or send the full set again, like “DB bench 40 lb x 10”.", pending
    action = parse(message, sets, default_unit, pending, **parser_options)
    try:
        updated, reply = apply_action(sets, action)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ValueError("I couldn't apply that entry. Check the exercise, load, unit, and reps.") from exc
    unresolved = pending if action["action"] == "reply" else None
    if action["action"] == "ask_clarification":
        unresolved, _ = resolve_followup(message, pending, default_unit)

    return updated, reply, unresolved
