"""Shared logging path for the app and evaluation. AI-assisted with OpenAI Codex."""
import re

from src.parser import parse, resolve_followup
from src.workout import EXERCISES, apply_action, normalize_exercise

EDIT_HELP = re.compile(r"^(?:how(?:dy| do| can| should| would)?|where can|can) i\b.*\b(?:change|edit|correct|update|fix|undo)\b")
CANCEL_QUESTION = re.compile(r"(?:stop asking(?: me)?(?: (?:that|this|about it))?|never mind|nevermind|cancel(?: that)?)")
STANDALONE_UNIT = re.compile(r"lbs?|pounds?|kgs?|kilograms?|none")

DENIAL = re.compile(r"i (?:didn['’]?t|did not|never) (?:do )?(?P<exercise>[a-z -]{1,80})")


def log_turn(message, sets, default_unit, pending=None, **parser_options):
    text = message.strip().casefold().rstrip("?.!")
    if text in {"hi", "hey", "hello", "hi there", "hey there"}:
        return sets, "Hey! Tell me what you lifted, or ask me to change a set in your current workout.", pending
    if EDIT_HELP.search(text):
        return sets, (
            "To edit your current workout, tell me the set number and what to change, "
            "or open Add or edit a set. Saved workouts can be viewed and exported from Progress."
        ), None
    if CANCEL_QUESTION.fullmatch(text):
        return sets, "Okay, I’ll drop that question. Tell me what you’d like to do next.", None
    if not pending and STANDALONE_UNIT.fullmatch(text):
        return sets, "There’s no open question. Send an exercise, weight, and reps when you’re ready to log a set.", None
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
