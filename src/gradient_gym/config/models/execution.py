"""Hardware requests, independent of the installed tensor backend."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator


class Execution(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    provider: Literal["local", "huggingface"] = "local"
    device: Literal["auto", "cuda", "mps", "cpu"] = "auto"
    require_gpu: bool = True

    @model_validator(mode="after")
    def check_device(self) -> Self:
        if self.device == "cpu" and self.require_gpu:
            raise ValueError("CPU requires explicit require_gpu: false")
        if self.provider == "huggingface" and self.device == "mps":
            raise ValueError("HF Jobs cannot use MPS. Select auto or cuda.")
        return self
