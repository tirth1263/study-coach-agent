from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

from openai import OpenAI
from sqlalchemy import JSON, DateTime, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .models import LearnerProfile, StudySessionInput, VerificationResult


class Base(DeclarativeBase):
    pass


class MemoryDocument(Base):
    __tablename__ = "study_memory_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tag: Mapped[str] = mapped_column(String(80), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    summary: Mapped[str] = mapped_column(Text)


class StudyMemory:
    def __init__(self) -> None:
        self.db_url = os.getenv("MEMORI_DB_URL", "sqlite:///study_coach.sqlite3")
        self.engine = create_engine(self.db_url, pool_pre_ping=True)
        Base.metadata.create_all(self.engine)
        self.client = OpenAI() if os.getenv("OPENAI_API_KEY") else None
        self._register_memori()

    def _register_memori(self) -> None:
        if self.client is None or not os.getenv("MEMORI_API_KEY"):
            return
        try:
            from memori import Memori

            mem = Memori().llm.register(self.client)
            mem.attribution(
                entity_id=os.getenv("STUDY_COACH_USER_ID", "study_coach_user"),
                process_id="study_coach_agent",
            )
        except Exception:
            # The local SQL store remains the source of truth if Memori Cloud is unavailable.
            return

    def _write(self, tag: str, payload: dict[str, Any], summary: str) -> None:
        with Session(self.engine) as session:
            session.add(
                MemoryDocument(
                    tag=tag,
                    created_at=datetime.now(timezone.utc),
                    payload=payload,
                    summary=summary,
                )
            )
            session.commit()

    def save_profile(self, profile: LearnerProfile) -> None:
        self._write(
            "learner_profile",
            profile.model_dump(),
            f"{profile.name} is studying {', '.join(profile.subjects)} to {profile.main_goal}.",
        )

    def get_latest_profile(self) -> LearnerProfile | None:
        with Session(self.engine) as session:
            row = session.scalars(
                select(MemoryDocument)
                .where(MemoryDocument.tag == "learner_profile")
                .order_by(MemoryDocument.created_at.desc())
                .limit(1)
            ).first()
        return LearnerProfile(**row.payload) if row else None

    def save_session(self, study: StudySessionInput, result: VerificationResult) -> None:
        payload = {
            **study.model_dump(),
            "score": result.score,
            "feedback": result.feedback,
            "next_step": result.next_step,
            "quiz_questions": result.quiz_questions,
        }
        summary = (
            f"Studied {study.topic} for {study.duration_minutes} minutes using "
            f"{study.resource_type}. Score: {result.score}/100. Next: {result.next_step}"
        )
        self._write("study_session", payload, summary)

    def list_sessions(self, limit: int = 25) -> list[dict[str, Any]]:
        with Session(self.engine) as session:
            rows = session.scalars(
                select(MemoryDocument)
                .where(MemoryDocument.tag == "study_session")
                .order_by(MemoryDocument.created_at.desc())
                .limit(limit)
            ).all()
        return [row.payload for row in rows]

    def chat(self, prompt: str, context: str, history: list[dict[str, str]]) -> str:
        if self.client is None:
            return self._offline_answer(prompt)

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a Memori-backed study coach. Use the learner profile and session "
                    "memory to answer with concrete patterns, weak topics, and next actions."
                ),
            },
            {"role": "system", "content": f"Study memory context:\n{context}"},
            *history,
            {"role": "user", "content": prompt},
        ]
        response = self.client.chat.completions.create(
            model=os.getenv("STUDY_COACH_MODEL", "gpt-4o-mini"),
            messages=messages,
        )
        return response.choices[0].message.content or "I could not generate an answer this time."

    def _offline_answer(self, prompt: str) -> str:
        sessions = self.list_sessions(limit=20)
        if not sessions:
            return "Add a few study sessions first, then I can analyze your learning patterns."
        weakest = min(sessions, key=lambda item: item.get("score", 100))
        average = round(sum(item.get("score", 0) for item in sessions) / len(sessions))
        return (
            f"Based on local memory, your average score is {average}/100. "
            f"The weakest recent topic is {weakest.get('topic')} with a score of "
            f"{weakest.get('score')}/100. A good next move is: {weakest.get('next_step')} "
            f"\n\nYour question was: {prompt}"
        )
