from typing import Literal

from fastapi import FastAPI

from ..simple_agent_ia.main import run_agent

app = FastAPI()

@app.get("/analyze")
async def analyze_code(
    goal: str,
    src_path: str,
    max_steps: int = 10,
    provider: Literal["nvidia", "anthropic", "openai"] = "nvidia",
):
    return run_agent(goal, src_path, max_steps, provider)
