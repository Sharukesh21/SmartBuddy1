import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import google.generativeai as genai

app = FastAPI()

# Enable CORS for the Vite frontend (which usually runs on localhost:5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = "AIzaSyAiarEIGJ8H_9zthotfg9uRA4I-Rl9svEY"   # Existing API Key from stdbot.py
KB_FILE = "12th_physics.txt"

genai.configure(api_key=API_KEY)

# Global variable to store the chat session
# In a real production app, we would manage sessions per user, but for this demo a global chat is fine.
global_chat_session = None

def init_chat():
    global global_chat_session
    try:
        with open(KB_FILE, "r", encoding="utf-8") as f:
            kb = f.read()
    except FileNotFoundError:
        kb = "Syllabus not found."

    prompt = f"""
You are PhysicsAI, a strict and focused Physics Assistant for 12th Grade students.
Syllabus context (ONLY use this information):

{kb}

CRITICAL GUIDELINES:
1. You must ONLY answer questions using the information provided in the 'Syllabus context' above.
2. If a user asks about a topic, concept, or question NOT explicitly mentioned in the provided context, you must respond with: "I'm sorry, but that topic is not covered in my current syllabus database. I can only assist with topics found in the 12th Grade Physics Overview."
3. DO NOT use your general knowledge of physics. Remain "ignorant" of anything outside the provided text.
4. Use Markdown and LaTeX formatting for mathematical formulas (e.g., $E = mc^2$).
"""
    model = genai.GenerativeModel(
        model_name="gemini-2.5-flash",
        system_instruction=prompt,
    )
    global_chat_session = model.start_chat(history=[])

@app.on_event("startup")
async def startup_event():
    init_chat()

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    reply: str

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    if not global_chat_session:
        raise HTTPException(status_code=500, detail="Chat session not initialized")
    
    try:
        response = global_chat_session.send_message(req.message)
        return ChatResponse(reply=response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/clear")
async def clear_chat():
    init_chat()
    return {"status": "Chat cleared"}
