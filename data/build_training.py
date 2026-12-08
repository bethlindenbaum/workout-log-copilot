"""Create the fixed synthetic train and validation dialogue actions. AI-assisted with Codex."""
import json
from pathlib import Path

from src.parser import SYSTEM


def row(exercise, load, reps, unit="lb"):
    return dict(exercise=exercise, load=load, unit=unit, reps=reps, set_type="Working", note="")


def example(message, output, *, unit="lb", sets=(), pending=None, chat=()):
    context = dict(message=message, default_unit=unit, recent_chat=list(chat),
                   unresolved_message=pending, current_sets=list(sets))
    return {"messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": json.dumps(context)},
        {"role": "assistant", "content": json.dumps(output)},
    ]}


def add(message, *rows, **context):
    return example(message, {"action": "add_sets", "sets": list(rows)}, **context)


def edit(message, original, **changes):
    original = {"id": "training-set-1", **original}
    return example(message, {"action": "update_set", "set_id": original["id"], "changes": changes},
                   sets=[original])


def ask(message, question, **context):
    return example(message, {"action": "ask_clarification", "question": question}, **context)


def reply(message, response):
    return example(message, {"action": "reply", "message": response})


def main():
    b = row("Barbell bench press", 95, 6)
    d = row("Dumbbell shoulder press", 25, 9)
    t = row("Triceps pushdown", 32, 13)
    train = [
        add("I pressed a pair of 25s overhead for nine", d),
        add("nine dumbbell shoulder press reps with a 25 in each hand", d),
        add("Shoulder press with two 25 lb dumbbells, got 9", d),
        add("I got thirteen on tricep pushdowns with the stack at 32 pounds", t),
        add("on the cable I did 13 pushdowns at 32", t),
        add("32 lbs on the triceps pushdown for thirteen reps", t),
        add("Six clean reps under 95 pounds on the flat barbell bench", b),
        add("I had 95 on the bar and benched it six times", b),
        add("barbell bench, six at ninety-five pounds", b),
        add("curling two 15 lb dumbbells I did eight and then seven reps",
            row("Biceps curl", 15, 8), row("Biceps curl", 15, 7)),
        add("I did eleven reps with 22 kilograms on lateral raises",
            row("Lateral raise", 22, 11, "kg")),
        add("Got a dozen with 55 lb on the seated cable row", row("Cable row", 55, 12)),
        add("four dips with just my body weight", row("Dip", 0, 4, "bodyweight")),
        add("upright row for 8 using 22.5 pounds", row("Upright row", 22.5, 8)),
        add("I did seven on the pulldown with 38 kg and nine barbell rows with 42 kg",
            row("Lat pulldown", 38, 7, "kg"), row("Barbell row", 42, 9, "kg")),
        add("finished 6 front squats at 70 kg, then 4 more at the same weight",
            row("Front squat", 70, 6, "kg"), row("Front squat", 70, 4, "kg")),
        edit("Actually that was eight reps", b, reps=8),
        edit("Make the weight 100 instead", b, load=100),
        edit("I miscounted one extra rep, it should say five", b, reps=5),
        edit("The press was on an incline with dumbbells", b, exercise="Incline dumbbell press"),
        edit("Keep the load but change the lift to overhead press", d, exercise="Overhead press"),
        edit("I forgot to mention this one was a warm-up", d, set_type="Warm-up"),
        edit("swap pounds for kilograms on that entry", t, unit="kg"),
        edit("The cable exercise was actually a seated row", t, exercise="Cable row"),
        ask("I worked the leg curl machine", "What weight and how many reps did you use?"),
        ask("six calf raises with 27", "Was that 27 lb or kg?", unit=None),
        ask("70 pounds on the barbell row", "How many reps did you do?"),
        ask("I repped 85 pounds five times", "Which exercise was that?"),
        ask("I did a few deadlifts with 65 kg", "How many reps did you do?"),
        add("lb", row("Calf raise", 27, 6), unit="lb",
            pending="six calf raises with 27",
            chat=[{"role": "assistant", "content": "Was that 27 lb or kg?"}]),
        add("eight", row("Barbell row", 70, 8), pending="70 pounds on the barbell row",
            chat=[{"role": "assistant", "content": "How many reps did you do?"}]),
        add("overhead press", row("Overhead press", 85, 5), pending="I repped 85 pounds five times",
            chat=[{"role": "assistant", "content": "Which exercise was that?"}]),
        reply("How do I see the entries from my last workout?", "Open Progress to see saved sessions."),
        reply("Hey there!", "Hi! Tell me what you lifted and I’ll help log it."),
        reply("How should I describe the weight for dumbbell curls?", "Give the weight per dumbbell."),
        reply("That looks right, thanks!", "You’re welcome."),
    ]
    valid = [
        add("My hamstring curls were fourteen reps at 21 kilos.", row("Leg curl", 21, 14, "kg")),
        add("I put 50 pounds on the bar for five overhead presses.", row("Overhead press", 50, 5)),
        edit("It was eleven reps, I checked my notes.", row("Calf raise", 70, 10), reps=11),
        edit("That was a back squat instead.", row("Front squat", 70, 5, "kg"), exercise="Back squat"),
        ask("I did lateral raises with 18", "Was that 18 lb or kg?", unit=None),
        ask("using a 40 lb bar for skull crushers", "How many reps?"),
        reply("Can I export the set list?", "Yes. Use Export CSV."),
        add("five", row("Deadlift", 75, 5, "kg"), pending="deadlift with a 75 kilogram bar",
            chat=[{"role":"assistant", "content":"How many reps?"}]),
    ]
    for name, rows in (("train", train), ("valid", valid)):
        path = Path(__file__).resolve().parent / f"{name}.jsonl"
        path.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
