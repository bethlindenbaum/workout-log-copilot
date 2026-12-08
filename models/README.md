# Models

The live demo uses pretrained [Qwen2.5-1.5B-Instruct, MLX 4-bit](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit/tree/8b403126fc14f14cfc99bb4cfa72ecbc129ea677). `lora-qwen-16/` contains the selected trained LoRA adapter only. The base checkpoint is downloaded separately. The [evaluation report](../docs/evaluation.md#training-and-checkpoint-choice) explains why the adapter is a comparison model and the demo uses pretrained few-shot prompting.

## Reproduce LoRA supervised fine-tuning

Use MLX-LM 0.32.2 on Apple Silicon. Run these commands from the repository root after creating the MLX environment described in [SETUP.md](../SETUP.md).

```sh
python -m data.build_training
HF_HOME=runtime/huggingface runtime/mlx-venv/bin/mlx_lm.lora \
  --model mlx-community/Qwen2.5-1.5B-Instruct-4bit --train --data data \
  --mask-prompt --num-layers 8 --batch-size 2 --iters 48 --learning-rate 1e-4 \
  --steps-per-report 8 --steps-per-eval 16 --save-every 16 --adapter-path outputs/lora
```

The training objective predicts the target action tokens. Masking keeps the prompt tokens out of the loss. LoRA leaves the pretrained weights frozen and learns low-rank updates to selected linear layers. The validation-selected checkpoint is step 16. To reproduce the committed adapter directory, copy `outputs/lora/adapter_config.json` into it and copy `outputs/lora/0000016_adapters.safetensors` as `adapters.safetensors`.

## Serve the adapter locally

```sh
HF_HOME=runtime/huggingface runtime/mlx-venv/bin/mlx_lm.server \
  --host 127.0.0.1 --port 8517 --model mlx-community/Qwen2.5-1.5B-Instruct-4bit \
  --adapter-path models/lora-qwen-16
```

In the terminal running the app or evaluator, set `COPILOT_API_BASE=http://127.0.0.1:8517/v1` and `COPILOT_MODEL=default_model`. In MLX-LM this alias selects the model and adapter passed to the server at startup.

The source tree also includes an optional Transformers training entry point, `python -m src.train --help`. The reported experiment used MLX-LM and the committed chat-format files.
