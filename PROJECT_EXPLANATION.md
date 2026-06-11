# CookMate AI — Simple Project Explanation

## What the project does

The user enters ingredients such as eggs, onion, and tomatoes. CookMate AI generates a recipe that explains:

- what dish can be prepared;
- the amount of every ingredient;
- the minute at which each ingredient should be added;
- the heat level;
- how long each step should take;
- a live timer for the current step;
- cooking tips and friendly chat while the user waits.

## Why this is a Generative AI project

The recipe is not selected from a fixed database. An LLM generates a new recipe based on the user's ingredients, time limit, servings, cuisine, skill level, and dietary restrictions.

## How AutoGen is used

AutoGen creates specialized AI agents:

1. **Recipe Planner** — generates the first recipe.
2. **Safety Reviewer** — checks ingredient amounts, timing, restrictions, and food safety.
3. **Recipe Reviser** — corrects the recipe when the reviewer rejects it.
4. **Cooking Companion** — answers the user's questions during cooking.

## How LangGraph is used

LangGraph controls the order of execution:

```text
User input
   ↓
Recipe Planner
   ↓
Safety Reviewer
   ├── Approved ──→ Finalize recipe
   └── Rejected ──→ Recipe Reviser ──→ Finalize recipe
```

This makes the project more reliable than directly sending one prompt to an LLM.

## How Streamlit is used

Streamlit creates the visible web application. It shows the form, recipe, timeline, timer, JSON output, and cooking chat.
