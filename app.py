from __future__ import annotations

import json
from datetime import date

import streamlit as st
from dotenv import load_dotenv

from study_coach.coach_graph import run_verification
from study_coach.memory import StudyMemory
from study_coach.models import LearnerProfile, StudySessionInput

load_dotenv()

st.set_page_config(
    page_title="AI Study Coach",
    page_icon="🧭",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem;}
    [data-testid="stMetricValue"] {font-size: 1.8rem;}
    .coach-note {border-left: 4px solid #22c55e; padding: .75rem 1rem; background: #f7fee7;}
    </style>
    """,
    unsafe_allow_html=True,
)

memory = StudyMemory()

if "messages" not in st.session_state:
    st.session_state.messages = []

st.title("AI Study Coach with Memori & LangGraph")
st.caption("Plan your learning, verify real understanding, and build a durable memory of your progress.")

profile = memory.get_latest_profile()

tab_plan, tab_session, tab_progress = st.tabs(
    ["🧭 Study Plan", "📅 Today's Session", "📈 Progress & Memory"]
)

with tab_plan:
    st.subheader("Learner Profile")
    st.write("Create the study context the coach should reuse across sessions.")

    with st.form("profile_form"):
        col_a, col_b = st.columns(2)
        with col_a:
            name = st.text_input("Name / handle", value=profile.name if profile else "")
            goal = st.text_input(
                "Main goal",
                value=profile.main_goal if profile else "",
                placeholder="Pass AWS SAA, master LangGraph, finish calculus...",
            )
            timeframe = st.text_input(
                "Timeframe",
                value=profile.timeframe if profile else "",
                placeholder="8 weeks, by October, this semester...",
            )
        with col_b:
            weekly_hours = st.number_input(
                "Weekly study hours",
                min_value=1,
                max_value=80,
                value=profile.weekly_study_hours if profile else 8,
            )
            subjects_text = st.text_area(
                "Subjects / topics",
                value=", ".join(profile.subjects) if profile else "",
                placeholder="LangGraph, agents, prompt engineering",
            )
            formats = st.multiselect(
                "Preferred formats",
                ["Videos", "Docs", "Practice problems", "Flashcards", "Projects", "Discussion"],
                default=profile.preferred_formats if profile else ["Docs", "Practice problems"],
            )

        submitted = st.form_submit_button("Save profile")

    if submitted:
        learner = LearnerProfile(
            name=name.strip(),
            main_goal=goal.strip(),
            timeframe=timeframe.strip(),
            subjects=[item.strip() for item in subjects_text.split(",") if item.strip()],
            weekly_study_hours=int(weekly_hours),
            preferred_formats=formats,
        )
        memory.save_profile(learner)
        st.success("Profile saved into the study memory.")
        st.rerun()

    if profile:
        st.markdown("#### Current memory snapshot")
        st.json(profile.model_dump())

with tab_session:
    st.subheader("Today's Session")
    st.write("Log a session, then let LangGraph quiz and evaluate your understanding.")

    with st.form("session_form"):
        left, right = st.columns(2)
        with left:
            topic = st.text_input("Topic studied", placeholder="Vector databases, IAM policies...")
            duration = st.number_input("Duration (minutes)", min_value=5, max_value=480, value=45, step=5)
            resource_type = st.selectbox(
                "Resource type",
                ["Docs", "Videos", "Practice problems", "Course", "Book", "Project", "Other"],
            )
        with right:
            difficulty = st.slider("Perceived difficulty", 1, 5, 3)
            mood = st.selectbox("Mood", ["Focused", "Curious", "Tired", "Confused", "Confident"])
            notes = st.text_area("Notes", placeholder="What did you cover? What felt unclear?")

        run_button = st.form_submit_button("Run verification flow")

    if run_button:
        if not topic.strip():
            st.warning("Add a topic before running the verification flow.")
        else:
            session_input = StudySessionInput(
                session_date=str(date.today()),
                topic=topic.strip(),
                duration_minutes=int(duration),
                resource_type=resource_type,
                difficulty=int(difficulty),
                mood=mood,
                notes=notes.strip(),
            )
            with st.spinner("Generating questions, checking your explanation, and writing memory..."):
                result = run_verification(session_input, profile)
                memory.save_session(session_input, result)

            st.success("Session saved into Memori-backed study memory.")
            c1, c2, c3 = st.columns(3)
            c1.metric("Understanding", f"{result.score}/100")
            c2.metric("Questions", len(result.quiz_questions))
            c3.metric("Next focus", result.next_step[:28] + ("..." if len(result.next_step) > 28 else ""))

            st.markdown("#### Quiz")
            for idx, question in enumerate(result.quiz_questions, 1):
                st.write(f"{idx}. {question}")

            st.markdown("#### Explain it in your own words")
            st.info(result.explanation_prompt)

            st.markdown("#### Feedback")
            st.markdown(f"<div class='coach-note'>{result.feedback}</div>", unsafe_allow_html=True)

            st.markdown("#### Suggested next step")
            st.write(result.next_step)

with tab_progress:
    st.subheader("Progress & Memory Chat")

    sessions = memory.list_sessions(limit=50)
    if sessions:
        scores = [item["score"] for item in sessions if item.get("score") is not None]
        col1, col2, col3 = st.columns(3)
        col1.metric("Sessions logged", len(sessions))
        col2.metric("Average score", f"{round(sum(scores) / len(scores)) if scores else 0}/100")
        weak_topic = min(sessions, key=lambda x: x.get("score", 100)).get("topic", "N/A")
        col3.metric("Weakest recent topic", weak_topic)

        st.markdown("#### Recent sessions")
        st.dataframe(
            [
                {
                    "date": item.get("session_date"),
                    "topic": item.get("topic"),
                    "score": item.get("score"),
                    "difficulty": item.get("difficulty"),
                    "mood": item.get("mood"),
                    "next_step": item.get("next_step"),
                }
                for item in sessions[:10]
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No study sessions yet. Log one from Today's Session to unlock trend chat.")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask about weak topics, study patterns, or what to do next...")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        context = {
            "profile": profile.model_dump() if profile else None,
            "sessions": sessions[:20],
        }
        answer = memory.chat(
            prompt,
            context=json.dumps(context, indent=2),
            history=st.session_state.messages[-8:],
        )
        st.session_state.messages.append({"role": "assistant", "content": answer})
        with st.chat_message("assistant"):
            st.markdown(answer)
