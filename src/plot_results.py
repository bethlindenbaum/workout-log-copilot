"""Render the final evaluation and training figures. AI-assisted with Codex."""
import json
from pathlib import Path

import altair as alt

RESULTS = Path("docs/results")
CONFIGS = {
    "rules": "Rules",
    "zero-shot": "Pretrained zero-shot",
    "few-shot": "Pretrained few-shot",
    "lora-few-shot": "LoRA few-shot",
}
CATEGORIES = {
    "shorthand-different-unit": "Single set or shorthand",
    "bodyweight": "Single set or shorthand",
    "number-words": "Single set or shorthand",
    "reverse-order": "Single set or shorthand",
    "at-sign": "Single set or shorthand",
    "conversational-decimal": "Single set or shorthand",
    "rename": "Edits and follow-ups",
    "correction-reps": "Edits and follow-ups",
    "indexed-edit": "Edits and follow-ups",
    "ambiguous-target": "Edits and follow-ups",
    "two-exercises": "Unusual or invalid inputs",
    "warmup": "Single set or shorthand",
    "missing-unit": "Missing information",
    "missing-load": "Missing information",
    "partial-in-stages": "Missing information",
    "read-only": "Edits and follow-ups",
    "repeat-after-question": "Edits and follow-ups",
    "cancellation": "Missing information",
    "typo": "Unusual or invalid inputs",
    "custom-exercise": "Unusual or invalid inputs",
    "delete": "Edits and follow-ups",
    "out-of-domain": "Unusual or invalid inputs",
    "absolute-load": "Single set or shorthand",
    "negative-load": "Unusual or invalid inputs",
}


def error_chart():
    cases = json.loads(Path("data/evaluation.json").read_text())
    categories = sorted(set(CATEGORIES.values()))
    denominators = {
        category: sum(len(case["turns"]) for case in cases if CATEGORIES[case["id"]] == category)
        for category in categories
    }
    records = []
    for key, label in CONFIGS.items():
        report = json.loads((RESULTS / f"{key}.json").read_text())
        for category in categories:
            failures = sum(CATEGORIES[case["case"]] == category for case in report["failures"])
            records.append({
                "Scenario": f"{category} (n={denominators[category]})",
                "Configuration": label,
                "Turn error rate": failures / denominators[category],
            })
    return alt.Chart(alt.Data(values=records)).mark_bar().encode(
        y=alt.Y("Scenario:N", title=None),
        yOffset=alt.YOffset("Configuration:N", sort=list(CONFIGS.values())),
        x=alt.X("Turn error rate:Q", axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("Configuration:N", sort=list(CONFIGS.values()), legend=alt.Legend(orient="bottom")),
    ).properties(title="Turn errors by scenario family", width=440, height=260)


def training_chart():
    records = []
    for line in (RESULTS / "training.log").read_text().splitlines():
        values = line.split()
        if len(values) < 4 or not values[0].isdigit():
            continue
        if values[1] == "val":
            records.append({"Step": int(values[0]), "Loss": float(values[2]), "Split": "Validation"})
        elif values[2] in ("▼", "▲"):
            records.append({"Step": int(values[0]), "Loss": float(values[1]), "Split": "Training"})
    return alt.Chart(alt.Data(values=records)).mark_line(point=True).encode(
        x=alt.X("Step:Q", axis=alt.Axis(values=[1, 8, 16, 24, 32, 40, 48])),
        y=alt.Y("Loss:Q", title="Token cross-entropy"),
        color=alt.Color("Split:N", legend=alt.Legend(orient="bottom")),
    ).properties(title="LoRA training and validation loss", width=440, height=235)


if __name__ == "__main__":
    error_chart().save(RESULTS / "scenario-errors.svg")
    training_chart().save(RESULTS / "training-loss.svg")
