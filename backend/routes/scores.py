"""Recommendation R3 — AI Score Accountability Tracker endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from score_tracker import get_accuracy_buckets

router = APIRouter()


@router.get("/accuracy")
def scores_accuracy(db: Session = Depends(get_db)):
    """Average 5-day forward return by AI score bucket, from filled
    ScoreHistory rows."""
    return get_accuracy_buckets(db)
