"""LangGraph workflow that coordinates the AutoGen recipe agents."""

from __future__ import annotations

import json
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from agents import (
    COMPANION_SYSTEM_MESSAGE,
    PLANNER_SYSTEM_MESSAGE,
    REVIEWER_SYSTEM_MESSAGE,
    REVISER_SYSTEM_MESSAGE,
    ask_agent,
    create_model_client,
)
from utils import normalize_recipe, parse_json_response


class RecipeState(TypedDict, total=False):
    ingredients: str
    servings: int
    cuisine: str
    dietary_preferences: str
    max_time_minutes: int
    skill_level: str
    allow_pantry_staples: bool
    recipe: dict[str, Any]
    review: dict[str, Any]
    review_notes: list[str]
    _model_client: Any


RECIPE_JSON_SHAPE = """
{
  "title": "Recipe name",
  "description": "One short description",
  "servings": 2,
  "prep_time_minutes": 10,
  "cook_time_minutes": 20,
  "total_time_minutes": 30,
  "ingredients": [
    {"item": "ingredient name", "amount": "exact amount", "notes": "optional preparation note"}
  ],
  "steps": [
    {
      "step_number": 1,
      "start_minute": 0,
      "title": "Short step title",
      "ingredients_to_add": [
        {"item": "ingredient name", "amount": "amount added in this step"}
      ],
      "instruction": "Clear instruction",
      "heat": "low, medium, high, off, or not applicable",
      "duration_seconds": 120,
      "wait_activity": "Friendly useful action or topic while waiting",
      "tip": "One practical cooking tip"
    }
  ],
  "allergy_warning": ["warning when relevant"],
  "food_safety_notes": ["food-safety note when relevant"]
}
""".strip()


def _user_constraints(state: RecipeState) -> str:
    pantry_rule = (
        "Basic pantry staples such as salt, water, and cooking oil are allowed."
        if state.get("allow_pantry_staples", True)
        else "Do not add any ingredient that the user did not list."
    )
    return f"""
User ingredients: {state.get('ingredients', '')}
Servings: {state.get('servings', 2)}
Preferred cuisine: {state.get('cuisine', 'Any')}
Dietary preferences or restrictions: {state.get('dietary_preferences', 'None')}
Maximum total time: {state.get('max_time_minutes', 45)} minutes
Cooking skill level: {state.get('skill_level', 'Beginner')}
Ingredient rule: {pantry_rule}
""".strip()


async def planner_node(state: RecipeState) -> dict[str, Any]:
    model_client = state["_model_client"]
    task = f"""
Create one complete, realistic recipe using these constraints:
{_user_constraints(state)}

Important rules:
1. Do not invent unlisted main ingredients.
2. Every ingredient must have an amount.
3. Every step must state exactly which ingredient amount is added at that step.
4. start_minute means the minute from the beginning of cooking when the step starts.
5. duration_seconds is the countdown timer for that step; use 0 only when no waiting is required.
6. Keep the full recipe within the requested maximum time.
7. Make the instructions suitable for a {state.get('skill_level', 'Beginner')} cook.
8. Return exactly this JSON shape:
{RECIPE_JSON_SHAPE}
""".strip()
    text = await ask_agent(
        model_client=model_client,
        name="recipe_planner",
        system_message=PLANNER_SYSTEM_MESSAGE,
        task=task,
    )
    return {"recipe": parse_json_response(text)}


async def reviewer_node(state: RecipeState) -> dict[str, Any]:
    model_client = state["_model_client"]
    task = f"""
Review the following generated recipe against the user's constraints.

USER CONSTRAINTS:
{_user_constraints(state)}

RECIPE:
{json.dumps(state.get('recipe', {}), ensure_ascii=False, indent=2)}

Return exactly this JSON shape:
{{
  "approved": true,
  "feedback": ["specific correction needed"],
  "summary": "one sentence review"
}}

Set approved to false if amounts, timing, food safety, dietary restrictions, or ingredient usage need correction.
""".strip()
    text = await ask_agent(
        model_client=model_client,
        name="safety_reviewer",
        system_message=REVIEWER_SYSTEM_MESSAGE,
        task=task,
    )
    review = parse_json_response(text)
    feedback = review.get("feedback", [])
    if isinstance(feedback, str):
        feedback = [feedback]
    if not isinstance(feedback, list):
        feedback = []
    review["feedback"] = [str(item) for item in feedback]
    review["approved"] = bool(review.get("approved", False))
    return {"review": review, "review_notes": review["feedback"]}


def route_after_review(state: RecipeState) -> Literal["revise", "finalize"]:
    return "finalize" if state.get("review", {}).get("approved") else "revise"


async def reviser_node(state: RecipeState) -> dict[str, Any]:
    model_client = state["_model_client"]
    task = f"""
Correct the recipe using the review feedback.

USER CONSTRAINTS:
{_user_constraints(state)}

CURRENT RECIPE:
{json.dumps(state.get('recipe', {}), ensure_ascii=False, indent=2)}

REVIEW FEEDBACK:
{json.dumps(state.get('review', {}), ensure_ascii=False, indent=2)}

Return the full corrected recipe using exactly this JSON shape:
{RECIPE_JSON_SHAPE}
""".strip()
    text = await ask_agent(
        model_client=model_client,
        name="recipe_reviser",
        system_message=REVISER_SYSTEM_MESSAGE,
        task=task,
    )
    return {"recipe": parse_json_response(text)}


def finalize_node(state: RecipeState) -> dict[str, Any]:
    recipe = dict(state.get("recipe", {}))
    recipe["review_notes"] = state.get("review_notes", [])
    return {"recipe": normalize_recipe(recipe)}


def build_recipe_graph() -> Any:
    builder = StateGraph(RecipeState)
    builder.add_node("plan", planner_node)
    builder.add_node("review", reviewer_node)
    builder.add_node("revise", reviser_node)
    builder.add_node("finalize", finalize_node)

    builder.add_edge(START, "plan")
    builder.add_edge("plan", "review")
    builder.add_conditional_edges(
        "review",
        route_after_review,
        {"revise": "revise", "finalize": "finalize"},
    )
    builder.add_edge("revise", "finalize")
    builder.add_edge("finalize", END)
    return builder.compile()


async def generate_recipe(
    *,
    ingredients: str,
    servings: int,
    cuisine: str,
    dietary_preferences: str,
    max_time_minutes: int,
    skill_level: str,
    allow_pantry_staples: bool,
) -> dict[str, Any]:
    """Execute the full LangGraph recipe workflow."""
    model_client = create_model_client()
    try:
        graph = build_recipe_graph()
        result = await graph.ainvoke(
            {
                "ingredients": ingredients,
                "servings": servings,
                "cuisine": cuisine,
                "dietary_preferences": dietary_preferences,
                "max_time_minutes": max_time_minutes,
                "skill_level": skill_level,
                "allow_pantry_staples": allow_pantry_staples,
                "_model_client": model_client,
            }
        )
        return result["recipe"]
    finally:
        await model_client.close()


async def ask_cooking_companion(
    *,
    recipe: dict[str, Any],
    current_step_index: int,
    chat_history: list[dict[str, str]],
    user_message: str,
) -> str:
    """Ask the AutoGen companion agent a contextual cooking question."""
    model_client = create_model_client()
    try:
        steps = recipe.get("steps", [])
        current_step = (
            steps[current_step_index]
            if isinstance(steps, list) and 0 <= current_step_index < len(steps)
            else {}
        )
        recent_history = chat_history[-8:]
        task = f"""
RECIPE CONTEXT:
{json.dumps(recipe, ensure_ascii=False, indent=2)}

CURRENT STEP:
{json.dumps(current_step, ensure_ascii=False, indent=2)}

RECENT CHAT:
{json.dumps(recent_history, ensure_ascii=False, indent=2)}

USER MESSAGE:
{user_message}

Reply in 2-5 friendly sentences. Be useful during the current cooking step.
""".strip()
        return await ask_agent(
            model_client=model_client,
            name="cooking_companion",
            system_message=COMPANION_SYSTEM_MESSAGE,
            task=task,
        )
    finally:
        await model_client.close()
