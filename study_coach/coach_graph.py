from __future__ import annotations

import json
import os
from typing import TypedDict

from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from .models import LearnerProfile, StudySessionInput, VerificationResult


class VerificationState(TypedDict, total=False):
    session: StudySessionInput
    profile: LearnerProfile | None
    quiz_questions: list[str]
    explanation_prompt: str
    score: int
    feedback: str
    next_step: str


def _llm() -> ChatOpenAI | None:
    if not os.getenv("OPENAI_API_KEY"):
        return None
    return ChatOpenAI(model=os.getenv("STUDY_COACH_MODEL", "gpt-4o-mini"), temperature=0.2)


def _json_from_model(prompt: str) -> dict:
    model = _llm()
    if model is None:
        return {}
    response = model.invoke(prompt)
    content = response.content if isinstance(response.content, str) else json.dumps(response.content)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(content[start:end])
        raise


def generate_quiz(state: VerificationState) -> VerificationState:
    session = state["session"]
    prompt = f"""
Return strict JSON with key "questions" containing 3 to 5 short quiz questions.
Topic: {session.topic}
Resource: {session.resource_type}
Notes: {session.notes}
Learner profile: {state.get("profile")}
"""
    data = _json_from_model(prompt)
    questions = data.get("questions") or [
        f"What is the central idea behind {session.topic}?",
        f"Where would you apply {session.topic} in a real project or exam scenario?",
        f"What is one common mistake learners make with {session.topic}?",
        f"How does {session.topic} connect to your larger study goal?",
    ]
    return {"quiz_questions": questions[:5]}


def request_explanation(state: VerificationState) -> VerificationState:
    session = state["session"]
    prompt = (
        f"Explain {session.topic} in your own words as if teaching it to someone one week "
        "behind you. Include one example, one edge case, and one thing you still find fuzzy."
    )
    return {"explanation_prompt": prompt}


def evaluate_understanding(state: VerificationState) -> VerificationState:
    session = state["session"]
    questions = "\n".join(f"- {q}" for q in state["quiz_questions"])
    prompt = f"""
You are a rigorous but encouraging study coach.
Return strict JSON with keys: score integer 0-100, feedback string, next_step string.

Session:
{session.model_dump_json(indent=2)}

Quiz questions generated:
{questions}

Evaluate likely understanding from the notes, difficulty, mood, and topic scope.
"""
    data = _json_from_model(prompt)
    score = int(data.get("score", max(35, min(90, 82 - (session.difficulty * 7)))))
    feedback = data.get(
        "feedback",
        "You captured the session details. The next improvement is to turn the topic into "
        "retrieval practice and explain it without looking at the original resource.",
    )
    next_step = data.get(
        "next_step",
        f"Do a 25-minute active recall block on {session.topic}, then solve two practice prompts.",
    )
    return {"score": score, "feedback": feedback, "next_step": next_step}


def build_graph():
    graph = StateGraph(VerificationState)
    graph.add_node("generate_quiz", generate_quiz)
    graph.add_node("request_explanation", request_explanation)
    graph.add_node("evaluate_understanding", evaluate_understanding)
    graph.set_entry_point("generate_quiz")
    graph.add_edge("generate_quiz", "request_explanation")
    graph.add_edge("request_explanation", "evaluate_understanding")
    graph.add_edge("evaluate_understanding", END)
    return graph.compile()


def run_verification(
    session: StudySessionInput, profile: LearnerProfile | None
) -> VerificationResult:
    output = build_graph().invoke({"session": session, "profile": profile})
    return VerificationResult(
        quiz_questions=output["quiz_questions"],
        explanation_prompt=output["explanation_prompt"],
        score=max(0, min(100, int(output["score"]))),
        feedback=output["feedback"],
        next_step=output["next_step"],
    )
