from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from portageai.organisation import Organisation, User


class StepTokenUsage(BaseModel):
    step: int
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    cache_read_input_tokens: int | None = None
    cache_creation_input_tokens: int | None = None


class Session(BaseModel):
    uid: UUID = Field(default_factory=uuid4)
    organisation: Organisation
    user: User
    tokens_usage: list[StepTokenUsage] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)


def _token_count(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _step_token_usage(data: dict, provider: str, step: int) -> StepTokenUsage:
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return StepTokenUsage(
            step=step,
            input_tokens=None,
            output_tokens=None,
            total_tokens=None,
        )

    if provider == "anthropic":
        cache_read_tokens = _token_count(usage.get("cache_read_input_tokens", 0))
        cache_creation_tokens = _token_count(
            usage.get("cache_creation_input_tokens", 0)
        )
        input_tokens = _token_count(usage.get("input_tokens"))
        if (
            input_tokens is not None
            and cache_read_tokens is not None
            and cache_creation_tokens is not None
        ):
            input_tokens += cache_read_tokens + cache_creation_tokens
        else:
            input_tokens = None
        step_usage = {
            "step": step,
            "input_tokens": input_tokens,
            "output_tokens": _token_count(usage.get("output_tokens")),
            "cache_read_input_tokens": cache_read_tokens,
            "cache_creation_input_tokens": cache_creation_tokens,
        }
    else:
        step_usage = {
            "step": step,
            "input_tokens": _token_count(usage.get("prompt_tokens")),
            "output_tokens": _token_count(usage.get("completion_tokens")),
        }

    total_tokens = _token_count(usage.get("total_tokens"))
    if total_tokens is None:
        input_tokens = step_usage["input_tokens"]
        output_tokens = step_usage["output_tokens"]
        if input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens
    step_usage["total_tokens"] = total_tokens
    return StepTokenUsage(**step_usage)
