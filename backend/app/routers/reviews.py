from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, QuestionVersion, ReviewDecision
from app.schemas.review import (
    ReviewDecisionCreate,
    ReviewDecisionResponse,
    ReviewStatusResponse,
)

router = APIRouter(
    prefix="/question-versions",
    tags=["Reviews"],
)


# Submit a human review decision
@router.post(
    "/{question_version_id}/decision",
    response_model=ReviewStatusResponse,
    status_code=status.HTTP_200_OK,
)
def submit_review_decision(
    question_version_id: int,
    payload: ReviewDecisionCreate,
    db: Session = Depends(get_db),
):
    version = (
        db.query(QuestionVersion)
        .filter(QuestionVersion.id == question_version_id)
        .first()
    )

    if version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question version not found.",
        )

    if version.is_immutable:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This question version is immutable and cannot be changed.",
        )

    if version.status != "human_review":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only questions awaiting human review can receive a decision.",
        )

    old_status = version.status
    new_status = payload.decision

    try:
        decision_record = ReviewDecision(
            question_version_id=question_version_id,
            reviewer=payload.reviewer,
            decision=payload.decision,
            comments=payload.comments,
        )

        version.status = new_status
        version.is_immutable = (new_status == "approved")

        audit_record = AuditLog(
            question_version_id=question_version_id,
            old_status=old_status,
            new_status=new_status,
            changed_by=payload.reviewer,
            reason=payload.comments,
        )

        db.add(decision_record)
        db.add(audit_record)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save the review decision.",
        )

    return ReviewStatusResponse(
        question_version_id=question_version_id,
        old_status=old_status,
        new_status=new_status,
        message=f"Review decision recorded: {payload.decision}.",
    )


# Retrieve the review decision history
@router.get(
    "/{question_version_id}/decisions",
    response_model=list[ReviewDecisionResponse],
)
def get_review_decisions(
    question_version_id: int,
    db: Session = Depends(get_db),
):
    version = (
        db.query(QuestionVersion)
        .filter(QuestionVersion.id == question_version_id)
        .first()
    )

    if version is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question version not found.",
        )

    return (
        db.query(ReviewDecision)
        .filter(ReviewDecision.question_version_id == question_version_id)
        .order_by(ReviewDecision.id.desc())
        .all()
    )
