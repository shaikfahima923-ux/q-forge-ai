
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Question, QuestionVersion
from app.services.document_service import extract_document_text
from app.services.gemini_service import generate_mcqs

router = APIRouter(prefix="/documents", tags=["Documents"])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


@router.post("/generate-questions")
def generate_questions_from_document(
    file: UploadFile = File(...),
    number_of_questions: int = Form(5),
    topic_id: int | None = Form(None),
    db: Session = Depends(get_db),
):
    filename = file.filename or ""

    if not filename.lower().endswith((".pdf", ".pptx")):
        raise HTTPException(
            status_code=415,
            detail="Only PDF and PPTX files are supported.",
        )

    if not 1 <= number_of_questions <= 10:
        raise HTTPException(
            status_code=400,
            detail="Choose between 1 and 10 questions.",
        )

    file_bytes = file.file.read(MAX_FILE_SIZE + 1)

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File is too large. Maximum size is 10 MB.",
        )

    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty.",
        )

    try:
        # 1. Extract text from PDF or PPTX
        document_text = extract_document_text(
            filename,
            file_bytes,
        )

        # 2. Generate MCQs using Gemini
        generated_questions = generate_mcqs(
            document_text,
            number_of_questions,
        )

        # 3. Save generated questions as drafts
        saved_questions = []

        for item in generated_questions:
            question = Question(
                topic_id=topic_id,
                question_type=item["question_type"],
                difficulty=item["difficulty"],
                source_filename=filename[:255],
            )

            db.add(question)
            db.flush()

            version = QuestionVersion(
                question_id=question.id,
                version_number=1,
                question_text=item["question_text"],
                options=item["options"],
                correct_answer=item["correct_answer"],
                explanation=item["explanation"],
                status="draft",
                regeneration_count=0,
                is_immutable=False,
            )

            db.add(version)
            db.flush()

            saved_questions.append({
                "question_id": question.id,
                "version_id": version.id,
                "question_text": version.question_text,
                "difficulty": question.difficulty,
                "options": version.options,
                "correct_answer": version.correct_answer,
                "explanation": version.explanation,
                "status": version.status,
            })

        db.commit()

        return {
            "message": "Questions generated and saved successfully.",
            "filename": filename,
            "total_questions": len(saved_questions),
            "questions": saved_questions,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        print("DOCUMENT GENERATION ERROR:", repr(exc))

        raise HTTPException(
            status_code=502,
            detail="Document processing or question generation failed. Check server logs.",
        )
