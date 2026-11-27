
import os
from pathlib import Path
from google import genai
from dotenv import load_dotenv

backend_dir = Path(__file__).resolve().parents[1]
load_dotenv(backend_dir / ".env")

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

print("Available models supporting question generation:\n")

for model in client.models.list():
    actions = model.supported_actions or []
    if "generateContent" in actions:
        print(model.name)
