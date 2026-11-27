
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Load the backend .env file
backend_dir = Path(__file__).resolve().parents[1]
load_dotenv(backend_dir / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing from backend/.env")

# Connect to Gemini
client = genai.Client(api_key=api_key)

print("Testing Gemini API...")

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents=(
        "Generate one beginner-level multiple-choice question "
        "about Python functions. Include four options and the "
        "correct answer with a short explanation."
    ),
)

print("\nGemini response:")
print(response.text)
print("\nGemini API test completed!")
