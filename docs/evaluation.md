# Evaluation

## Question and protocol

Can a small pretrained or adapted instruction model convert informal lifting notes and corrections into accurate workout records? The project uses [schema-guided dialogue state tracking](https://arxiv.org/abs/1909.05855) as a reference for representing a task as actions and fields. The evaluated model is [Qwen2.5-1.5B-Instruct](https://arxiv.org/abs/2412.15115) in the [MLX Community four-bit conversion](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677), served by MLX-LM 0.32.2 on Apple Silicon.

The evaluator replays 24 independently labeled synthetic scenarios comprising 41 turns, each with an expected table and clarification decision. The evaluation file was written before the experiment and kept separate from the 52 development regression turns and the training and validation material. Each configuration starts with an empty workout per scenario and carries its own predictions forward. Consequently, an early error can affect later turns. Synthetic scenarios are a stress test of the intended workflows. The results do not estimate performance on a population of gym users.

- **Exact turn** requires the full ordered table and expected clarification decision to match.
- **Field accuracy** compares exercise, load, unit, reps, set type, and note by row position. Missing and extra rows count toward the denominator.
- **Clarification decision** scores whether the turn leaves a clarification pending. It does not score wording or correctness of the actual question.
- **Median parsing latency** measures the shared service call, including model HTTP time on routed turns. Rule-routed turns make up much of the suite, so the median is not the time for a typical Qwen-only call. It excludes the UI’s optional second request to word confirmations.

## Results and two-factor ablation

| Configuration | Recent chat | Exact turn | Field accuracy | Clarification decision | Median parse |
|---|---|---:|---:|---:|---:|
| [Rules baseline](results/rules.json) | N/A | 33/41 | 83.8% | 80.5% | 0.028 ms |
| [Pretrained zero-shot](results/zero-shot-no-chat.json) | Off | 33/41 | 90.2% | 90.2% | 0.108 ms |
| [Pretrained zero-shot](results/zero-shot.json) | On | 33/41 | 87.9% | 92.7% | 0.099 ms |
| [Pretrained few-shot](results/few-shot-no-chat.json) | Off | 34/41 | 89.7% | 87.8% | 0.091 ms |
| [Pretrained few-shot](results/few-shot.json) | On | **34/41** | **90.6%** | 90.2% | 0.103 ms |
| [LoRA zero-shot](results/lora-zero-shot.json) | On | 29/41 | 81.1% | **97.6%** | 0.120 ms |
| [LoRA few-shot](results/lora-few-shot.json) | On | 31/41 | 82.6% | **97.6%** | 0.186 ms |

The four pretrained model rows independently vary **prompt demonstrations** and **recent transcript messages**. Structured set state, pending-entry handling, deterministic routing, checkpoint, and cases stay fixed. Demonstrations improved exact accuracy by one turn with or without chat. Recent chat did not change exact accuracy for either prompt. It improved field and clarification accuracy for few-shot, while lowering field accuracy and improving clarification accuracy for zero-shot. These small differences should be interpreted cautiously.

## Training and checkpoint choice

The adapter used masked-prompt supervised fine-tuning with 36 training and 8 validation examples, eight adapted layers, rank 8, and 48 Adam updates at a learning rate of 0.0001. Validation response-token loss fell from 1.212 at step 1 to 0.280 at step 16, then rose to 0.326 at step 32 and 0.347 at step 48. The step-16 adapter was selected by validation loss before its end-to-end test. [Training log](results/training.log)

![Training and validation losses at logged steps](results/training-loss.svg)

The adapter improved the binary clarification metric but reduced exact match by three turns against pretrained few-shot. On some incomplete inputs it supplied an invented value or produced an unrelated bench set, which can look good to a binary clarification metric if no clarification was expected. Small synthetic training coverage and repeated lifts are plausible contributors to the bench substitutions. This experiment does not isolate those causes. The demo keeps pretrained few-shot because correctly recording the whole set matters more than maximizing the clarification metric in isolation.

## Error analysis

![Turn error rates by scenario family and parser configuration](results/scenario-errors.svg)

| Scenario | Observed failure and diagnostic |
|---|---|
| Conversational load | Rules failed to record “My dumbbell row set was ten reps with 27.5 pounds.” Pretrained few-shot produced the correct row, illustrating the benefit of model fallback for unseen word order. |
| Compound entry | Zero-shot recorded hip thrust and omitted leg press. Few-shot returned two rows but assigned unsupported dumbbell exercise variants. This is a field-grounding failure even when the model recognizes that there are two sets. |
| Implicit rename | Few-shot left the existing barbell row unchanged after “Actually, I used dumbbells for that press.” The LoRA variant added a second row instead of updating the original. The edit requires linking the reference to an existing row ID and choosing the correct operation. |
| Bodyweight and unknown names | Few-shot asked a clarification for a fully specified bodyweight note and for an uncommon exercise. The rules baseline handled both examples. |
| Advice and unrelated chat | Two pretrained few-shot replies were not valid JSON. The application reports the parse failure, but this shows a limit of using a single small model to route both chat and workout changes. |
| Missing units after fine-tuning | The adapter supplied pounds for “leg extension 48 x 13” even though the unit setting was Ask me. A valid-looking JSON response can still contain unsupported facts. |

## Reproduce

From the repository root, start the pretrained endpoint in [SETUP.md](../SETUP.md). Run:

```sh
python -m src.evaluate --data data/evaluation.json --output docs/results/rules.json
python -m src.evaluate --data data/evaluation.json --mode zero-shot --output docs/results/zero-shot.json
python -m src.evaluate --data data/evaluation.json --mode zero-shot --no-chat --output docs/results/zero-shot-no-chat.json
python -m src.evaluate --data data/evaluation.json --mode few-shot --output docs/results/few-shot.json
python -m src.evaluate --data data/evaluation.json --mode few-shot --no-chat --output docs/results/few-shot-no-chat.json
```

For the adapter, start the endpoint in [Models](../models/README.md) and repeat the zero-shot and few-shot commands with output names `lora-zero-shot.json` and `lora-few-shot.json`. Install `vl-convert-python` and run `python -m src.plot_results` to rebuild the figures.
