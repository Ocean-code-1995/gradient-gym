"""MBPP conversation contracts."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator


class Strict(BaseModel):
    """Reject unexpected trace fields and implicit type coercion."""

    model_config = ConfigDict(strict=True, extra="forbid")


class Function(Strict):
    """Describe a run_python invocation before conversation-level argument checks."""

    name: Literal["run_python"]
    arguments: dict[str, str]


class Call(Strict):
    """Associate a function invocation with its optional tool response ID."""

    type: Literal["function"]
    function: Function
    id: str | None = None


class Message(Strict):
    """Represent a single conversational turn, including calls or their results."""

    role: Literal["user", "assistant", "tool", "system"]
    content: str | None = None
    tool_calls: list[Call] | None = None
    tool_call_id: str | None = None
    name: str | None = None


class ToolDefinition(Strict):
    """Carry the declared run_python schema used to render training messages."""

    name: Literal["run_python"]
    description: str
    parameters: dict


class Tool(Strict):
    """Wrap the function declaration supplied with each source conversation."""

    type: Literal["function"]
    function: ToolDefinition


class Trace(Strict):
    """Validate a complete single-tool conversation before tokenization.

    Multiple traces can share a task ID and must stay in the same partition.
    An optional leading system message precedes the user request. Tool results
    must answer pending calls in order, including when the trace ends on a tool.
    """

    task_id: int
    messages: list[Message]
    tools: list[Tool]

    @model_validator(mode="after")
    def order(self) -> Self:
        """Reject missing responses, mismatched call IDs and invalid code arguments."""
        params = self.tools[0].function.parameters if len(self.tools) == 1 else {}
        props = params.get("properties")
        code = props.get("code") if isinstance(props, dict) else None
        if not isinstance(code, dict) or code.get("type") != "string":
            raise ValueError("Expected a run_python tool with a string code parameter")
        expected = "user"
        pending: list[Call] = []
        for i, msg in enumerate(self.messages):
            if i == 0 and msg.role == "system" and msg.content and not msg.tool_calls:
                continue
            if msg.role != expected:
                raise ValueError(f"messages[{i}]: expected {expected}")
            if msg.tool_calls:
                if msg.role != "assistant":
                    raise ValueError("Only assistant may call tools")
                for call in msg.tool_calls:
                    args = call.function.arguments
                    if set(args) != {"code"} or not args["code"].strip():
                        raise ValueError("Invalid run_python arguments")
                pending = list(msg.tool_calls)
                expected = "tool"
            elif msg.role == "tool":
                if msg.tool_call_id != pending.pop(0).id or msg.content is None:
                    raise ValueError("Mismatched tool result")
                expected = "tool" if pending else "assistant"
            elif not msg.content:
                raise ValueError("Empty message")
            else:
                expected = "assistant" if msg.role == "user" else "user"
        if (
            pending
            or not self.messages
            or self.messages[-1].role not in {"assistant", "tool"}
        ):
            raise ValueError("Incomplete conversation or missing tool response")
        return self
