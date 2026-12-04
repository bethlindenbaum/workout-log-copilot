"""Workout data and validated changes. AI-assisted with OpenAI Codex."""
from dataclasses import asdict, dataclass, replace
from difflib import SequenceMatcher
from math import isfinite
import re
from uuid import uuid4

EXERCISES = {
    "Dumbbell bench press": ("db bench", "db benched", "db bench press", "dumbbell bench", "dumbbell benched"),
    "Barbell bench press": ("barbell bench", "barbell benched", "bench press", "bench", "benched"),
    "Incline dumbbell press": ("incline db", "db incline", "incline db press"),
    "Dumbbell shoulder press": ("db shoulder press", "db ohp"),
    "Overhead press": ("ohp", "barbell shoulder press"),
    "Back squat": ("squat", "barbell squat"),
    "Front squat": (),
    "Goblet squat": (),
    "Deadlift": ("conventional deadlift",),
    "Romanian deadlift": ("rdl",),
    "Dumbbell row": ("db row", "one arm row", "one-arm row"),
    "Barbell row": ("bb row",),
    "Cable row": ("seated row", "seated cable row"),
    "Lat pulldown": ("pulldown", "lat pull down"),
    "Leg press": (),
    "Leg curl": ("hamstring curl",),
    "Leg extension": (),
    "Biceps curl": ("curl", "bicep curl", "db curl"),
    "Triceps pushdown": ("pushdown",),
    "Lateral raise": ("lat raise", "db lateral raise"),
    "Hip thrust": (),
    "Calf raise": (),
    "Pull-up": ("pull up", "pullup", "pullups", "pull ups", "pull-ups"),
    "Push-up": ("push up", "pushup", "pushups", "push ups", "push-ups"),
    "Dip": ("dips",),
}
EXERCISE_NAMES = {
    name: canonical
    for canonical, aliases in EXERCISES.items()
    for name in (canonical.casefold(), *aliases)
}
EXERCISE_WORDS = {word for name in EXERCISE_NAMES for word in name.split()}

UNITS = ("lb", "kg", "bodyweight")
SET_TYPES = ("Working", "Warm-up")


def normalize_exercise(name):
    """Resolve catalog aliases and consistently normalize free-text names."""
    cleaned = " ".join(name.strip().split())
    if not cleaned or len(cleaned) > 80:
        raise ValueError("Enter an exercise name between 1 and 80 characters.")
    lookup = re.sub(r"\bdumbell\b", "dumbbell", cleaned.casefold())
    if lookup in EXERCISE_NAMES:
        return EXERCISE_NAMES[lookup]

    words = lookup.split()
    candidates = {}
    for alias, canonical in EXERCISE_NAMES.items():
        alias_words = alias.split()
        if len(words) != len(alias_words):
            continue
        differences = [(word, expected) for word, expected in zip(words, alias_words) if word != expected]
        if len(differences) != 1:
            continue
        word, expected = differences[0]
        if word in EXERCISE_WORDS or min(len(word), len(expected)) < 4:
            continue
        if not word.isalpha() or not expected.isalpha():
            continue
        similarity = SequenceMatcher(None, word, expected).ratio()
        if similarity < 0.70:
            continue
        score = SequenceMatcher(None, lookup, alias).ratio()
        if score >= 0.82:
            candidates[canonical] = max(score, candidates.get(canonical, 0))

    ranked = sorted(candidates.items(), key=lambda candidate: candidate[1], reverse=True)
    if ranked and (len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= 0.08):
        return ranked[0][0]
    return cleaned.capitalize()


@dataclass(frozen=True)
class WorkoutSet:
    id: str
    exercise: str
    reps: int
    load: float
    unit: str
    set_type: str
    note: str

    @property
    def exercise_id(self):
        return self.exercise.casefold()


def validate_set(values, set_id):
    exercise = normalize_exercise(values["exercise"])
    reps = values["reps"]
    load = values["load"]
    unit = values["unit"]
    set_type = values.get("set_type", "Working")
    note = values.get("note", "")
    if type(reps) is not int or not 1 <= reps <= 1000:
        raise ValueError("Reps must be a whole number between 1 and 1,000.")
    if type(load) not in (float, int) or not 0 <= load <= 100000 or not isfinite(load):
        raise ValueError("Load must be a finite, nonnegative number up to 100,000.")
    if unit not in UNITS or (unit == "bodyweight" and load != 0):
        raise ValueError("Choose lb, kg, or bodyweight. Use zero load for bodyweight.")
    if set_type not in SET_TYPES or not isinstance(note, str) or len(note) > 300:
        raise ValueError("Choose a valid set type and keep notes within 300 characters.")
    return WorkoutSet(set_id, exercise, reps, float(load), unit, set_type, note.strip())


def apply_action(sets, action):
    """Apply an entire validated change, returning a new draft and confirmation."""
    if not isinstance(action, dict):
        raise ValueError("The parser must return a structured action.")
    operation = action.get("action")
    if operation in ("ask_clarification", "reply"):
        field = "question" if operation == "ask_clarification" else "message"
        reply = action.get(field)
        if not isinstance(reply, str) or not reply.strip() or len(reply) > 300:
            raise ValueError("The conversation reply is invalid.")
        return sets, reply
    if operation == "add_sets":
        rows = action.get("sets")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 50:
            raise ValueError("Add between 1 and 50 sets at a time.")
        additions = [validate_set(row, uuid4().hex) for row in rows]
        names = ", ".join(dict.fromkeys(row.exercise for row in additions))
        count = len(additions)
        return [*sets, *additions], f"Added {count} {'set' if count == 1 else 'sets'} for {names}."
    if operation in ("update_set", "delete_set"):
        target = next((row for row in sets if row.id == action.get("set_id")), None)
        if target is None:
            raise ValueError("That set is no longer in the current workout.")
        position = 1 + [row.id for row in sets].index(target.id)
        if operation == "delete_set":
            return [row for row in sets if row.id != target.id], f"Removed set {position}."
        changes = action.get("changes")
        fields = {"exercise", "reps", "load", "unit", "set_type", "note"}
        if not isinstance(changes, dict) or not changes or changes.keys() - fields:
            raise ValueError("The set update contains invalid fields.")
        updated = validate_set({**asdict(target), **changes}, target.id)
        return [updated if row.id == target.id else row for row in sets], f"Updated set {position} · {updated.exercise}."
    raise ValueError("The parser returned an unrecognized action.")
