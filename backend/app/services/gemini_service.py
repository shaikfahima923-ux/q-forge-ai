
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai


# Load the API key from backend/.env
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is missing from backend/.env"
    )

client = genai.Client(api_key=API_KEY)

MODEL_NAME = "gemini-3.5-flash-lite"


def generate_mcqs(
    document_text: str,
    number_of_questions: int = 5,
) -> list[dict]:
    """Generate structured MCQs from extracted document text."""

    if not document_text or not document_text.strip():
        raise ValueError("Document text is empty.")

    if not 1 <= number_of_questions <= 10:
        raise ValueError(
            "Number of questions must be between 1 and 10."
        )

    if len(document_text) > 25000:
        raise ValueError(
            "Document text is too long for this prototype. "
            "Please use a shorter document."
        )

    prompt = f"""
You are an educational question-generation assistant.

Generate exactly {number_of_questions} multiple-choice
questions using ONLY the document content below.

Rules:
- Each question must have exactly four options: A, B, C, D.
- There must be exactly one correct answer.
- Do not invent facts that are absent from the document.
- Include a clear explanation based on the document.
- Difficulty must be Easy, Moderate, or Difficult.
- Question type must be MCQ.
- Return valid JSON only.
- Do not use Markdown code fences.

Required JSON format:
{{
  "questions": [
    {{
      "question_type": "MCQ",
      "difficulty": "Easy",
      "question_text": "Question here?",
      "options": {{
        "A": "Option one",
        "B": "Option two",
        "C": "Option three",
        "D": "Option four"
      }},
      "correct_answer": "B",
      "explanation": "Explanation here."
    }}
  ]
}}

DOCUMENT CONTENT:
{document_text}
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config={
            "response_mime_type": "application/json",
        },
    )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    result = json.loads(response.text)

    questions = result.get("questions")

    if not isinstance(questions, list):
        raise ValueError(
            "Gemini response does not contain a questions list."
        )

    if len(questions) != number_of_questions:
        raise ValueError(
            f"Expected {number_of_questions} questions, "
            f"but Gemini returned {len(questions)}."
        )

    valid_difficulties = {
        "Easy",
        "Moderate",
        "Difficult",
    }

    validated_questions = []

    for question in questions:
        options = question.get("options")
        answer = question.get("correct_answer")

        if not isinstance(options, dict):
            raise ValueError("Question options must be a JSON object.")

        if set(options.keys()) != {"A", "B", "C", "D"}:
            raise ValueError(
                "Each MCQ must contain options A, B, C, and D."
            )

        if answer not in options:
            # Accept the answer text if Gemini returns it
            # instead of the option letter.
            matching_option = next(
                (
                    key
                    for key, value in options.items()
                    if value == answer
                ),
                None,
            )

            if matching_option is None:
                raise ValueError(
                    "Correct answer does not match an option."
                )

            answer = matching_option

        difficulty = question.get("difficulty")

        if difficulty not in valid_difficulties:
            raise ValueError(
                f"Invalid difficulty: {difficulty}"
            )

        validated_questions.append(
            {
                "question_type": "MCQ",
                "difficulty": difficulty,
                "question_text": question["question_text"],
                "options": options,
                "correct_answer": answer,
                "explanation": question.get("explanation"),
            }
        )

    return validated_questions
