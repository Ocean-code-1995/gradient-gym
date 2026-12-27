"""Local MBPP generation and isolated tool sessions, not the course job."""

import json
import re
import time
from collections.abc import Iterator
from typing import Any

from gradient_gym.artifacts.storage import Row

from ..contracts import EvaluationContext, Observation
from ..sandbox import isolated
from ..scoring import TaskTests
from ..seeds import attempt_seed

PROMPT_V1 = """You are an expert Python programmer solving a task inside a live Python session.

Rules:
1. Use the tool `run_python` to write and test your code. Variables and functions persist between calls.
2. Define exactly the function the task asks for. The example test shows the expected signature.
3. Hidden tests will run in this same session after you finish, so your final function must be defined and correct.

Task: {text}

Example test: {example}
"""
GENERATION = {
    "max_new_tokens": 512,
    "temperature": 1.0,
    "do_sample": True,
    "top_p": 1.0,
    "top_k": 0,
}
TURNS = 4


def generate(model: Any, tok: Any, messages: list[Row], tools: list[Row]) -> str:
    """Use the base tokenizer and identical decoding for both arms."""
    import torch

    ids = tok.apply_chat_template(
        messages,
        tools=tools,
        enable_thinking=False,
        add_generation_prompt=True,
        return_tensors="pt",
        return_dict=True,
    ).to(model.device)
    with torch.inference_mode():
        out = model.generate(**ids, **GENERATION, pad_token_id=tok.pad_token_id)
    return tok.decode(out[0, ids["input_ids"].shape[1] :], skip_special_tokens=True)


def attempt(
    text: str,
    setup: str,
    tests: TaskTests,
    tools: list[Row],
    model: Any,
    tok: Any,
    image: str,
) -> tuple[int, str]:
    """Execute only structured tool calls in a fresh isolated interpreter."""
    prompt = PROMPT_V1.format(text=text, example=tests.example)
    messages: list[Row] = [{"role": "user", "content": prompt}]
    error = ""
    with isolated(image) as session:
        if not session.execute(setup or "pass")[0]:
            raise RuntimeError("Invalid test setup")
        try:
            for _ in range(TURNS):
                reply = generate(model, tok, messages, tools)
                matches = re.findall(r"<tool_call>(.*?)</tool_call>", reply, re.S)
                if not matches:
                    break
                calls = []
                for item in matches:
                    try:
                        fn = json.loads(item)
                        if fn["name"] != "run_python" or not isinstance(
                            fn["arguments"]["code"], str
                        ):
                            raise ValueError
                    except (TypeError, KeyError, ValueError):
                        return 0, "invalid tool call"
                    calls.append({"type": "function", "function": fn})
                messages.append(
                    {
                        "role": "assistant",
                        "content": reply.split("<tool_call>")[0],
                        "tool_calls": calls,
                    }
                )
                for call in calls:
                    ok, out = session.execute(call["function"]["arguments"]["code"])
                    if not ok:
                        error = "tool error"
                    messages.append({"role": "tool", "content": out or "OK"})
            count = sum(session.execute(test)[0] for test in tests.scored)
            return count, error
        except TimeoutError:
            return 0, "timeout"


class MBPPEvaluator:
    """Run each task in a fresh session, with the same seeds for both roles."""

    def evaluate(self, context: EvaluationContext) -> Iterator[Observation]:
        """Stream completed attempts; cancellation stops before the next one."""
        from transformers import set_seed

        settings = context.settings
        for task in context.tasks:
            for index in range(settings.attempts):
                context.check_cancel()
                seed = attempt_seed(settings.seed, task.task_id, index)
                set_seed(seed)
                start = time.monotonic()
                passed, error = attempt(
                    task.text,
                    task.setup,
                    task.tests,
                    context.tools,
                    context.model,
                    context.tokenizer,
                    settings.image,
                )
                total = len(task.tests.scored)
                yield Observation(
                    role=context.role,
                    task_id=task.task_id,
                    attempt=index,
                    seed=seed,
                    passed=passed,
                    total=total,
                    score=passed / total,
                    error=error,
                    seconds=time.monotonic() - start,
                    protocol=settings.fingerprint,
                )
