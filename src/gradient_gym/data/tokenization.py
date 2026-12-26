"""Qwen training targets verified against the actual TRL collator."""

from typing import Any

from gradient_gym.artifacts.storage import Row


def encode(row: Row, tokenizer: Any, template: str, limit: int) -> Row:
    """Reject truncated replies, leaked tool outputs and empty targets."""
    from trl.trainer.sft_trainer import DataCollatorForLanguageModeling

    encoded = tokenizer.apply_chat_template(
        row["messages"],
        tools=row["tools"],
        chat_template=template,
        enable_thinking=False,
        return_dict=True,
        return_assistant_tokens_mask=True,
    )
    ids = encoded["input_ids"]
    mask = encoded["assistant_masks"]
    labels = [t if b else -100 for t, b in zip(ids, mask, strict=True)]
    turns = sum(m["role"] == "assistant" for m in row["messages"])
    actual = labels[:limit]
    if (
        not turns
        or actual.count(tokenizer.eos_token_id) != turns
        or any(x != -100 for x in labels[limit:])
    ):
        raise ValueError(
            f"task {row['task_id']}: missing assistant target/end marker; check max_length"
        )
    targets = tokenizer.decode([x for x in actual if x != -100])
    if "<tool_response>" in targets or "<|im_start|>user" in targets:
        raise ValueError(f"task {row['task_id']}: leaked context")
    batch = DataCollatorForLanguageModeling(tokenizer.pad_token_id)(
        [{"input_ids": ids[:limit], "labels": actual}]
    )
    return {
        "task_id": row["task_id"],
        "input_ids": batch["input_ids"][0].tolist(),
        "labels": batch["labels"][0].tolist(),
        "truncated": len(ids) > limit,
    }
