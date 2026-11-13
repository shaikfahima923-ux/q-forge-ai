# Q-Forge AI Backend

FastAPI backend prototype for question management, question revisions,
human review decisions, and exam question retrieval.

## Setup

1. Create and activate a Python virtual environment.
2. Install dependencies:

   pip install -r requirements.txt

3. Copy `.env.example` to `.env`.
4. Update `.env` with your local MySQL credentials.
5. Ensure the configured test database exists before starting the API.

## Run the API

From the backend directory:

   uvicorn app.main:app --reload

API: http://127.0.0.1:8000
Swagger documentation: http://127.0.0.1:8000/docs

## Run tests

   python -m pytest -q tests

## Important notes

- This is a tested backend prototype, not the complete integration
  of the project's existing 18-table database.
- The included initial Alembic migration creates only the prototype
  tables. Do not run it against the existing `q_forge_ai` database.
- Review endpoints currently accept reviewer information from the
  request payload. Authentication and authorization must be added
  before production use.
- Never commit your actual `.env` file or database credentials.
