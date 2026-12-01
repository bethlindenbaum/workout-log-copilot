"""Train a LoRA adapter on annotated chat actions. AI-assisted with OpenAI Codex."""
import argparse
import json
from pathlib import Path

from src.parser import SYSTEM


def examples(path, tokenizer, max_tokens):
    records = []
    with path.open(encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            record = json.loads(line)
            prompt = [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": json.dumps(record["input"])},
            ]
            messages = [
                *prompt,
                {"role": "assistant", "content": json.dumps(record["output"])},
            ]
            prompt_ids = tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True, return_dict=False)
            input_ids = tokenizer.apply_chat_template(messages, tokenize=True, return_dict=False)
            if input_ids[:len(prompt_ids)] != prompt_ids or len(input_ids) <= len(prompt_ids):
                raise ValueError("The chat template must produce a prompt prefix followed by assistant tokens.")
            if len(input_ids) > max_tokens:
                raise ValueError(f"Training example exceeds {max_tokens} tokens. Increase --max-tokens or shorten its context.")
            records.append({
                "input_ids": input_ids,
                "attention_mask": [1] * len(input_ids),
                "labels": [-100] * len(prompt_ids) + input_ids[len(prompt_ids):],
            })
    if not records:
        raise ValueError(f"{path} contains no annotated examples.")
    return records


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True)
    cli.add_argument("--train", type=Path, required=True)
    cli.add_argument("--validation", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--epochs", type=int, default=3)
    cli.add_argument("--max-tokens", type=int, default=2048)
    args = cli.parse_args()
    if args.train.resolve() == args.validation.resolve():
        cli.error("Use separate training and validation files.")

    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, DataCollatorForSeq2Seq
    from transformers import Trainer, TrainingArguments, set_seed

    set_seed(42)
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token
    train = examples(args.train, tokenizer, args.max_tokens)
    validation = examples(args.validation, tokenizer, args.max_tokens)
    model = AutoModelForCausalLM.from_pretrained(args.model)
    adapter = get_peft_model(model, LoraConfig(
        task_type=TaskType.CAUSAL_LM, r=8, lora_alpha=16, lora_dropout=0.05,
        target_modules="all-linear",
    ))
    trainer = Trainer(
        model=adapter,
        args=TrainingArguments(
            output_dir=str(args.output), num_train_epochs=args.epochs,
            per_device_train_batch_size=1, per_device_eval_batch_size=1,
            gradient_accumulation_steps=8, learning_rate=2e-4,
            logging_steps=1, eval_strategy="epoch", save_strategy="epoch",
            save_total_limit=2, load_best_model_at_end=True,
            metric_for_best_model="eval_loss", report_to=[], seed=42,
        ),
        train_dataset=train, eval_dataset=validation,
        processing_class=tokenizer,
        data_collator=DataCollatorForSeq2Seq(tokenizer, label_pad_token_id=-100),
    )
    trainer.train()
    trainer.save_model(str(args.output / "adapter"))
    history = args.output / "training-history.json"
    history.write_text(json.dumps(trainer.state.log_history, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
