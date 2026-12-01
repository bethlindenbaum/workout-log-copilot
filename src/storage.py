"""SQLite persistence and progression aggregation. AI-assisted with OpenAI Codex."""
from contextlib import closing
from dataclasses import asdict
from datetime import date
import json
import os
from pathlib import Path
import sqlite3

from src.workout import WorkoutSet


def connect():
    path = Path(os.environ.get("WORKOUT_DB", "runtime/workouts.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS workouts (
            id INTEGER PRIMARY KEY,
            performed_on TEXT NOT NULL,
            sets_json TEXT NOT NULL
        )
    """)
    return connection


def save_workout(performed_on, sets):
    if not isinstance(performed_on, date) or not sets:
        raise ValueError("A dated workout must contain at least one set.")
    payload = json.dumps([asdict(row) for row in sets])
    with closing(connect()) as connection, connection:
        connection.execute(
            "INSERT INTO workouts (performed_on, sets_json) VALUES (?, ?)",
            (performed_on.isoformat(), payload),
        )


def load_workouts():
    with closing(connect()) as connection:
        records = connection.execute(
            "SELECT id, performed_on, sets_json FROM workouts ORDER BY performed_on, id"
        ).fetchall()
    return [
        (workout_id, performed_on, [WorkoutSet(**row) for row in json.loads(payload)])
        for workout_id, performed_on, payload in records
    ]


def progression(workouts, exercise_id, display_unit):
    """Return the best working set per session, converting loads before ranking."""
    results = []
    for workout_id, performed_on, sets in workouts:
        candidates = []
        for row in sets:
            if row.exercise_id != exercise_id or row.set_type != "Working":
                continue
            if (row.unit == "bodyweight") != (display_unit == "bodyweight"):
                continue
            load = row.load
            if row.unit != display_unit:
                load = load * 0.45359237 if display_unit == "kg" else load / 0.45359237
            candidates.append((load, row.reps))
        if candidates:
            load, reps = max(candidates)
            results.append({
                "Date": performed_on,
                "Session": workout_id,
                "Load": round(load, 2),
                "Reps": reps,
            })
    return results
