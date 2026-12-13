# ALFAAZZZ — Random Shayari Generator

ALFAAZZZ generates Shayari using its existing built-in datasets, mood-based templates, and random composition logic. It does not call Claude, any other AI API, or Ollama. No API key or local AI model is required.

## Features retained

- Existing Hindi, Hinglish, and Urdu datasets
- Existing mood categories and keyword handling
- Random selection and composition from the existing corpus/templates
- Existing login, history, and web interface

## Run locally (Windows)

1. Install Python 3.10 or newer.
2. Open this project folder in a terminal.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Start the app:

   ```bash
   uvicorn main:app --reload
   ```

5. Open http://127.0.0.1:8000

No `.env` API key, Ollama installation, model download, or paid AI service is needed.

## Deployment

Deploy as a Python ASGI app with start command `uvicorn main:app --host 0.0.0.0 --port $PORT` (adjust the port variable if your hosting provider uses a different convention). Include the `data/` directory because it contains the existing Shayari corpus.

The generation code is self-contained and does not make outbound requests to an AI provider.
