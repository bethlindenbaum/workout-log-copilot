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

- [Project demo](videos/project_demo.mp4)
- [Technical walkthrough](videos/technical_walkthrough.mp4)

## Evaluation

Can a small instruction model turn informal lifting notes into accurate structured workout records? Workout Log Copilot applies ideas from [schema-guided dialogue state tracking](https://arxiv.org/abs/1909.05855) to recording and correcting sets. The shared Python validator applies proposed actions so the workout table remains the source of truth.

On 41 turns from 24 synthetic evaluation conversations, the rules baseline matched **33/41** turns, pretrained zero-shot Qwen matched **33/41**, and pretrained few-shot Qwen matched **34/41**. Few-shot Qwen also reached **90.6% field accuracy**, up from **83.8%** with rules. The validation-selected LoRA adapter matched **31/41** turns with few-shot prompting. Pretrained few-shot remains the demo default.

See the [experiment protocol, results, and error analysis](docs/evaluation.md), [evaluation corpus](data/evaluation.json), [training data and protocol](data/README.md), and [trained adapter](models/README.md). Run `python -m src.evaluate` for the 52-turn development regression suite.
