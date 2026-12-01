from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Question, QuestionVersion
from app.schemas.question import (
    QuestionCreate,
    QuestionResponse,
    QuestionRevisionCreate,
    QuestionVersionResponse,
)

router = APIRouter(prefix="/questions", tags=["Questions"])


# 1. Create a question
@router.post(
    "",
    response_model=QuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    payload: QuestionCreate,
    db: Session = Depends(get_db),
):
    try:
        question = Question(
            topic_id=payload.topic_id,
            question_type=payload.question_type,
            difficulty=payload.difficulty,
            source_filename=payload.source_filename,
        )
        db.add(question)
        db.flush()

        version = QuestionVersion(
            question_id=question.id,
            version_number=1,
            question_text=payload.question_text,
            options=payload.options,
            correct_answer=payload.correct_answer,
            explanation=payload.explanation,
            status="draft",
            regeneration_count=0,
            is_immutable=False,
        )
        db.add(version)
        db.commit()
        db.refresh(question)
        return question

    except Exception as e:
        print("QUESTION SAVE ERROR:", repr(e))
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not save the question. Check server logs.",
        )


# 2. List all questions
@router.get("", response_model=list[QuestionResponse])
def list_questions(db: Session = Depends(get_db)):
    return db.query(Question).all()


# 3. Get a particular question version
@router.get(
    "/versions/{version_id}",
    response_model=QuestionVersionResponse,
)
def get_question_version(
    version_id: int,
    db: Session = Depends(get_db),
):
    version = (
        db.query(QuestionVersion)
        .filter(QuestionVersion.id == version_id)
        .first()
    )

    if version is None:
        raise HTTPException(
            status_code=404,
            detail="Question version not found.",
        )

    return version


# 4. Create a new revision
@router.post(
    "/{question_id}/revisions",
    response_model=QuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_question_revision(
    question_id: int,
    payload: QuestionRevisionCreate,
    db: Session = Depends(get_db),
):
    try:
        question = (
            db.query(Question)
            .filter(Question.id == question_id)
            .first()
        )

        if question is None:
            raise HTTPException(status_code=404, detail="Question not found.")

        latest_version = (
            db.query(QuestionVersion)
            .filter(QuestionVersion.question_id == question_id)
            .order_by(QuestionVersion.version_number.desc())
            .first()
        )

        if latest_version is None:
            raise HTTPException(
                status_code=404,
                detail="No previous version found.",
            )
        if latest_version.is_immutable or latest_version.status == "approved":
            raise HTTPException(
                status_code=409,
                detail="Approved question versions cannot be revised.",
            )

        if latest_version.regeneration_count >= 2:
            raise HTTPException(
                status_code=400,
                detail="Maximum of two regeneration cycles reached.",
            )

        new_version = QuestionVersion(
            question_id=question.id,
            parent_version_id=latest_version.id,
            version_number=latest_version.version_number + 1,
            question_text=payload.question_text,
            options=payload.options,
            correct_answer=payload.correct_answer,
            explanation=payload.explanation,
            status="draft",
            regeneration_count=latest_version.regeneration_count + 1,
            is_immutable=False,
        )

        db.add(new_version)
        db.commit()
        db.refresh(question)
        return question

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        print("QUESTION REVISION ERROR:", repr(e))
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create question revision. Check server logs.",
        )


# 5. Submit a version for human review
@router.post(
    "/versions/{version_id}/submit-for-review",
    response_model=QuestionVersionResponse,
)
def submit_for_review(
    version_id: int,
    db: Session = Depends(get_db),
):
    version = (
        db.query(QuestionVersion)
        .filter(QuestionVersion.id == version_id)
        .first()
    )

    if version is None:
        raise HTTPException(
            status_code=404,
            detail="Question version not found.",
        )

    if version.is_immutable:
        raise HTTPException(
            status_code=409,
            detail="Approved question versions cannot be modified.",
        )

    if version.status not in ["draft", "revision_required"]:
        raise HTTPException(
            status_code=400,
            detail="Only draft or revision-required versions can be submitted.",
        )

    version.status = "human_review"

    try:
        db.commit()
        db.refresh(version)
        return version

    except Exception as e:
        print("SUBMIT FOR REVIEW ERROR:", repr(e))
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not submit question for review.",
        )