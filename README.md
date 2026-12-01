# Workout Log Copilot

A browser app that turns shorthand lifting notes into editable sets and charts exercise progression across saved workouts.

## What it Does

Enter a note like `DB bench 35s x 10/9/8, last set hard`, then correct it in chat or with the set editor. The app asks for clarification when it cannot resolve a unit or a correction target. Save dated workouts and use the Progress tab to compare each exercise’s heaviest working set across sessions, with rep counts attached to each point. The app starts with a deterministic parser and can connect to a language model for zero-shot or few-shot parsing.

## Quick Start

From the repository root, with Python 3.11 or newer:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run src/app.py --server.address 127.0.0.1
```

See [SETUP.md](SETUP.md) for language-model configuration, storage, and a demo walkthrough.

## Video Links

- Project demo — pending recording.
- Technical walkthrough — pending recording.

## Evaluation

Run `python -m src.evaluate` to replay the development fixtures against the same logging service used in the app. The runner reports exact turn accuracy, field accuracy, clarification-decision accuracy, median latency, and per-turn failures. The fixture results check implementation behavior. A larger held-out dataset and model comparison are pending.

See [data/README.md](data/README.md) for the annotation format and [docs/architecture.md](docs/architecture.md) for the system design and experiment commands.
