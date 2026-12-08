"""Streamlit UI for logging and reviewing workouts. AI-assisted with OpenAI Codex."""
from datetime import date, timedelta
import csv
import io
import os
import sqlite3

import altair as alt
import streamlit as st

from src.parser import model_configured
from src.service import conversational_reply, log_turn
from src.storage import load_workouts, progression, save_workout
from src.workout import SET_TYPES, UNITS, WorkoutSet, apply_action

st.set_page_config(page_title="Workout Log Copilot", page_icon="🏋", layout="wide")
state = st.session_state
for key, value in {"sets": [], "messages": [], "pending": None, "undo": None}.items():
    if key not in state:
        state[key] = value


DEMO_MODE = os.environ.get("WORKOUT_DEMO_MODE") == "1"
if DEMO_MODE and "demo_workouts" not in state:
    state.demo_workouts = [
        (index, (date.today() - timedelta(days=days_ago)).isoformat(), [
            WorkoutSet(f"demo-{index}", "Dumbbell bench press", reps, load, "lb", "Working", ""),
        ])
        for index, days_ago, reps, load in ((1, 14, 10, 30), (2, 7, 8, 35))
    ]


def remember(updated):
    if updated != state.sets:
        state.undo = state.sets
        state.sets = updated


def manual_change(action):
    try:
        updated, confirmation = apply_action(state.sets, action)
        remember(updated)
        state.pending = None
        state.notice = confirmation
        st.rerun()
    except (ValueError, TypeError) as exc:
        st.error(str(exc))


def table(sets):
    return [
        {
            "Set": index,
            "Exercise": row.exercise,
            "Load": row.load if row.unit != "bodyweight" else "BW",
            "Unit": row.unit,
            "Reps": row.reps,
            "Type": row.set_type,
            "Note": row.note,
        }
        for index, row in enumerate(sets, 1)
    ]


def workout_table(sets):
    records = table(sets)
    for record in records:
        record["Load"] = str(record["Load"])
    st.dataframe(records, hide_index=True, width="stretch")


def csv_data(sets):
    rows = table(sets)
    result = io.StringIO()
    writer = csv.DictWriter(result, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        for field in ("Exercise", "Note"):
            if row[field].lstrip().startswith(("=", "+", "-", "@")):
                row[field] = "'" + row[field]
        writer.writerow(row)
    return result.getvalue()


def edit_sets(default_unit):
    with st.expander("Add or edit a set"):
        positions = {row.id: f"Set {index} · {row.exercise}" for index, row in enumerate(state.sets, 1)}
        selection = st.selectbox(
            "Set", [None, *positions],
            format_func=lambda key: positions[key] if key else "Add a new set",
        )
        row = next((item for item in state.sets if item.id == selection), None)
        with st.form(f"set_editor_{selection}_{hash(row)}"):
            exercise = st.text_input("Exercise", row.exercise if row else "", max_chars=80)
            cols = st.columns(3)
            load = cols[0].number_input("Load", min_value=0.0, max_value=100000.0, value=row.load if row else 0.0)
            unit = cols[1].selectbox("Unit", UNITS, index=UNITS.index(row.unit if row else default_unit or "lb"))
            reps = cols[2].number_input("Reps", min_value=1, max_value=1000, value=row.reps if row else 10)
            set_type = st.selectbox("Set type", SET_TYPES, index=SET_TYPES.index(row.set_type) if row else 0)
            note = st.text_input("Note", row.note if row else "", max_chars=300)
            save = st.form_submit_button("Apply edit" if row else "Add set")
            remove = row is not None and st.form_submit_button("Remove set")
        values = dict(exercise=exercise, load=load, unit=unit, reps=reps, set_type=set_type, note=note)
        if save:
            manual_change(
                {"action": "update_set", "set_id": row.id, "changes": values}
                if row else {"action": "add_sets", "sets": [values]}
            )
        if remove:
            manual_change({"action": "delete_set", "set_id": row.id})


def log_view():
    conversation, workout = st.columns([0.95, 1.15], gap="large")
    with workout:
        st.subheader("Current workout")
        performed_on = st.date_input("Workout date", value=date.today())
        default_unit = st.selectbox("Default load unit", ["lb", "kg", None], format_func=lambda value: value or "Ask me")
        st.caption("Dumbbell loads are recorded per dumbbell.")
    with conversation:
        st.subheader("Copilot")
        mode = "baseline"
        if model_configured():
            mode = st.selectbox("Parser", ["few-shot", "zero-shot", "baseline"],
                                format_func=lambda value: {"few-shot": "Language model · few-shot", "zero-shot": "Language model · zero-shot", "baseline": "Rules baseline"}[value])
        else:
            st.caption("Rules baseline is active. See SETUP.md to connect a language model.")
        with st.container(height=335):
            if not state.messages:
                st.markdown("Try **DB bench 35s x 10/9/8, last set hard**. Then type **Actually the last set was 30s**.")
            for role, message in state.messages:
                with st.chat_message(role):
                    st.text(message)
        if message := st.chat_input("Describe your sets or make a correction", max_chars=1000):
            state.messages.append(("user", message))
            try:
                before = state.sets
                recent_chat = state.messages[-7:-1]
                with st.spinner("Working on it…"):
                    updated, response, pending = log_turn(
                        message, before, default_unit, state.pending,
                        mode=mode, recent_chat=recent_chat,
                    )
                    remember(updated)
                    state.pending = pending
                    if mode != "baseline" and updated != before:
                        response = conversational_reply(message, before, updated, response, recent_chat)
            except ValueError as exc:
                response = str(exc)
            state.messages.append(("assistant", response))
            st.rerun()
    with workout:
        if notice := state.pop("notice", None):
            st.success(notice)
        if state.sets:
            workout_table(state.sets)
        else:
            st.caption("Your logged sets will appear here.")
        actions = st.columns(3)
        if actions[0].button("Save workout", type="primary", disabled=not state.sets):
            try:
                if DEMO_MODE:
                    state.demo_workouts.append((
                        len(state.demo_workouts) + 1, performed_on.isoformat(), state.sets,
                    ))
                else:
                    save_workout(performed_on, state.sets)
            except (OSError, sqlite3.Error):
                st.error("The workout could not be saved. Your draft is still here.")
            else:
                state.sets = []
                state.messages = []
                state.pending = None
                state.undo = None
                state.notice = "Workout saved. See it in Progress."
                st.rerun()
        if actions[1].button("Undo change", disabled=state.undo is None):
            state.sets, state.undo = state.undo, None
            state.pending = None
            state.notice = "Last change undone."
            st.rerun()
        if state.sets:
            actions[2].download_button("Export CSV", csv_data(state.sets), "workout.csv", "text/csv")
        edit_sets(default_unit)


def progress_view():
    st.subheader("Exercise progression")
    try:
        workouts = (
            sorted(state.demo_workouts, key=lambda entry: (entry[1], entry[0]))
            if DEMO_MODE else load_workouts()
        )
    except (OSError, sqlite3.Error):
        st.error("Workout history could not be loaded.")
        return
    if not workouts:
        st.caption("Save a workout to start tracking progression.")
        return
    exercises = {row.exercise_id: row.exercise for _, _, sets in workouts for row in sets}
    exercise_id = st.selectbox("Exercise", sorted(exercises), format_func=exercises.get)
    unit = st.radio("Chart units", UNITS, horizontal=True, format_func=lambda value: "Bodyweight reps" if value == "bodyweight" else value)
    points = progression(workouts, exercise_id, unit)
    if points:
        for index, point in enumerate(points):
            point["Sequence"] = index
        metric = "Reps" if unit == "bodyweight" else "Load"
        title = "Reps" if metric == "Reps" else f"Load ({unit})"
        tooltip = ["Date:T", "Session:Q", "Reps:Q"]
        if metric == "Load":
            tooltip.append(alt.Tooltip("Load:Q", title=title))
        chart_colors = st.get_option("theme.chartCategoricalColors")
        chart = alt.Chart(alt.Data(values=points)).mark_line(
            color=chart_colors[0] if chart_colors else alt.Undefined, point=True, strokeWidth=3,
        ).encode(
            x=alt.X("Date:T", title="Workout date", axis=alt.Axis(format="%b %d")),
            y=alt.Y(f"{metric}:Q", title=title, scale=alt.Scale(zero=False)),
            order="Sequence:Q",
            tooltip=tooltip,
        ).properties(height=260)
        st.altair_chart(chart, width="stretch")
        st.caption("Best working set per workout. Hover to see the set’s reps.")
    else:
        st.caption("No working sets for this exercise in the selected chart mode.")
    matching = [entry for entry in reversed(workouts) if any(row.exercise_id == exercise_id for row in entry[2])]
    names = {workout_id: performed_on for workout_id, performed_on, _ in matching}
    chosen = st.selectbox("Past workout", list(names), format_func=lambda key: f"{names[key]} · Session {key}")
    rows = next(sets for workout_id, _, sets in matching if workout_id == chosen)
    workout_table(rows)
    st.download_button("Export workout CSV", csv_data(rows), f"workout-{names[chosen]}.csv", "text/csv")


st.title("Workout Log Copilot")
if DEMO_MODE:
    st.caption("Demo workout history starts with sample sets. New workouts are saved for this browser session.")
log, progress = st.tabs(["Log workout", "Progress"])
with log:
    log_view()
with progress:
    progress_view()
