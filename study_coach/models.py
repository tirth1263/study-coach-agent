from __future__ import annotations

from pydantic import BaseModel, Field


class LearnerProfile(BaseModel):
    name: str
    main_goal: str
    timeframe: str
    subjects: list[str] = Field(default_factory=list)
    weekly_study_hours: int
    preferred_formats: list[str] = Field(default_factory=list)


class StudySessionInput(BaseModel):
    session_date: str
    topic: str
    duration_minutes: int
    resource_type: str
    difficulty: int
    mood: str
    notes: str


class VerificationResult(BaseModel):
    quiz_questions: list[str]
    explanation_prompt: str
    score: int
    feedback: str
    next_step: str
