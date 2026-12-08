# Application and Evaluation

The UI calls `log_turn` in `src/service.py` with the message, active sets, unit preference, unresolved context, and up to six previous chat messages. The parser sends those turns in a role-labeled `recent_chat` field in the JSON request alongside `current_sets`. `src/parser.py` returns a proposed add, update, delete, clarification, or conversational reply action. `src/workout.py` validates that action and returns a new draft. Updates target stable set IDs and preserve unspecified fields. Manual edits use the same validator. Saved sessions move into SQLite through `src/storage.py`. In model mode the UI asks for a short, plain-text reply after a change succeeds, using the validated before-and-after values. It falls back to the app’s confirmation if that generation step fails.

The Progress tab groups exercises by their normalized names, excludes warm-ups from the progression series, and converts loaded lifts before finding the heaviest working set. Bodyweight sessions chart the highest rep count. Rep counts remain visible for weighted sets so the same load can be interpreted in context.

## Run an experiment

Use the same annotated file for comparisons. The output lists errors by case and message.

```sh
python -m src.evaluate --data data/smoke.json --output outputs/baseline.json
python -m src.evaluate --data data/smoke.json --mode zero-shot --output outputs/zero-shot.json
python -m src.evaluate --data data/smoke.json --mode few-shot --output outputs/few-shot.json
```

Configure the model endpoint before running the last two commands. For an ablation, hold the checkpoint and evaluation cases fixed and run all four combinations of history on or off (`--no-history`) and JSON object mode on or off (`--json-mode`). Validate on a development split before reporting results on a held-out split. Test ambiguity detection separately with enough clarification cases to report precision and recall.
