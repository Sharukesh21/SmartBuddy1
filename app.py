from flask import Flask, render_template, request, jsonify, session, redirect, url_for, Response, stream_with_context
import google.generativeai as genai
import json
import hashlib
import os
import uuid
import random
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'physicsai-secret-key-2024'

USERS_FILE = "users.json"
KB_FILE = "12th_physics.txt"
API_KEY = "AIzaSyDfM6CLYk9R7dy9fr1ex8S1_SE21VmRtFE"

genai.configure(api_key=API_KEY)

DAILY_TIPS = [
    "Electric field lines never cross each other!",
    "Current flows from high to low potential, but electrons flow opposite.",
    "A moving charge creates a magnetic field perpendicular to its motion.",
    "Lenz's law: Nature always opposes change in magnetic flux.",
    "Interference requires coherent sources with constant phase difference.",
    "Photons have zero rest mass but carry momentum p = h/λ.",
    "In semiconductors, holes move opposite to electron flow.",
    "Gauss's law is most useful for symmetric charge distributions.",
    "Kirchhoff's laws are based on conservation of charge and energy.",
    "The photoelectric effect proves light has particle nature.",
    "In a series circuit, current is the same through all components.",
    "Capacitors block DC but allow AC to pass through.",
    "The speed of light in vacuum is approximately 3×10⁸ m/s.",
    "Magnetic force does no work on a moving charge.",
    "Total internal reflection occurs when angle exceeds critical angle.",
]

FORMULA_SHEET = {
    "Electrostatics": [
        ("Coulomb's Law", "F = kq₁q₂/r²"),
        ("Electric Field", "E = F/q = kQ/r²"),
        ("Electric Potential", "V = kQ/r"),
        ("Capacitance", "C = Q/V"),
        ("Energy in Capacitor", "U = ½CV²"),
    ],
    "Current Electricity": [
        ("Ohm's Law", "V = IR"),
        ("Power", "P = VI = I²R = V²/R"),
        ("Series Resistance", "R = R₁ + R₂ + R₃"),
        ("Parallel Resistance", "1/R = 1/R₁ + 1/R₂"),
    ],
    "Magnetism": [
        ("Lorentz Force", "F = q(v × B)"),
        ("Magnetic Field (Wire)", "B = μ₀I/2πr"),
        ("Force on Wire", "F = BIL sinθ"),
    ],
    "EM Induction": [
        ("Faraday's Law", "ε = -dΦ/dt"),
        ("Motional EMF", "ε = Bvl"),
        ("Energy in Inductor", "U = ½LI²"),
    ],
    "Modern Physics": [
        ("Photoelectric Effect", "E = hν = φ + KE"),
        ("de Broglie", "λ = h/p = h/mv"),
        ("Energy-Mass", "E = mc²"),
        ("Bohr Energy", "Eₙ = -13.6/n² eV"),
    ],
}

# ── DB helpers ────────────────────────────────────────────────

def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def register_user(username, password):
    users = load_users()
    if username in users:
        return False, "Username already exists."
    users[username] = {
        "password": hash_pw(password),
        "history": [],
        "bookmarks": [],
        "stats": {"total_questions": 0, "topics": {}}
    }
    save_users(users)
    return True, "Account created!"

def login_user(username, password):
    users = load_users()
    if username not in users:
        return False, "Username not found."
    if users[username]["password"] != hash_pw(password):
        return False, "Incorrect password."
    # Migrate old users
    changed = False
    for field, default in [("history", []), ("bookmarks", []), ("stats", {"total_questions": 0, "topics": {}})]:
        if field not in users[username]:
            users[username][field] = default
            changed = True
    if changed:
        save_users(users)
    return True, "Welcome back!"

def save_chat_history(username, chat_id, title, messages):
    users = load_users()
    history = users[username].get("history", [])
    found = False
    for chat in history:
        if chat["id"] == chat_id:
            chat["messages"] = messages
            chat["title"] = title
            chat["updated_at"] = datetime.now().isoformat()
            found = True
            break
    if not found:
        history.insert(0, {
            "id": chat_id,
            "title": title,
            "messages": messages,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        })
    users[username]["history"] = history
    save_users(users)

def add_bookmark(username, role, content):
    users = load_users()
    bookmarks = users[username].get("bookmarks", [])
    for b in bookmarks:
        if b["content"] == content:
            return False
    bookmarks.insert(0, {
        "id": str(uuid.uuid4()),
        "role": role,
        "content": content,
        "bookmarked_at": datetime.now().isoformat()
    })
    users[username]["bookmarks"] = bookmarks
    save_users(users)
    return True

def update_stats(username, topic=None):
    users = load_users()
    stats = users[username].get("stats", {"total_questions": 0, "topics": {}})
    stats["total_questions"] = stats.get("total_questions", 0) + 1
    if topic:
        stats["topics"][topic] = stats["topics"].get(topic, 0) + 1
    users[username]["stats"] = stats
    save_users(users)

def get_kb():
    try:
        with open(KB_FILE, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "General 12th Grade Physics."

def build_model():
    kb = get_kb()
    prompt = f"""You are PhysicsAI, a professional and friendly Physics assistant for 12th Grade students.
Syllabus context:\n{kb}\n
Guidelines:
- Be clear, concise, and encouraging.
- Use LaTeX for math: $E=mc^2$ for inline, $$...$$ for block equations.
- Use markdown: **bold**, *italic*, ## headings, - bullet lists, `code`.
- Format answers with clear structure: definition, formula, explanation, example.
- For unrelated topics, politely redirect to physics.
- Always end with an encouraging note for students."""
    model = genai.GenerativeModel(model_name="gemini-2.5-flash", system_instruction=prompt)
    return model

# ── Routes ────────────────────────────────────────────────────

@app.route('/')
def index():
    if 'username' not in session:
        return redirect(url_for('login'))
    users = load_users()
    uname = session['username']
    stats = users.get(uname, {}).get("stats", {"total_questions": 0, "topics": {}})
    today_seed = int(datetime.now().strftime("%Y%m%d"))
    random.seed(today_seed)
    tip = random.choice(DAILY_TIPS)
    return render_template('index.html',
        username=uname,
        stats=stats,
        daily_tip=tip,
        formula_sheet=FORMULA_SHEET
    )

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.json
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        if not username or not password:
            return jsonify({'success': False, 'message': 'Please fill in all fields.'})
        ok, msg = login_user(username, password)
        if ok:
            session['username'] = username
        return jsonify({'success': ok, 'message': msg})
    return render_template('login.html')

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    password2 = data.get('password2', '').strip()
    if not username or not password or not password2:
        return jsonify({'success': False, 'message': 'Please fill in all fields.'})
    if len(password) < 6:
        return jsonify({'success': False, 'message': 'Password must be at least 6 characters.'})
    if password != password2:
        return jsonify({'success': False, 'message': 'Passwords do not match.'})
    ok, msg = register_user(username, password)
    return jsonify({'success': ok, 'message': msg})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/chat', methods=['POST'])
def chat():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    data = request.json
    message = data.get('message', '').strip()
    history = data.get('history', [])
    if not message:
        return jsonify({'success': False, 'message': 'Empty message'})
    try:
        model = build_model()
        # Rebuild history properly
        gemini_history = []
        for msg in history:
            role = "user" if msg['role'] == 'user' else "model"
            gemini_history.append({"role": role, "parts": [msg['content']]})
        chat_session = model.start_chat(history=gemini_history)
        response = chat_session.send_message(message)
        update_stats(session['username'])
        return jsonify({'success': True, 'response': response.text})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/quiz', methods=['POST'])
def quiz():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    data = request.json
    topic = data.get('topic', 'Physics')
    try:
        model = build_model()
        chat_session = model.start_chat(history=[])
        prompt = f"""Generate a multiple choice quiz question about {topic} for 12th grade physics.
Format your response as JSON exactly like this:
{{
  "question": "What is ...",
  "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
  "answer": "A",
  "explanation": "Because ..."
}}
Only return the JSON, nothing else."""
        response = chat_session.send_message(prompt)
        text = response.text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        quiz_data = json.loads(text.strip())
        return jsonify({'success': True, 'quiz': quiz_data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/explain_formula', methods=['POST'])
def explain_formula():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Not logged in'})
    data = request.json
    formula_name = data.get('name', '')
    formula = data.get('formula', '')
    try:
        model = build_model()
        chat_session = model.start_chat(history=[])
        response = chat_session.send_message(
            f"Explain the formula '{formula_name}': {formula} in simple terms for a 12th grade student. "
            f"Include: what each symbol means, when to use it, and a quick example."
        )
        return jsonify({'success': True, 'response': response.text})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/save_chat', methods=['POST'])
def save_chat():
    if 'username' not in session:
        return jsonify({'success': False})
    data = request.json
    save_chat_history(session['username'], data.get('chat_id'), data.get('title'), data.get('messages', []))
    return jsonify({'success': True})

@app.route('/get_history')
def get_history():
    if 'username' not in session:
        return jsonify({'success': False})
    users = load_users()
    history = users.get(session['username'], {}).get('history', [])
    return jsonify({'success': True, 'history': history[:15]})

@app.route('/get_bookmarks')
def get_bookmarks():
    if 'username' not in session:
        return jsonify({'success': False})
    users = load_users()
    bookmarks = users.get(session['username'], {}).get('bookmarks', [])
    return jsonify({'success': True, 'bookmarks': bookmarks})

@app.route('/add_bookmark', methods=['POST'])
def add_bookmark_route():
    if 'username' not in session:
        return jsonify({'success': False})
    data = request.json
    added = add_bookmark(session['username'], data.get('role'), data.get('content'))
    return jsonify({'success': True, 'added': added})

@app.route('/delete_bookmark', methods=['POST'])
def delete_bookmark():
    if 'username' not in session:
        return jsonify({'success': False})
    data = request.json
    bid = data.get('id')
    users = load_users()
    uname = session['username']
    users[uname]['bookmarks'] = [b for b in users[uname].get('bookmarks', []) if b['id'] != bid]
    save_users(users)
    return jsonify({'success': True})

@app.route('/get_stats')
def get_stats():
    if 'username' not in session:
        return jsonify({'success': False})
    users = load_users()
    stats = users.get(session['username'], {}).get('stats', {"total_questions": 0, "topics": {}})
    return jsonify({'success': True, 'stats': stats})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
