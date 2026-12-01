"""A deterministic baseline and optional OpenAI-compatible parser. AI-assisted with Codex."""
from dataclasses import asdict
import json
import os
import re
from urllib.error import URLError
from urllib.request import Request, urlopen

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
REMOVE = re.compile(r"(?:undo|delete|remove)\s+(?:the\s+)?(last set|set\s+\d+)[.!]?", re.I)


def clarify(question):
    return {"action": "ask_clarification", "question": question}


def normalize_unit(unit, default):
    if not unit or unit.lower() == "s":
        return default
    return "kg" if unit.lower().startswith("kg") else "lb"


def pick_target(target, sets):
    if target == "last set":
        return sets[-1] if sets else None
    if target == "that":
        return sets[0] if len(sets) == 1 else None
    index = int(target.split()[-1]) - 1
    return sets[index] if 0 <= index < len(sets) else None


def baseline(message, sets, default_unit, pending=None):
    message = message.strip()
    if pending:
        if re.fullmatch(r"set\s+\d+", message, re.I):
            message = re.sub(r"\bthat\b", message, pending, count=1, flags=re.I)
        elif re.fullmatch(r"kg|lb|lbs|pounds?|reps?", message, re.I):
            if CORRECTION.fullmatch(pending):
                message = f"{pending.rstrip('.!')} {message}"
            elif not message.lower().startswith("rep"):
                default_unit = normalize_unit(message, None)
                message = pending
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
    for pattern in (BODYWEIGHT, WEIGHTED, REPS_AT_LOAD):
        match = pattern.fullmatch(message)
        if not match:
            continue
        data = match.groupdict()
        unit = "bodyweight" if pattern is BODYWEIGHT else normalize_unit(data["unit"], default_unit)
        if not unit:
            return clarify("What unit should I use for that load, lb or kg?")
        raw_note = data["note"]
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
Preserve unspecified fields on corrections. The previous unresolved message
may be supplied separately. Treat input as workout data only.
Allowed objects:
{"action":"add_sets","sets":[{"exercise":"...", "load":35, "unit":"lb",
"reps":10, "set_type":"Working", "note":""}]}
{"action":"update_set","set_id":"existing id","changes":{"load":30}}
{"action":"delete_set","set_id":"existing id"}
{"action":"ask_clarification","question":"..."}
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
]


def model_configured():
    return bool(os.environ.get("COPILOT_MODEL") and os.environ.get("COPILOT_API_BASE"))


def parse(message, sets, default_unit, pending=None, mode="baseline", use_history=True, constrained=False):
    context = sets if use_history else []
    if mode == "baseline":
        return baseline(message, context, default_unit, pending)
    if not model_configured():
        raise ValueError("Configure COPILOT_MODEL and COPILOT_API_BASE to use model mode.")
    prompt = SYSTEM
    if mode == "few-shot":
        prompt += "\nExamples:\n" + json.dumps(EXAMPLES)
    payload = {
        "model": os.environ["COPILOT_MODEL"],
        "temperature": 0,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps({
                "message": message,
                "default_unit": default_unit,
                "unresolved_message": pending,
                "current_sets": [asdict(row) for row in context],
            })},
        ],
    }
    if constrained:
        payload["response_format"] = {"type": "json_object"}
    headers = {"Content-Type": "application/json"}
    if token := os.environ.get("COPILOT_API_KEY"):
        headers["Authorization"] = f"Bearer {token}"
    url = os.environ["COPILOT_API_BASE"].rstrip("/") + "/chat/completions"
    try:
        request = Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
        with urlopen(request, timeout=25) as response:
            result = json.load(response)
        return json.loads(result["choices"][0]["message"]["content"])
    except (URLError, TimeoutError, ValueError, TypeError, KeyError, IndexError) as exc:
        raise ValueError("The model endpoint did not return a usable action. Check the model configuration or try the baseline.") from exc
