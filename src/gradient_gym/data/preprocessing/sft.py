"""Build aligned native TRL conversations and reference labels."""

from typing import Any

from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.data.tokenization import encode


class SFTPreprocessor:
    """Apply the pinned training template to already selected examples."""

    def __init__(self, tokenizer: Any) -> None:
        from trl.chat_template_utils import get_training_chat_template

        self.tokenizer = tokenizer
        template = get_training_chat_template(
            tokenizer, require_prefix_preservation=False
        )
        if not template:
            raise ValueError("Unsupported training template")
        self.template = template

    def transform(
        self, rows: list[Row], max_length: int
    ) -> tuple[list[Row], list[Row]]:
        """Preserve row order between raw conversations and masked examples."""
        raw = []
        encoded = []
        for row in rows:
            raw.append(
                {
                    "messages": row["messages"],
                    "tools": row["tools"],
                    "chat_template_kwargs": {"enable_thinking": False},
                }
            )
            encoded.append(encode(row, self.tokenizer, self.template, max_length))
        return raw, encoded

    def metrics(self, partitions: dict[str, list[Row]]) -> Row:
        """Measure supervision across all examples, not just inspection samples."""
        data = [row for rows in partitions.values() for row in rows]
        return {
            "template": digest(self.template),
            "examples": len(data),
            "lengths": [len(r["labels"]) for r in data],
            "supervised": [sum(t != -100 for t in r["labels"]) for r in data],
            "truncation_rate": sum(r["truncated"] for r in data) / len(data),
        }
