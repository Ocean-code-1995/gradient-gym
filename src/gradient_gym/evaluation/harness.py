"""Local Transformers MBPP development harness; not the official course job."""

import json
import re
import time
from pathlib import Path
from typing import Any

from gradient_gym.artifacts.layout import (
    file,
)
from gradient_gym.artifacts.storage import Row, digest, emit, read, save
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.evaluation.sandbox import isolated
from gradient_gym.evaluation.scoring import TaskTests, select_tests
from gradient_gym.evaluation.seeds import attempt_seed
from gradient_gym.models.loading import load_model
from gradient_gym.pipeline.control import check_cancel
from gradient_gym.pipeline.preparation import verified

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
    problem: Row, tests: TaskTests, tools: list[Row], model: Any, tok: Any, image: str
) -> tuple[int, str]:
    """Execute only structured tool calls in a fresh isolated interpreter."""
    prompt = PROMPT_V1.format(text=problem["text"], example=tests.example)
    messages: list[Row] = [{"role": "user", "content": prompt}]
    error = ""
    with isolated(image) as session:
        if not session.execute(problem["test_setup_code"] or "pass")[0]:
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


def evaluate(path: Path, folder: Path, role: str, job: Path) -> None:
    """Record durable progress and per-attempt outcomes with deterministic seeds."""
    from transformers import set_seed

    protocol = read(folder / "protocol.json")
    recipe = Recipe.model_validate(read(file(path, "resolved.json")))
    data = verified(path)
    tasks = [(problem, select_tests(problem)) for problem in data["tasks"]]
    model, tok = load_model(recipe, path, role, job)
    model.eval()
    rows = []
    for problem, tests in tasks:
        for i in range(protocol["attempts"]):
            check_cancel(job)
            seed = attempt_seed(protocol["seed"], problem["task_id"], i)
            set_seed(seed)
            start = time.monotonic()
            count, error = attempt(
                problem, tests, data["tools"], model, tok, protocol["image"]
            )
            total = len(tests.scored)
            rows.append(
                {
                    "role": role,
                    "task_id": problem["task_id"],
                    "attempt": i,
                    "seed": seed,
                    "passed": count,
                    "total": total,
                    "score": count / total,
                    "error": error,
                    "seconds": time.monotonic() - start,
                    "protocol": digest(protocol),
                }
            )
            save(folder / f"{role}.partial.json", rows)
            emit(
                job,
                role,
                done=len(rows),
                total=len(data["tasks"]) * protocol["attempts"],
                mean=sum(r["score"] for r in rows) / len(rows),
            )
    save(folder / f"{role}.json", rows)
