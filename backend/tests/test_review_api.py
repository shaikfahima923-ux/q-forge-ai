import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models
from app.database import Base, get_db
from app.models import AuditLog, Question, QuestionVersion, ReviewDecision
from app.routers.questions import router as questions_router
from app.routers.reviews import router as reviews_router


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    Base.metadata.create_all(bind=test_engine)

    test_app = FastAPI()
    test_app.state.TestingSessionLocal = TestingSessionLocal
    test_app.include_router(questions_router)
    test_app.include_router(reviews_router)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()



def test_approval_makes_version_immutable(client):
    response = client.post(
        "/questions",
        json={
            "question_type": "MCQ",
            "difficulty": "Easy",
            "question_text": "What is 2 + 2?",
            "options": {"A": "3", "B": "4"},
            "correct_answer": "B",
        },
    )
    assert response.status_code == 201
    version_id = response.json()["versions"][0]["id"]
    submission = client.post(
        f"/questions/versions/{version_id}/submit-for-review"
    )
    assert submission.status_code == 200
    approval = client.post(
        f"/question-versions/{version_id}/decision",
        json={
            "reviewer": "test_reviewer",
            "decision": "approved",
            "comments": "Automated approval test",
        },
    )
    assert approval.status_code == 200
    assert approval.json()["new_status"] == "approved"

    second_decision = client.post(
        f"/question-versions/{version_id}/decision",
        json={
            "reviewer": "test_reviewer",
            "decision": "rejected",
            "comments": "This should be blocked",
        },
    )
    assert second_decision.status_code == 409


def test_missing_version_returns_404(client):
    response = client.post(
        "/question-versions/99999/decision",
        json={
            "reviewer": "test_reviewer",
            "decision": "approved",
            "comments": "Missing version test",
        },
    )
    assert response.status_code == 404


@pytest.mark.parametrize("decision", ["rejected", "revision_required"])
def test_non_approval_decisions_are_recorded(client, decision):
    response = client.post(
        "/questions",
        json={
            "question_type": "MCQ",
            "difficulty": "Easy",
            "question_text": "What is 5 + 5?",
            "options": {"A": "10", "B": "15"},
            "correct_answer": "A",
        },
    )
    assert response.status_code == 201
    version_id = response.json()["versions"][0]["id"]

    submission = client.post(
        f"/questions/versions/{version_id}/submit-for-review"
    )
    assert submission.status_code == 200

    review = client.post(
        f"/question-versions/{version_id}/decision",
        json={
            "reviewer": "test_reviewer",
            "decision": decision,
            "comments": "Testing review decision",
        },
    )
    assert review.status_code == 200
    assert review.json()["new_status"] == decision

    history = client.get(
        f"/question-versions/{version_id}/decisions"
    )
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["decision"] == decision


def test_draft_version_cannot_receive_review_decision(client):
    response = client.post(
        "/questions",
        json={
            "question_type": "MCQ",
            "difficulty": "Easy",
            "question_text": "What is 6 + 6?",
            "options": {"A": "12", "B": "18"},
            "correct_answer": "A",
        },
    )
    assert response.status_code == 201
    version_id = response.json()["versions"][0]["id"]

    review = client.post(
        f"/question-versions/{version_id}/decision",
        json={
            "reviewer": "test_reviewer",
            "decision": "approved",
            "comments": "This should be blocked",
        },
    )

    assert review.status_code == 400

def test_review_decision_creates_audit_log(client):
    response = client.post(
        "/questions",
        json={
            "question_type": "MCQ",
            "difficulty": "Easy",
            "question_text": "What is 10 + 10?",
            "options": {"A": "20", "B": "30"},
            "correct_answer": "A",
        },
    )
    assert response.status_code == 201

    version_id = response.json()["versions"][0]["id"]

    submission = client.post(
        f"/questions/versions/{version_id}/submit-for-review"
    )
    assert submission.status_code == 200

    review = client.post(
        f"/question-versions/{version_id}/decision",
        json={
            "reviewer": "test_reviewer",
            "decision": "approved",
            "comments": "Audit log verification",
        },
    )
    assert review.status_code == 200

    db = client.app.state.TestingSessionLocal()

    try:
        audit = (
            db.query(AuditLog)
            .filter(AuditLog.question_version_id == version_id)
            .first()
        )

        assert audit is not None
        assert audit.old_status == "human_review"
        assert audit.new_status == "approved"
        assert audit.changed_by == "test_reviewer"
        assert audit.reason == "Audit log verification"
    finally:
        db.close()
