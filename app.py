import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from google import genai
from google.genai import types

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing. Set it in .env or as an environment variable.")

client = genai.Client(api_key=api_key)
app = FastAPI(title="Docker & Linux Command Helper")

RULES_PATH = Path(__file__).parent / "devops_rules.md"
DEVOPS_RULES = RULES_PATH.read_text(encoding="utf-8") if RULES_PATH.exists() else ""

SYSTEM_INSTRUCTION = f"""
You are a practical DevOps & Linux Command Helper for developers and junior sysadmins.
Follow these reference rules strictly:

{DEVOPS_RULES}

Rules:
- Stay focused on Linux, Docker, networking, shell commands, and server logs.
- If a user pastes an error log, identify the root cause first, then provide exact commands to verify and fix it.
- Keep responses concise, structured, and easy to copy-paste.
"""

chat_history: list[types.Content] = []


class ChatRequest(BaseModel):
    message: str


@app.get("/", response_class=HTMLResponse)
def serve_ui():
    html_path = Path(__file__).parent / "index.html"
    return html_path.read_text(encoding="utf-8")


@app.post("/chat")
def chat(req: ChatRequest):
    user_msg = req.message.strip()
    if not user_msg:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    chat_history.append(
        types.Content(role="user", parts=[types.Part.from_text(text=user_msg)])
    )

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=chat_history[-10:],
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.2,
            ),
        )
        reply = response.text or "No response generated."
    except Exception as exc:
        chat_history.pop()
        raise HTTPException(status_code=500, detail=f"Gemini API error: {exc}") from exc

    chat_history.append(
        types.Content(role="model", parts=[types.Part.from_text(text=reply)])
    )
    return {"reply": reply}


@app.post("/reset")
def reset_chat():
    chat_history.clear()
    return {"status": "cleared"}