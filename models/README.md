# Models

The baseline parser runs without weights. A base model or a fine-tuned model served by an OpenAI-compatible endpoint can be selected with `COPILOT_MODEL`. Record the base checkpoint, adapter configuration, dataset version, and training settings here when an adapter is produced. Keep large weight files outside the repository and document how to retrieve them.

## Train an adapter

Install the optional ML libraries with `python -m pip install -r models/requirements.txt`. Prepare separate JSONL files for training and validation. Each line contains an `input` object (the same keys passed by `src/parser.py`) and an `output` object (one valid logging action). For example:

```json
{"input":{"message":"cable row 55 kg x 9","default_unit":"lb","unresolved_message":null,"current_sets":[]},"output":{"action":"add_sets","sets":[{"exercise":"Cable row","load":55,"unit":"kg","reps":9,"set_type":"Working","note":""}]}}
```

Use an instruction model whose tokenizer supports a chat template. Substitute your chosen checkpoint ID:

```sh
python -m src.train --model YOUR_BASE_MODEL --train data/train.jsonl --validation data/validation.jsonl --output outputs/lora
```

The trainer masks prompt tokens so the loss is computed on the target response. It writes the selected adapter and training history to the output directory. Serve the adapter with its base model through a compatible endpoint and configure `COPILOT_MODEL` to evaluate it. Use the same prompt mode when comparing the base and adapted models. The repository includes a training command but has no trained weights or curated training corpus yet.
