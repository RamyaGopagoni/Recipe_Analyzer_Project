"""Streamlit user interface for CookMate AI."""

from __future__ import annotations

import asyncio
import json
import math
import time
from typing import Any

import streamlit as st

from utils import format_seconds, recipe_fingerprint
from workflow import ask_cooking_companion, generate_recipe

st.set_page_config(
    page_title="CookMate AI",
    page_icon="🍳",
    layout="wide",
)

st.markdown(
    """
<style>
.block-container {padding-top: 1.5rem; padding-bottom: 3rem;}
.recipe-card {padding: 1rem; border: 1px solid rgba(128,128,128,.25); border-radius: 14px; margin-bottom: .75rem;}
.small-note {font-size: .9rem; opacity: .8;}
.timer-text {font-size: 2.8rem; font-weight: 700; text-align: center;}
</style>
""",
    unsafe_allow_html=True,
)


def run_async(coroutine: Any) -> Any:
    """Run an async AutoGen/LangGraph call from Streamlit's synchronous script."""
    return asyncio.run(coroutine)


def initialize_state() -> None:
    defaults = {
        "recipe": None,
        "chat_messages": [],
        "current_step_index": 0,
        "timer_recipe_id": None,
        "timer_remaining": 0,
        "timer_running": False,
        "timer_end_time": None,
        "timer_notified": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_timer_for_step(recipe: dict[str, Any], step_index: int) -> None:
    steps = recipe.get("steps", [])
    duration = int(steps[step_index].get("duration_seconds", 0)) if steps else 0
    st.session_state.current_step_index = step_index
    st.session_state.timer_remaining = max(0, duration)
    st.session_state.timer_running = False
    st.session_state.timer_end_time = None
    st.session_state.timer_notified = False


def sync_recipe_timer(recipe: dict[str, Any]) -> None:
    fingerprint = recipe_fingerprint(recipe)
    if st.session_state.timer_recipe_id != fingerprint:
        st.session_state.timer_recipe_id = fingerprint
        reset_timer_for_step(recipe, 0)
        st.session_state.chat_messages = [
            {
                "role": "assistant",
                "content": (
                    "Hi! I’ll cook along with you. Ask me about substitutions, heat, "
                    "texture, timing, or what to prepare while the timer is running."
                ),
            }
        ]


def ingredient_text(additions: list[dict[str, str]]) -> str:
    if not additions:
        return "No new ingredient in this step"
    return ", ".join(
        f"{item.get('amount', 'as needed')} {item.get('item', 'ingredient')}"
        for item in additions
    )


def render_overview(recipe: dict[str, Any]) -> None:
    st.subheader(recipe["title"])
    if recipe.get("description"):
        st.write(recipe["description"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Servings", recipe.get("servings", 1))
    c2.metric("Prep", f"{recipe.get('prep_time_minutes', 0)} min")
    c3.metric("Cook", f"{recipe.get('cook_time_minutes', 0)} min")
    c4.metric("Total", f"{recipe.get('total_time_minutes', 0)} min")

    st.markdown("#### Ingredients")
    for item in recipe.get("ingredients", []):
        note = f" — {item['notes']}" if item.get("notes") else ""
        st.markdown(f"- **{item['amount']} {item['item']}**{note}")

    warnings = recipe.get("allergy_warning", [])
    safety = recipe.get("food_safety_notes", [])
    if warnings:
        st.warning("**Allergy check:** " + " ".join(warnings))
    if safety:
        st.info("**Food safety:** " + " ".join(safety))


def render_timeline(recipe: dict[str, Any]) -> None:
    st.markdown("### Ingredient and cooking timeline")
    for step in recipe.get("steps", []):
        with st.container(border=True):
            left, right = st.columns([1, 4])
            with left:
                st.metric("Start", f"{step['start_minute']:g} min")
                st.caption(f"Timer: {format_seconds(step['duration_seconds'])}")
            with right:
                st.markdown(f"#### {step['step_number']}. {step['title']}")
                st.markdown(f"**Add:** {ingredient_text(step['ingredients_to_add'])}")
                st.write(step["instruction"])
                st.caption(f"Heat: {step['heat']} · Tip: {step['tip']}")


def render_timer(recipe: dict[str, Any]) -> None:
    steps = recipe["steps"]
    index = min(st.session_state.current_step_index, len(steps) - 1)
    step = steps[index]

    st.markdown(f"### Step {index + 1} of {len(steps)}: {step['title']}")
    st.markdown(f"**At minute {step['start_minute']:g}, add:** {ingredient_text(step['ingredients_to_add'])}")
    st.write(step["instruction"])
    st.info(f"While you wait: {step['wait_activity']}")
    st.caption(f"Cooking tip: {step['tip']} · Heat: {step['heat']}")

    nav1, nav2, nav3 = st.columns([1, 1, 3])
    if nav1.button("← Previous", disabled=index == 0, use_container_width=True):
        reset_timer_for_step(recipe, index - 1)
        st.rerun()
    if nav2.button("Next →", disabled=index == len(steps) - 1, use_container_width=True):
        reset_timer_for_step(recipe, index + 1)
        st.rerun()
    nav3.progress((index + 1) / len(steps), text=f"Recipe progress: step {index + 1} of {len(steps)}")

    run_every = "1s" if st.session_state.timer_running else None

    @st.fragment(run_every=run_every)
    def timer_panel() -> None:
        now = time.time()
        if st.session_state.timer_running and st.session_state.timer_end_time:
            remaining = max(0, math.ceil(st.session_state.timer_end_time - now))
            st.session_state.timer_remaining = remaining
            if remaining == 0:
                st.session_state.timer_running = False
                st.session_state.timer_end_time = None
                if not st.session_state.timer_notified:
                    st.session_state.timer_notified = True
                    st.toast("Timer finished! Check the food and continue when ready.", icon="⏰")
                st.rerun()

        duration = max(0, int(step.get("duration_seconds", 0)))
        remaining = max(0, int(st.session_state.timer_remaining))
        st.markdown(
            f'<div class="timer-text">{format_seconds(remaining)}</div>',
            unsafe_allow_html=True,
        )
        if duration:
            elapsed_ratio = min(1.0, max(0.0, (duration - remaining) / duration))
            st.progress(elapsed_ratio)
        else:
            st.caption("This step does not require a countdown.")

        b1, b2, b3 = st.columns(3)
        if b1.button(
            "▶ Start",
            disabled=st.session_state.timer_running or duration == 0,
            use_container_width=True,
            key=f"start_{index}",
        ):
            if remaining <= 0:
                remaining = duration
                st.session_state.timer_remaining = duration
            st.session_state.timer_end_time = time.time() + remaining
            st.session_state.timer_running = True
            st.session_state.timer_notified = False
            st.rerun()

        if b2.button(
            "⏸ Pause",
            disabled=not st.session_state.timer_running,
            use_container_width=True,
            key=f"pause_{index}",
        ):
            if st.session_state.timer_end_time:
                st.session_state.timer_remaining = max(
                    0, math.ceil(st.session_state.timer_end_time - time.time())
                )
            st.session_state.timer_running = False
            st.session_state.timer_end_time = None
            st.rerun()

        if b3.button("↺ Reset", use_container_width=True, key=f"reset_{index}"):
            st.session_state.timer_remaining = duration
            st.session_state.timer_running = False
            st.session_state.timer_end_time = None
            st.session_state.timer_notified = False
            st.rerun()

    timer_panel()


def render_chat(recipe: dict[str, Any]) -> None:
    st.markdown("### Talk to your cooking companion")
    st.caption("Try: “Can I reduce the spice?”, “How do I know it is cooked?”, or “What can I prepare next?”")

    for message in st.session_state.chat_messages:
        with st.chat_message(message["role"]):
            st.write(message["content"])

    prompt = st.chat_input("Ask CookMate while you cook...")
    if prompt:
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        with st.chat_message("assistant"):
            with st.spinner("CookMate is thinking..."):
                try:
                    response = run_async(
                        ask_cooking_companion(
                            recipe=recipe,
                            current_step_index=st.session_state.current_step_index,
                            chat_history=st.session_state.chat_messages,
                            user_message=prompt,
                        )
                    )
                except Exception as exc:  # Streamlit should show a friendly message.
                    response = f"I could not answer because of this error: {exc}"
                st.write(response)
        st.session_state.chat_messages.append({"role": "assistant", "content": response})


def render_recipe(recipe: dict[str, Any]) -> None:
    sync_recipe_timer(recipe)
    overview_tab, timeline_tab, cook_tab, chat_tab, json_tab = st.tabs(
        ["Recipe", "Timeline", "Cooking Mode", "Companion Chat", "JSON Output"]
    )
    with overview_tab:
        render_overview(recipe)
    with timeline_tab:
        render_timeline(recipe)
    with cook_tab:
        render_timer(recipe)
    with chat_tab:
        render_chat(recipe)
    with json_tab:
        st.download_button(
            "Download recipe JSON",
            data=json.dumps(recipe, indent=2, ensure_ascii=False),
            file_name="cookmate_recipe.json",
            mime="application/json",
        )
        st.json(recipe)


initialize_state()

st.title("🍳 CookMate AI")
st.write("An agentic recipe generator, step timer, and friendly cooking companion built with AutoGen, LangGraph, and Streamlit.")
st.caption("AI recipes can contain mistakes. Always verify allergies, ingredient labels, and safe cooking temperatures.")

with st.sidebar:
    st.header("How it works")
    st.markdown(
        """
1. **Recipe Planner** creates a timed recipe.  
2. **Safety Reviewer** checks amounts, timing, and safety.  
3. **Recipe Reviser** fixes rejected recipes.  
4. **Cooking Companion** chats during cooking.  
5. **LangGraph** controls the agent flow.
"""
    )
    if st.button("Clear recipe and start again", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

with st.form("recipe_form"):
    ingredients = st.text_area(
        "Ingredients you want to use",
        placeholder="Example: 2 eggs, 1 onion, 2 tomatoes, coriander, chilli powder",
        height=120,
    )
    c1, c2, c3 = st.columns(3)
    servings = c1.number_input("Servings", min_value=1, max_value=12, value=2)
    max_time = c2.number_input("Maximum time (minutes)", min_value=10, max_value=180, value=40)
    skill_level = c3.selectbox("Skill level", ["Beginner", "Intermediate", "Advanced"])

    c4, c5 = st.columns(2)
    cuisine = c4.text_input("Cuisine preference", value="Indian or any suitable cuisine")
    dietary = c5.text_input("Dietary restrictions", value="None")
    allow_staples = st.checkbox(
        "Allow basic pantry staples such as salt, water, and cooking oil",
        value=True,
    )
    submitted = st.form_submit_button("Generate my recipe", type="primary", use_container_width=True)

if submitted:
    if not ingredients.strip():
        st.error("Please enter at least one ingredient.")
    else:
        with st.status("Running the AutoGen agents through the LangGraph workflow...", expanded=True) as status:
            st.write("Recipe Planner is creating amounts, steps, and timings...")
            try:
                recipe = run_async(
                    generate_recipe(
                        ingredients=ingredients.strip(),
                        servings=int(servings),
                        cuisine=cuisine.strip() or "Any",
                        dietary_preferences=dietary.strip() or "None",
                        max_time_minutes=int(max_time),
                        skill_level=skill_level,
                        allow_pantry_staples=allow_staples,
                    )
                )
                st.session_state.recipe = recipe
                status.update(label="Recipe generated and reviewed successfully.", state="complete")
            except Exception as exc:
                status.update(label="Recipe generation failed.", state="error")
                st.error(str(exc))

if st.session_state.recipe:
    st.divider()
    render_recipe(st.session_state.recipe)
