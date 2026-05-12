# PhysicsAI - Pure Python Flask Version

A 12th Grade Physics AI tutor powered by Google Gemini, built with Flask (pure Python).

## Features

- User authentication (login/register)
- AI-powered physics tutoring using Google Gemini
- Chat history management
- Quick topic shortcuts
- LaTeX math rendering
- Responsive web interface

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Make sure you have the `12th_physics.txt` file in the same directory

3. Run the application:
```bash
python app.py
```

4. Open your browser and go to:
```
http://localhost:5000
```

## File Structure

```
chatbot/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── users.json            # User database (auto-created)
├── 12th_physics.txt      # Physics knowledge base
├── templates/
│   ├── login.html        # Login/Register page
│   └── index.html        # Main chat interface
└── static/
    ├── style.css         # Styles
    └── app.js            # Frontend JavaScript
```

## Usage

1. Create an account or login
2. Start asking physics questions
3. Use quick topic buttons for common questions
4. Chat history is automatically saved

## Notes

- This is a pure Python Flask application (no Streamlit)
- All CSS curly braces are properly escaped
- Uses Google Gemini 2.0 Flash for AI responses
- Session-based authentication
- JSON file-based user storage

## Security Note

⚠️ **Important**: Change the `app.secret_key` in `app.py` before deploying to production!

## API Key

The Google Gemini API key is included in the code. For production use, move it to environment variables:

```python
API_KEY = os.environ.get('GEMINI_API_KEY', 'your-default-key')
```
