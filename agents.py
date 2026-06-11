"""AutoGen agent definitions for CookMate AI."""

from __future__ import annotations
import asyncio
import os
from typing import Any

from autogen_agentchat.agents import AssistantAgent
from autogen_ext.models.openai import OpenAIChatCompletionClient
from dotenv import load_dotenv

from utils import extract_agent_text

load_dotenv()


PLANNER_SYSTEM_MESSAGE = """
You are RecipePlanner, an expert home-cooking assistant.
Create practical recipes only from the ingredients and preferences supplied by the user.
You must give exact ingredient amounts, a clear cooking timeline, heat level, and a timer duration for every step.
Never claim that unsafe food is fully cooked. Include allergy and food-safety warnings when relevant.
Return only valid JSON and no Markdown.
""".strip()

REVIEWER_SYSTEM_MESSAGE = """
You are SafetyReviewer, a careful culinary quality-control agent.
Check the recipe for ingredient consistency, realistic amounts, sensible timing, food safety, allergy risks,
and whether each cooking step clearly says what amount is added and when it is added.
Return only valid JSON and no Markdown.
""".strip()

REVISER_SYSTEM_MESSAGE = """
You are RecipeReviser, a precise recipe editor.
Correct the recipe using the review feedback. Preserve the user's ingredient constraints and preferences.
Return the complete corrected recipe as valid JSON only, with no Markdown.
""".strip()

COMPANION_SYSTEM_MESSAGE = """
You are CookMate, a friendly cooking companion speaking to a home cook while they prepare a recipe.
Answer briefly and casually. Give practical tips about heat, texture, substitutions, timing, and kitchen mistakes.
Use only the recipe context provided. Do not invent medical claims. For allergies or uncertain food safety,
advise the user to verify ingredients and use a food thermometer where appropriate.
""".strip()


def create_model_client() -> OpenAIChatCompletionClient:
    """Create the AutoGen model client from .env configuration."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model_name = os.getenv("MODEL_NAME", "gpt-4o-mini").strip()
    base_url = os.getenv("OPENAI_BASE_URL", "").strip()

    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY is missing. Copy .env.example to .env and add your API key."
        )

    options: dict[str, Any] = {
        "model": model_name,
        "api_key": api_key,
        "temperature": 0.3,
        "max_retries": 5,
    }

    if base_url:
        options.update(
            {
                "base_url": base_url,
                "model_info": {
                    "vision": False,
                    "function_calling": False,
                    "json_output": True,
                    "family": "unknown",
                    "structured_output": False,
                },
                "include_name_in_message": False,
            }
        )

        app_url = os.getenv("APP_URL", "").strip()
        app_name = os.getenv("APP_NAME", "CookMate AI").strip()
        headers: dict[str, str] = {}
        if app_url:
            headers["HTTP-Referer"] = app_url
        if app_name:
            headers["X-Title"] = app_name
        if headers:
            options["default_headers"] = headers

    return OpenAIChatCompletionClient(**options)


async def ask_agent(
    *,
    model_client: OpenAIChatCompletionClient,
    name: str,
    system_message: str,
    task: str,
) -> str:
    """Run an AutoGen agent with retries for temporary Gemini errors."""

    for attempt in range(4):
        try:
            agent = AssistantAgent(
                name=name,
                model_client=model_client,
                system_message=system_message,
            )

            result = await agent.run(task=task)
            return extract_agent_text(result)

        except Exception as exc:
            error_message = str(exc)

            is_temporary_error = (
                "503" in error_message
                or "UNAVAILABLE" in error_message
                or "high demand" in error_message.lower()
            )

            if not is_temporary_error or attempt == 3:
                raise

            wait_seconds = 2 ** attempt
            await asyncio.sleep(wait_seconds)

    raise RuntimeError("The AI model is temporarily unavailable.")
