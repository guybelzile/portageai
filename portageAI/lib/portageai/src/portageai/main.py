import json
import os
from pathlib import Path
from typing import NotRequired, TypedDict

import requests

"""Utility helpers for working with files."""

class StepTokenUsage(TypedDict):
    step: int
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    cache_read_input_tokens: NotRequired[int | None]
    cache_creation_input_tokens: NotRequired[int | None]


class AgentResponse(TypedDict):
    result: str
    tokens_usage: list[StepTokenUsage]
    steps: int
    total_tokens: int | None


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def list_files(directory: str) -> str:
    """List files in a directory."""
    try:
        files = os.listdir(directory)
        return "\n".join(files)
    except (OSError, TypeError) as e:
        return f"Error: unable to list '{directory}': {e}"


def read_file(path: str) -> str:
    """Read the contents of a file."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError, TypeError) as e:
        return f"Error: unable to read '{path}': {e}"


# Tool registry: maps tool names to functions
TOOLS = {
    "list_files": list_files,
    "read_file": read_file,
}

SYSTEM_PROMPT = """Vous êtes un agent d'analyse de code. À partir d'un objectif donné, utilisez les outils disponibles pour examiner des fichiers dans le répertoire source indiqué et fournir des réponses concises et factuelles. Indiquez toujours les chemins d'accès des fichiers consultés. N'inventez jamais le contenu des fichiers."""

TOOLS_SPEC = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List the names of files and directories in a directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "directory": {
                        "type": "string",
                        "description": "Directory path to list.",
                    }
                },
                "required": ["directory"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the UTF-8 text content of a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path of the file to read.",
                    }
                },
                "required": ["path"],
            },
        },
    },
]

ANTHROPIC_TOOLS_SPEC = [
    {
        "name": tool["function"]["name"],
        "description": tool["function"]["description"],
        "input_schema": tool["function"]["parameters"],
    }
    for tool in TOOLS_SPEC
]


def _token_count(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _step_token_usage(data: dict, provider: str, step: int) -> StepTokenUsage:
    usage = data.get("usage")
    if not isinstance(usage, dict):
        return {
            "step": step,
            "input_tokens": None,
            "output_tokens": None,
            "total_tokens": None,
        }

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


def _agent_response(
    result: str,
    step_usage: list[StepTokenUsage],
) -> AgentResponse:
    step_totals = [usage["total_tokens"] for usage in step_usage]
    if not step_totals:
        total_tokens = 0
    elif any(token_count is None for token_count in step_totals):
        total_tokens = None
    else:
        total_tokens = sum(
            token_count for token_count in step_totals if token_count is not None
        )
    return {
        "result": result,
        "tokens_usage": step_usage,
        "steps": len(step_usage),
        "total_tokens": total_tokens,
    }


def run_agent(
    goal: str,
    src_path: str,
    max_steps: int = 10,
    provider: str = "nvidia",
) -> AgentResponse:
    """Run an agent loop until the goal is reached or max_steps exceeded."""
    step_usage: list[StepTokenUsage] = []
    if not isinstance(goal, str) or not goal.strip():
        return _agent_response("Error: goal must be a non-empty string.", step_usage)
    if not isinstance(src_path, str) or not src_path.strip():
        return _agent_response("Error: src_path must be a non-empty string.", step_usage)
    if not isinstance(max_steps, int) or isinstance(max_steps, bool) or max_steps < 1:
        return _agent_response("Error: max_steps must be a positive integer.", step_usage)
    if not isinstance(provider, str) or provider.strip().lower() not in {
        "nvidia",
        "anthropic",
        "openai",
    }:
        return _agent_response(
            "Error: provider must be one of: nvidia, anthropic, openai.",
            step_usage,
        )
    provider = provider.strip().lower()

    provider_config = {
        "nvidia": (
            "https://integrate.api.nvidia.com/v1/chat/completions",
            "NVIDIA_API_KEY",
            "mistralai/mistral-large-4-1t-a52b",
        ),
        "anthropic": (
            "https://api.anthropic.com/v1/messages",
            "ANTHROPIC_API_KEY",
            "claude-sonnet-4-5",
        ),
        "openai": (
            "https://api.openai.com/v1/chat/completions",
            "OPENAI_API_KEY",
            "gpt-4o",
        ),
    }
    invoke_url, api_key_variable, model = provider_config[provider]
    api_key = os.getenv(api_key_variable)
    if not api_key:
        return _agent_response(
            f"Error: {api_key_variable} environment variable is not set.",
            step_usage,
        )

    if provider == "anthropic":
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
    else:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
        }

    source_path = Path(src_path)
    if not source_path.is_absolute():
        source_path = PROJECT_ROOT / source_path
    if not source_path.exists():
        return _agent_response(
            f"Error: source path '{source_path}' does not exist.",
            step_usage,
        )
    os.chdir(source_path.resolve())

    messages: list[dict[str, object]] = [
        {
            "role": "user",
            "content": goal
        }
    ]
    for step in range(1, max_steps + 1):
        if provider == "anthropic":
            payload = {
                "model": model,
                "system": SYSTEM_PROMPT,
                "messages": messages,
                "tools": ANTHROPIC_TOOLS_SPEC,
                "max_tokens": 4096,
                "temperature": 0.5,
            }
        else:
            payload = {
                "model": model,
                "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
                "tools": TOOLS_SPEC,
                "tool_choice": "auto",
                "max_tokens": 4096,
                "stream": False,
                "temperature": 0.5,
                "top_p": 1,
                "frequency_penalty": 0,
                "presence_penalty": 0,
            }
            if provider == "nvidia":
                payload["reasoning_effort"] = "high"

        try:
            response = requests.post(
                invoke_url,
                headers=headers,
                json=payload,
                timeout=300,
            )
            response.raise_for_status()
            data = response.json()
        except requests.Timeout:
            return _agent_response(
                f"Error: API request timed out at step {step}.",
                step_usage,
            )
        except requests.HTTPError as exc:
            response_text = exc.response.text.strip() if exc.response is not None else ""
            details = f": {response_text}" if response_text else ""
            return _agent_response(
                f"Error: API returned HTTP {exc.response.status_code if exc.response is not None else 'error'}{details}",
                step_usage,
            )
        except (requests.exceptions.JSONDecodeError, json.JSONDecodeError) as exc:
            return _agent_response(
                f"Error: API returned invalid JSON at step {step}: {exc}",
                step_usage,
            )
        except requests.RequestException as exc:
            return _agent_response(
                f"Error: API request failed at step {step}: {exc}",
                step_usage,
            )

        if not isinstance(data, dict):
            return _agent_response(
                f"Error: unexpected API response structure at step {step}.",
                step_usage,
            )
        step_usage.append(_step_token_usage(data, provider, step))

        if provider == "anthropic":
            response_content = data.get("content")
            if not isinstance(response_content, list):
                return _agent_response(
                    f"Error: unexpected API response structure at step {step}: missing content.",
                    step_usage,
                )
            assistant_message = {"role": "assistant", "content": response_content}
            tool_calls = []
            text_parts = []
            for block in response_content:
                if not isinstance(block, dict):
                    return _agent_response(
                        f"Error: unexpected API response structure at step {step}: malformed content block.",
                        step_usage,
                    )
                if block.get("type") == "text":
                    text = block.get("text")
                    if isinstance(text, str):
                        text_parts.append(text)
                elif block.get("type") == "tool_use":
                    tool_calls.append(
                        {
                            "id": block.get("id"),
                            "function": {
                                "name": block.get("name"),
                                "arguments": json.dumps(block.get("input", {})),
                            },
                        }
                    )
            response_text = "".join(text_parts)
        else:
            try:
                choice = data["choices"][0]
                assistant_message = choice["message"]
            except (KeyError, IndexError, TypeError) as exc:
                return _agent_response(
                    f"Error: unexpected API response structure at step {step}: {exc}",
                    step_usage,
                )

            if not isinstance(assistant_message, dict):
                return _agent_response(
                    f"Error: unexpected assistant message at step {step}.",
                    step_usage,
                )
            tool_calls = assistant_message.get("tool_calls") or []
            response_text = assistant_message.get("content")

        # Append the assistant's response to the message history
        messages.append(assistant_message)

        if not tool_calls:
            if not isinstance(response_text, str) or not response_text.strip():
                response_text = "Error: API returned an empty response."
            return _agent_response(response_text, step_usage)

        if not isinstance(tool_calls, list):
            return _agent_response(
                f"Error: unexpected tool_calls format at step {step}.",
                step_usage,
            )

        tool_results = []
        for tool_call in tool_calls:
            if not isinstance(tool_call, dict):
                tool_result = "Error: malformed tool call received from the API."
                tool_results.append(
                    {"tool_call_id": None, "name": None, "content": tool_result}
                )
                continue

            tool_call_id = tool_call.get("id")
            function = tool_call.get("function")
            if not isinstance(function, dict):
                tool_result = "Error: malformed tool function received from the API."
                tool_results.append(
                    {"tool_call_id": tool_call_id, "name": None, "content": tool_result}
                )
                continue

            tool_name = str(function.get("name"))
            raw_arguments = str(function.get("arguments"))
            try:
                tool_input = json.loads(raw_arguments)
                if not isinstance(tool_input, dict):
                    raise TypeError("tool arguments must be a JSON object")
            except json.JSONDecodeError as exc:
                tool_result = f"Error: invalid JSON arguments for '{tool_name}': {exc}"
            except (TypeError, AttributeError) as exc:
                tool_result = f"Error: invalid arguments for '{tool_name}': {exc}"
            else:
                tool = TOOLS.get(tool_name)
                if tool is None:
                    tool_result = f"Error: tool '{tool_name}' not found. Available tools: {list(TOOLS.keys())}"
                else:
                    try:
                        tool_result = tool(**tool_input)
                    except (TypeError, ValueError, KeyError, OSError) as e:
                        tool_result = f"Tool '{tool_name}' raised an error: {e}. Try a different approach."

            tool_results.append(
                {
                    "tool_call_id": tool_call_id,
                    "name": tool_name,
                    "content": str(tool_result),
                }
            )

        if provider == "anthropic":
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": result["tool_call_id"],
                            "content": result["content"],
                        }
                        for result in tool_results
                    ],
                }
            )
        else:
            messages.extend(
                {
                    "role": "tool",
                    "tool_call_id": result["tool_call_id"],
                    "name": result["name"],
                    "content": result["content"],
                }
                for result in tool_results
            )

    return _agent_response(
        f"Max steps reached ({max_steps}) without completion.",
        step_usage,
    )
