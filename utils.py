"""Utility helpers for parsing and validating AI-generated recipe data."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any


def extract_agent_text(task_result: Any) -> str:
    """Return the last non-empty text content from an AutoGen TaskResult."""
    messages = getattr(task_result, "messages", [])
    for message in reversed(messages):
        content = getattr(message, "content", None)
        if isinstance(content, str) and content.strip():
            return content.strip()
        if isinstance(content, list):
            text_parts: list[str] = []
            for part in content:
                if isinstance(part, str):
                    text_parts.append(part)
                elif isinstance(part, dict) and isinstance(part.get("text"), str):
                    text_parts.append(part["text"])
                elif hasattr(part, "text"):
                    text_parts.append(str(part.text))
            if text_parts:
                return "\n".join(text_parts).strip()
    raise ValueError("The agent returned no readable text.")


def parse_json_response(text: str) -> dict[str, Any]:
    """Extract a JSON object even when the model wraps it in Markdown fences."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("The AI response did not contain a valid JSON object.")

    try:
        value = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"The AI returned malformed JSON: {exc}") from exc

    if not isinstance(value, dict):
        raise ValueError("The AI response must be a JSON object.")
    return value


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def normalize_recipe(recipe: dict[str, Any]) -> dict[str, Any]:
    """Normalize the generated recipe so the Streamlit UI can render it safely."""
    normalized = dict(recipe)
    normalized["title"] = str(normalized.get("title") or "AI Generated Recipe")
    normalized["description"] = str(normalized.get("description") or "")
    normalized["servings"] = max(1, _safe_int(normalized.get("servings"), 1))

    ingredients = normalized.get("ingredients")
    if not isinstance(ingredients, list):
        ingredients = []

    clean_ingredients: list[dict[str, str]] = []
    for item in ingredients:
        if isinstance(item, str):
            clean_ingredients.append({"item": item, "amount": "as needed", "notes": ""})
        elif isinstance(item, dict):
            name = str(item.get("item") or item.get("name") or "Ingredient")
            amount = str(item.get("amount") or item.get("quantity") or "as needed")
            notes = str(item.get("notes") or "")
            clean_ingredients.append({"item": name, "amount": amount, "notes": notes})
    normalized["ingredients"] = clean_ingredients

    steps = normalized.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("The generated recipe contains no cooking steps.")

    clean_steps: list[dict[str, Any]] = []
    cumulative_seconds = 0
    for index, raw_step in enumerate(steps, start=1):
        step = raw_step if isinstance(raw_step, dict) else {"instruction": str(raw_step)}
        duration_seconds = max(0, _safe_int(step.get("duration_seconds"), 0))
        default_start = cumulative_seconds / 60
        start_minute = max(0.0, _safe_float(step.get("start_minute"), default_start))

        additions = step.get("ingredients_to_add")
        if not isinstance(additions, list):
            additions = []
        clean_additions: list[dict[str, str]] = []
        for addition in additions:
            if isinstance(addition, str):
                clean_additions.append({"item": addition, "amount": "as needed"})
            elif isinstance(addition, dict):
                clean_additions.append(
                    {
                        "item": str(addition.get("item") or addition.get("name") or "Ingredient"),
                        "amount": str(addition.get("amount") or addition.get("quantity") or "as needed"),
                    }
                )

        clean_step = {
            "step_number": index,
            "start_minute": round(start_minute, 1),
            "title": str(step.get("title") or f"Step {index}"),
            "ingredients_to_add": clean_additions,
            "instruction": str(step.get("instruction") or "Follow this cooking step."),
            "heat": str(step.get("heat") or "as required"),
            "duration_seconds": duration_seconds,
            "wait_activity": str(
                step.get("wait_activity")
                or "Keep an eye on the food and prepare the next ingredient."
            ),
            "tip": str(step.get("tip") or "Taste and adjust carefully."),
        }
        clean_steps.append(clean_step)
        cumulative_seconds = max(
            cumulative_seconds,
            int(start_minute * 60) + duration_seconds,
        )

    normalized["steps"] = clean_steps
    normalized["prep_time_minutes"] = max(
        0, _safe_int(normalized.get("prep_time_minutes"), 0)
    )
    normalized["cook_time_minutes"] = max(
        1,
        _safe_int(
            normalized.get("cook_time_minutes"),
            max(1, round(cumulative_seconds / 60)),
        ),
    )
    normalized["total_time_minutes"] = max(
        normalized["cook_time_minutes"],
        _safe_int(
            normalized.get("total_time_minutes"),
            normalized["prep_time_minutes"] + normalized["cook_time_minutes"],
        ),
    )

    for key in ("allergy_warning", "food_safety_notes", "review_notes"):
        value = normalized.get(key, [])
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, list):
            value = []
        normalized[key] = [str(item) for item in value if str(item).strip()]

    return normalized


def recipe_fingerprint(recipe: dict[str, Any]) -> str:
    payload = json.dumps(recipe, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:12]


def format_seconds(total_seconds: int) -> str:
    total_seconds = max(0, int(total_seconds))
    minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"
