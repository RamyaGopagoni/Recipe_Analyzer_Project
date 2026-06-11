# 🍳 CookMate AI

CookMate AI is an agentic recipe generator and cooking companion built for a Generative AI class project.

The user enters available ingredients and preferences. The application generates a recipe with exact amounts, a minute-by-minute ingredient timeline, step timers, safety notes, and a friendly cooking chat.

> The word **“screenbid”** was interpreted as **Streamlit**, the Python framework used to build the app screen.

## Main technologies

- **AutoGen** — creates the Recipe Planner, Safety Reviewer, Recipe Reviser, and Cooking Companion agents.
- **LangGraph** — controls the workflow and decides whether a reviewed recipe must be revised.
- **Streamlit** — provides the form, recipe display, timeline, live timer, chat, and JSON download.
- **OpenAI-compatible LLM API** — supplies the generative model used by AutoGen.

## Workflow

```mermaid
flowchart TD
    A[User enters ingredients] --> B[AutoGen Recipe Planner]
    B --> C[AutoGen Safety Reviewer]
    C -->|Approved| E[Normalize and finalize recipe]
    C -->|Rejected| D[AutoGen Recipe Reviser]
    D --> E
    E --> F[Streamlit recipe, timeline and timer]
    F --> G[AutoGen Cooking Companion chat]
```

## Project structure

```text
cookmate-ai/
├── app.py                  # Streamlit interface and live timer
├── agents.py               # AutoGen agents and model client
├── workflow.py             # LangGraph nodes, edges, and routing
├── utils.py                # JSON parsing and recipe validation
├── requirements.txt        # Python dependencies
├── .env.example            # API configuration template
├── .gitignore              # Prevents secrets and local files from being pushed
├── sample_output.json      # Example generated result
└── PROJECT_EXPLANATION.md  # Simple explanation for presentation
```

# Run the project in VS Code on Windows

## 1. Install Python

Install Python **3.11 or 3.12** and select **Add Python to PATH** during installation. AutoGen requires Python 3.10 or newer.

Check it in the VS Code terminal:

```powershell
python --version
```

If `python` does not work, try:

```powershell
py --version
```

## 2. Open the project

Extract the ZIP file and open the `cookmate-ai` folder in VS Code.

Open **Terminal → New Terminal**.

## 3. Create a virtual environment

```powershell
py -m venv .venv
```

Activate it:

```powershell
.venv\Scripts\activate
```

When activation works, `(.venv)` appears at the beginning of the terminal line.

## 4. Install the packages

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Create the `.env` file

In PowerShell:

```powershell
Copy-Item .env.example .env
```

Open `.env` and add your API key.

### Recommended OpenAI configuration

```env
OPENAI_API_KEY=your_real_key
MODEL_NAME=gpt-4o-mini
OPENAI_BASE_URL=
```

### Optional OpenRouter configuration

```env
OPENAI_API_KEY=sk-or-v1-your-key
MODEL_NAME=openai/gpt-4o-mini
OPENAI_BASE_URL=https://openrouter.ai/api/v1
APP_URL=http://localhost:8501
APP_NAME=CookMate AI
```

Do not upload the `.env` file to GitHub. It is already included in `.gitignore`.

## 6. Run the application

```powershell
streamlit run app.py
```

The browser should open at:

```text
http://localhost:8501
```

To stop the app, click the terminal and press `Ctrl + C`.

# How to produce an output

1. Enter ingredients, for example:

```text
3 eggs, 1 onion, 2 tomatoes, coriander, chilli powder
```

2. Choose servings, maximum time, skill level, cuisine, and dietary restrictions.
3. Click **Generate my recipe**.
4. Open the **Timeline** tab to see what amount is added and at what minute.
5. Open **Cooking Mode** and click **Start** for the current step timer.
6. Open **Companion Chat** and ask questions while cooking.
7. Open **JSON Output** to view or download the complete structured result.

A sample result is available in `sample_output.json`.

# Push the project to GitHub

## 1. Create an empty repository

On GitHub, create a new repository named:

```text
cookmate-ai
```

Do not add a README, `.gitignore`, or license on GitHub because these files already exist locally.

## 2. Run these commands in the VS Code terminal

```powershell
git init
git add .
git commit -m "Initial commit: CookMate AI"
git branch -M main
git remote add origin https://github.com/Nehanambaru/cookmate-ai.git
git push -u origin main
```

If Git asks you to sign in, complete the browser login.

## 3. Later changes

Whenever you modify the project:

```powershell
git add .
git commit -m "Improve recipe workflow"
git push
```

# Common errors

## `OPENAI_API_KEY is missing`

Create `.env`, add the key, save the file, stop the app with `Ctrl + C`, and run it again.

## `streamlit is not recognized`

Activate the virtual environment and use:

```powershell
python -m streamlit run app.py
```

## `ModuleNotFoundError`

Run:

```powershell
pip install -r requirements.txt
```

Make sure the selected VS Code Python interpreter is `.venv\Scripts\python.exe`.

## Model or API error with OpenRouter

Check that the model name exists in your OpenRouter account and that the key has access to it. OpenAI-compatible providers can differ slightly from the official OpenAI API.

# Safety note

This is an educational project. AI-generated recipes can contain mistakes. Users should verify allergies, ingredient labels, safe internal temperatures, and food doneness before eating.
