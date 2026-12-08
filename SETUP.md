# Setup

## Run locally

1. Open a terminal in the repository root and check that Python 3.11 or newer is available with `python3 --version`.
2. Run `python3 -m venv .venv`, then `source .venv/bin/activate` on macOS or Linux. On Windows PowerShell, use `.venv\Scripts\Activate.ps1`.
3. Run `python -m pip install -r requirements.txt`.
4. Run `python -m streamlit run src/app.py --server.address 127.0.0.1`.
5. Open the local URL printed in your terminal.

## Try the app

1. Enter `DB bench 35s x 10/9/8, last set hard`.
2. Enter `Actually the last set was 30s`. Check that the third set changes.
3. Pick a workout date and save. Log `dumbbell bench 40 lb x 8/7` for a later workout date and save.
4. Open Progress, choose Dumbbell bench press, and inspect the recorded loads and reps.

The app stores saved sessions in `runtime/workouts.sqlite3` by default. Set `WORKOUT_DB` to point at another file. Use a persistent volume on a hosted instance. The current build is single-user. All visitors to the same server share the database, so use isolated instances or demo data when sharing it. In-progress drafts live in the browser session.

## Connect a language model

The app works offline in baseline mode. For model mode, set the following before launching Streamlit:

```sh
export COPILOT_API_BASE='https://your-provider.example/v1'
export COPILOT_MODEL='your-provider-model-id'
export COPILOT_API_KEY='your-key'
```

The server must support the OpenAI-compatible `POST /chat/completions` interface. Use the base URL up to and including its version prefix, when applicable. Omit the key for a local endpoint that does not require authentication. The parser selector appears after restart. The current message, up to six recent chat messages, unresolved message, unit preference, and active workout sets are sent to a configured endpoint. When a change is applied in model mode, a second request uses the confirmed change and recent turns to generate a short reply. Keep credentials out of Git.

The evaluation runner’s optional `--json-mode` requests JSON object mode. Use it only with a server that supports that option.

### Run Qwen locally on an Apple Silicon Mac

Install MLX-LM in a separate virtual environment if you also plan to use the optional Transformers training dependencies. From the repository root:

```sh
python3 -m venv runtime/mlx-venv
runtime/mlx-venv/bin/python -m pip install 'mlx-lm==0.32.2'
HF_HOME=runtime/huggingface runtime/mlx-venv/bin/mlx_lm.server --host 127.0.0.1 --port 8516 \\
  --model mlx-community/Qwen2.5-1.5B-Instruct-4bit
```

The first launch downloads the model to the ignored `runtime/` directory. Leave the server running. In a second terminal at the repository root, start the app:

```sh
export COPILOT_API_BASE=http://127.0.0.1:8516/v1
export COPILOT_MODEL=mlx-community/Qwen2.5-1.5B-Instruct-4bit
.venv/bin/python -m streamlit run src/app.py --server.address 127.0.0.1 --server.port 8517
```

Choose **Language model · few-shot** in the app. Model requests stay on your Mac with this local endpoint. Review the table before saving, and use **Rules baseline** in the parser selector to compare behavior. Run `.venv/bin/python -m src.evaluate --mode few-shot` from the same configured terminal to replay the development fixtures.

## Class demo

Follow the local Qwen instructions above and start Streamlit with `WORKOUT_DEMO_MODE=1` in its environment. The Progress tab starts with two sample workouts. New workouts are scoped to that browser session, so they won't appear in another visitor’s history or replace your local SQLite records. Use the normal launch command for durable local history.

On a Python application host, set `WORKOUT_DEMO_MODE=1`, use `src/app.py` as the Streamlit entry point, and supply a reachable OpenAI-compatible model endpoint with the configuration above. The localhost MLX endpoint is accessible on your Mac. A remote app needs its own endpoint or a model server hosted alongside it.
