# Attribution

OpenAI Codex generated the initial application, parser, validation and storage code, fixture data, evaluation runner, and documentation from the project requirements discussed with the author. The source modules include file-level AI attribution. The development fixtures are synthetic examples written for this repository. They contain no real workout histories.

The interface uses Streamlit and Altair. Storage, HTTP requests, and CSV export use the Python standard library. The exercise alias list was authored for this project. If using an external model, record its name, version, and provider alongside the corresponding experiment.

Before submission, add a specific account of the author's subsequent changes, experiments, debugging, and any additional AI-generated work.

The optional training command uses PyTorch, Hugging Face Transformers, PEFT, and Accelerate. It follows the [Transformers Trainer](https://huggingface.co/docs/transformers/main/main_classes/trainer) and [PEFT integration](https://huggingface.co/docs/transformers/main/peft) documentation.

The local inference setup uses [MLX-LM](https://github.com/ml-explore/mlx-lm) and the [MLX Community 4-bit conversion of Qwen2.5-1.5B-Instruct](https://huggingface.co/mlx-community/Qwen2.5-1.5B-Instruct-4bit).
