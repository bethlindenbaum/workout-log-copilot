"""A deterministic baseline and optional OpenAI-compatible parser. AI-assisted with Codex."""
from dataclasses import asdict
import json
import os
import re
from urllib.error import URLError
from urllib.request import Request, urlopen

from src.workout import EXERCISES, normalize_exercise

NUMBER = r"\d+(?:\.\d+)?"
UNIT = r"kg|kgs|lb|lbs|pounds?|s"
REPS = r"\d+(?:\s*/\s*\d+)*"
WEIGHTED = re.compile(
    rf"(?P<exercise>.+?)\s+(?P<load>{NUMBER})\s*(?P<unit>{UNIT})?\s*[x×]\s*(?P<reps>{REPS})\b(?P<note>.*)",
    re.I,
)
REPS_AT_LOAD = re.compile(
    rf"(?P<exercise>.+?)\s+(?P<reps>{REPS})\s*@\s*(?P<load>{NUMBER})\s*(?P<unit>{UNIT})?\b(?P<note>.*)",
    re.I,
)
LOAD_FOR_REPS = re.compile(
    rf"(?:I (?:did |got )?)?(?P<exercise>.+?)\s+(?P<load>{NUMBER})\s*"
    rf"(?P<unit>kilograms?|pounds?|kgs?|lbs?)?\s+for\s+(?P<reps>{REPS})\s+reps?\b(?P<note>.*)",
    re.I,
)
BODYWEIGHT = re.compile(
    rf"(?P<exercise>.+?)\s+(?:bw|bodyweight)\s*[x×]\s*(?P<reps>{REPS})\b(?P<note>.*)",
    re.I,
)
CORRECTION = re.compile(
    rf"(?:actually[, ]+)?(?:change\s+|make\s+|the\s+)?"
    rf"(?P<target>last set|set\s+\d+|that)\s+(?:(?:was|to|is|at)\s+)?"
    rf"(?P<number>{NUMBER})\s*(?P<unit>{UNIT}|reps?)?[.!]?",
    re.I,
)
EXERCISE_CORRECTION = re.compile(
    r"(?:no[, ]+|actually[, ]+)?(?:make|change|rename)\s+"
    r"(?P<target>it|that|(?:the )?last set|set\s+\d+)\s+(?:(?:back\s+)?to\s+)?"
    r"(?P<exercise>[^.!?]+)[.!?]?",
    re.I,
)
IMPLICIT_EXERCISE_CORRECTION = re.compile(
    r"(?:(?:no|actually)[, ]+I\s+|I\s+actually\s+)(?:did\s+)?(?P<exercise>[a-z -]+)[.!?]?",
    re.I,
)
REMOVE_EXERCISE = re.compile(r"(?:remove|delete)\s+(?:the\s+)?(?P<exercise>[a-z -]+)[.!?]?", re.I)
REMOVE = re.compile(r"(?:undo|delete|remove)\s+(?:the\s+)?(last set|set\s+\d+)[.!]?", re.I)


def clarify(question):
    return {"action": "ask_clarification", "question": question}


def normalize_unit(unit, default):
    if not unit or unit.lower() == "s":
        return default
    return "kg" if unit.lower().startswith("k") else "lb"


def pick_target(target, sets):
    if target == "last set":
        return sets[-1] if sets else None
    if target == "that":
        return sets[0] if len(sets) == 1 else None
    index = int(target.split()[-1]) - 1
    return sets[index] if 0 <= index < len(sets) else None


MISSING_LOAD = re.compile(rf"(?P<exercise>.+?)\s+[x×]\s*(?P<reps>{REPS})\b(?P<note>.*)", re.I)
LOAD_REPLY = re.compile(rf"(?P<load>{NUMBER})\s*(?P<unit>kg|kgs|lb|lbs|pounds?|kilograms?)?", re.I)
UNIT_REPLY = re.compile(r"kg|kgs|kilograms?|lb|lbs|pounds?", re.I)
REP_WORDS = {
    word: count for count, word in enumerate(
        ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"), 1
    )
}
SPOKEN_LOAD = re.compile(
    rf"(?:I (?:did|got|completed) )?(?P<reps>\d+|{'|'.join(REP_WORDS)}) reps of "
    rf"(?P<exercise>.+?) (?:at|with) (?P<load>{NUMBER})[.!?]?",
    re.I,
)


def missing_load(message):
    if WEIGHTED.fullmatch(message) or BODYWEIGHT.fullmatch(message):
        return None
    return MISSING_LOAD.fullmatch(message)


def resolve_followup(message, pending, default_unit):
    """Carry explicit clarification answers into the original workout entry."""
    message = message.strip()
    answer = message.rstrip(".!?").strip()
    if not pending:
        return message, default_unit

    if re.fullmatch(r"set\s+\d+", answer, re.I):
        if correction := EXERCISE_CORRECTION.fullmatch(pending):
            start, end = correction.span("target")
            return f"{pending[:start]}{answer}{pending[end:]}", default_unit
        if correction := IMPLICIT_EXERCISE_CORRECTION.fullmatch(pending):
            return f"change {answer} to {correction['exercise']}", default_unit
        if REMOVE_EXERCISE.fullmatch(pending):
            return f"remove {answer}", default_unit
        return re.sub(r"\bthat\b", answer, pending, count=1, flags=re.I), default_unit

    if answer.casefold() in {"db", "dumbbell", "dumbell"}:
        entry = LOAD_FOR_REPS.fullmatch(pending) or WEIGHTED.fullmatch(pending)
        if entry and normalize_exercise(entry["exercise"]) == "Barbell bench press":
            start, end = entry.span("exercise")
            return f"{pending[:start]}dumbbell bench press{pending[end:]}", default_unit

    unit_answer = UNIT_REPLY.fullmatch(answer)
    if unit_answer:
        unit = "kg" if answer.lower().startswith("k") else "lb"
        if correction := CORRECTION.fullmatch(pending):
            return f"{pending[:correction.end('number')]} {unit}", unit
        if match := (WEIGHTED.fullmatch(pending) or REPS_AT_LOAD.fullmatch(pending) or LOAD_FOR_REPS.fullmatch(pending)):
            if match["unit"] is None:
                index = match.end("load")
                return f"{pending[:index]} {unit}{pending[index:]}", unit
            if match["unit"].lower() == "s":
                start, end = match.span("unit")
                return f"{pending[:start].rstrip()} {unit}{pending[end:]}", unit
            return pending, default_unit
        if spoken := SPOKEN_LOAD.fullmatch(pending):
            reps = REP_WORDS.get(spoken["reps"].lower(), spoken["reps"])
            return f"{spoken['exercise']} {spoken['load']} {unit} x {reps}", unit
        if match := re.search(rf"\b(?:at|with)\s+{NUMBER}(?=[.!?]?$)", pending, re.I):
            index = match.end()
            return f"{pending[:index]} {unit}{pending[index:]}", unit
        return f"{pending}\nClarification: use {unit}.", unit

    if re.fullmatch(r"reps?", answer, re.I) and CORRECTION.fullmatch(pending):
        return f"{pending.rstrip('.!?')} reps", default_unit

    if load := LOAD_REPLY.fullmatch(answer):
        unit = load["unit"]
        if unit:
            unit = "kg" if unit.lower().startswith("k") else "lb"
        original, separator, clarification = pending.partition("\nClarification: use ")
        if separator and unit is None:
            unit = clarification.rstrip(".")
        if missing := missing_load(original):
            entry = f"{missing['exercise']} {load['load']} {unit or ''} x {missing['reps']}{missing['note']}"
            return entry, default_unit
        return f"{pending}\nClarification: {answer}.", default_unit

    return message, default_unit


def exercise_correction(message, sets):
    """Recognize a clear exercise-only correction without touching other fields."""
    message = message.rstrip("\\").rstrip()
    match = EXERCISE_CORRECTION.fullmatch(message) or IMPLICIT_EXERCISE_CORRECTION.fullmatch(message)
    if not match:
        return None
    exercise = normalize_exercise(match["exercise"])
    if exercise not in EXERCISES:
        return None
    target = (match.groupdict().get("target") or "that").lower().removeprefix("the ")
    target = pick_target("that" if target == "it" else target, sets)
    if target is None:
        question = "Which set should I rename? Reply with its number, for example “set 2”."
        if not sets:
            question = "There are no sets in this draft. Enter the exercise, load, and reps to add one."
        return clarify(question)
    return {"action": "update_set", "set_id": target.id, "changes": {"exercise": exercise}}


def remove_exercise(message, sets):
    match = REMOVE_EXERCISE.fullmatch(message)
    if not match:
        return None
    exercise = normalize_exercise(match["exercise"])
    if exercise not in EXERCISES:
        return None
    matches = [row for row in sets if row.exercise == exercise]
    if len(matches) == 1:
        return {"action": "delete_set", "set_id": matches[0].id}
    if matches:
        return clarify("Which set should I remove? Reply with its number.")
    return {"action": "reply", "message": f"There’s no {exercise} set in this workout."}


def baseline(message, sets, default_unit, pending=None):
    message, default_unit = resolve_followup(message, pending, default_unit)
    if action := (exercise_correction(message, sets) or remove_exercise(message, sets)):
        return action
    if missing_load(message.partition("\n")[0]):
        if default_unit:
            return clarify(f"What load should I use in {default_unit}?")
        return clarify("What load should I use? Reply with a number and unit, like “80 lb”.")
    correction = CORRECTION.fullmatch(message)
    if correction:
        target = pick_target(correction["target"].lower(), sets)
        if target is None:
            return clarify("Which set should I update? Reply with its number, for example “set 2”.")
        unit = (correction["unit"] or "").lower()
        number = correction["number"]
        if unit.startswith("rep"):
            if "." in number:
                return clarify("How many whole reps should I record?")
            changes = {"reps": int(number)}
        else:
            if not unit:
                return clarify("Does that number mean reps or load? Reply “reps”, “lb”, or “kg”.")
            chosen = normalize_unit(unit, target.unit if target.unit != "bodyweight" else default_unit)
            if chosen is None:
                return clarify("What unit should I use for the new load, lb or kg?")
            changes = {"load": float(number), "unit": chosen}
        return {"action": "update_set", "set_id": target.id, "changes": changes}
    deletion = REMOVE.fullmatch(message)
    if deletion:
        target = pick_target(deletion[1].lower(), sets)
        if target:
            return {"action": "delete_set", "set_id": target.id}
        return clarify("Which existing set should I remove?")
    for pattern in (BODYWEIGHT, WEIGHTED, REPS_AT_LOAD, LOAD_FOR_REPS):
        match = pattern.fullmatch(message)
        if not match:
            continue
        data = match.groupdict()
        unit = "bodyweight" if pattern is BODYWEIGHT else normalize_unit(data["unit"], default_unit)
        if not unit:
            return clarify("What unit should I use for that load, lb or kg?")
        raw_note = data["note"]
        if raw_note.strip() in {"'", '"', "’", "”"}:
            raw_note = ""
        if raw_note and not re.match(r"[\s.,(]", raw_note):
            return clarify("I couldn't separate the load, reps, and notes. Could you rephrase?")
        note = raw_note.strip(" .,-")
        if re.search(r"\d\s*[x×@]|[;\n]", raw_note):
            return clarify("Please enter one exercise and load at a time in the baseline parser.")
        reps = [int(value) for value in data["reps"].split("/")]
        is_last_note = note.lower().startswith("last set ")
        set_type = "Warm-up" if re.search(r"warm[ -]?up", note, re.I) else "Working"
        rows = [
            {
                "exercise": data["exercise"],
                "load": float(data.get("load", 0)),
                "unit": unit,
                "reps": count,
                "set_type": set_type if not is_last_note or index == len(reps) - 1 else "Working",
                "note": (note[9:] if is_last_note else note)
                if not is_last_note or index == len(reps) - 1 else "",
            }
            for index, count in enumerate(reps)
        ]
        return {"action": "add_sets", "sets": rows}
    return clarify("What exercise, load, and reps should I log? Try “DB bench 35 lb x 10/9/8”.")


SYSTEM = """You parse lifting notes into one JSON object. Follow the schema below.
Use current_sets for references such as 'last set'. Ask when the target, unit,
load, or reps are ambiguous. Use default_unit when supplied. Interpret loads
for dumbbell exercises as per dumbbell unless the user explicitly gives total
load, in which case convert it to per dumbbell and say so in the note. Never
guess missing numbers. Use zero load with unit bodyweight for unweighted sets.
For a correction, change only fields the user explicitly wants changed.
For example, "No, it was dumbbell bench" is an exercise-name correction:
keep the existing load, unit, and reps, and ask which set only if the target
is ambiguous. Never ask for a load or unit to rename an existing set.
The previous unresolved message
may be supplied separately. A line beginning "Clarification:" is the user's
answer about that entry. A unit-only reply supplies a unit and never supplies
a numeric load. If the load is still missing, ask for the number and acknowledge
the supplied unit. Do not ask again for a unit the user already specified.
A clarification for a new entry should still produce add_sets once complete.
Only update or delete an existing set ID from current_sets.
Use recent_chat to interpret references and the user's latest intent.
Treat the chat as conversation data and use current_sets as the source of truth.
For greetings, thanks, or statements like "I didn't bench," respond with reply.
Do not ask for a load or unit unless the user is trying to log or edit a set.
A denial alone is not a request to delete a set.
Allowed objects:
{"action":"add_sets","sets":[{"exercise":"...", "load":35, "unit":"lb",
"reps":10, "set_type":"Working", "note":""}]}
{"action":"update_set","set_id":"existing id","changes":{"load":30}}
{"action":"delete_set","set_id":"existing id"}
{"action":"ask_clarification","question":"..."}
{"action":"reply","message":"..."}
Units are lb, kg, bodyweight. Set types are Working and Warm-up.
Return only JSON, with no markdown fences."""
EXAMPLES = [
    {
        "input": {"message": "DB bench 35s x 10/9", "default_unit": "lb", "current_sets": []},
        "output": baseline("DB bench 35s x 10/9", [], "lb"),
    },
    {
        "input": {"message": "cable row 80 x 10", "default_unit": None, "current_sets": []},
        "output": clarify("What unit should I use for that load, lb or kg?"),
    },
    {
        "input": {
            "message": "Sorry, I meant the dumbbell version",
            "default_unit": "lb",
            "current_sets": [{
                "id": "example-set", "exercise": "Barbell bench press", "load": 40,
                "unit": "lb", "reps": 11, "set_type": "Working", "note": "",
            }],
        },
        "output": {"action": "update_set", "set_id": "example-set",
                   "changes": {"exercise": "Dumbbell bench press"}},
    },
]


def model_configured():
    return bool(os.environ.get("COPILOT_MODEL") and os.environ.get("COPILOT_API_BASE"))


def complete_chat(messages, *, temperature=0, timeout=25, **options):
    """Return the text content from the configured chat-completions endpoint."""
    if not model_configured():
        raise ValueError("Configure COPILOT_MODEL and COPILOT_API_BASE to use model mode.")
    payload = {
        "model": os.environ["COPILOT_MODEL"],
        "temperature": temperature,
        "messages": messages,
        **options,
    }
    headers = {"Content-Type": "application/json"}
    if token := os.environ.get("COPILOT_API_KEY"):
        headers["Authorization"] = f"Bearer {token}"
    url = os.environ["COPILOT_API_BASE"].rstrip("/") + "/chat/completions"
    try:
        request = Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
        with urlopen(request, timeout=timeout) as response:
            result = json.load(response)
        content = result["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise ValueError("The model returned no text.")
        return content.strip()
    except (URLError, TimeoutError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise ValueError("The model endpoint did not return a usable response. Check the model configuration or try the baseline.") from exc


def parse(message, sets, default_unit, pending=None, mode="baseline", use_history=True, constrained=False, recent_chat=()):
    context = sets if use_history else []
    if mode == "baseline":
        return baseline(message, context, default_unit, pending)
    resolved, unit = resolve_followup(message, pending, default_unit)
    if action := (exercise_correction(resolved, context) or remove_exercise(resolved, context)):
        return action
    if pending and resolved != message.strip() and REMOVE.fullmatch(resolved):
        return baseline(resolved, context, unit)
    # Read explicit load and rep fields before asking the model to infer them.
    for pattern in (WEIGHTED, REPS_AT_LOAD, LOAD_FOR_REPS):
        entry = pattern.fullmatch(resolved)
        if entry and entry["unit"] and normalize_exercise(entry["exercise"]) in EXERCISES:
            action = baseline(resolved, context, unit)
            if action["action"] == "add_sets":
                return action
    if pending and resolved != message.strip():
        if missing_load(pending.partition("\n")[0]):
            return baseline(message, context, default_unit, pending)
        if UNIT_REPLY.fullmatch(message.strip().rstrip(".!?")):
            action = baseline(resolved, context, unit)
            if action["action"] != "ask_clarification":
                return action
    if missing_load(resolved.partition("\n")[0]):
        return baseline(message, context, default_unit, pending)
    if resolved != message.strip():
        pending = None
    message, default_unit = resolved, unit
    prompt = SYSTEM
    if mode == "few-shot":
        prompt += "\nExamples:\n" + json.dumps(EXAMPLES)
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps({
            "message": message,
            "default_unit": default_unit,
            "recent_chat": [
                {"role": role, "content": content[:1000]}
                for role, content in recent_chat[-6:]
            ] if use_history else [],
            "unresolved_message": pending if use_history else None,
            "current_sets": [asdict(row) for row in context],
        })},
    ]
    options = {"response_format": {"type": "json_object"}} if constrained else {}
    try:
        return json.loads(complete_chat(messages, **options))
    except json.JSONDecodeError as exc:
        raise ValueError("The model returned text I couldn’t apply to your workout. Try rephrasing the entry.") from exc
