# AI Study Coach with Memori & LangGraph

An AI-powered Study Coach that helps learners plan what to study, verify whether they truly understood it, and build a long-term memory of progress over time.

The app combines a clean Streamlit interface, a LangGraph verification workflow, Memori v3 registration for agent-native memory, and a configurable SQLAlchemy storage layer designed for CockroachDB via a Postgres-compatible URL.

## Why This Project Matters

Most study trackers only record activity. This project tracks understanding.

Instead of simply asking what you studied, the coach generates quiz questions, prompts you to explain the topic in your own words, scores likely comprehension, gives feedback, and stores the result as structured memory. Over time, the memory chat can help answer questions like:

- What are my weakest topics right now?
- Which resource formats seem to work best for me?
- When am I performing better or worse?
- What should I study next based on my history?

## Features

### Study Plan

- Capture a structured learner profile.
- Save name, goal, timeframe, subjects, weekly hours, and preferred formats.
- Store the profile as a tagged JSON memory document.
- Reuse the latest profile automatically across sessions.

### Today's Session

- Log topic, duration, resource type, difficulty, mood, and notes.
- Run a LangGraph verification flow:
  - Generate 3 to 5 quiz questions.
  - Create an explain-in-your-own-words prompt.
  - Evaluate understanding from 0 to 100.
  - Produce feedback and a concrete next step.
- Save the summarized session to memory.

### Progress & Memory Chat

- Review recent sessions and score trends.
- Chat with a study coach that uses your stored learner profile and session memory.
- Works with OpenAI when configured and includes a useful offline fallback for local demos.

### CockroachDB Storage

Set `MEMORI_DB_URL` to a CockroachDB/Postgres SQLAlchemy URL:

```bash
MEMORI_DB_URL=postgresql+psycopg://user:password@host:26257/database
```

If no database URL is provided, the app uses a local SQLite database for development.

## Tech Stack

- Python 3.11+
- Streamlit
- LangGraph
- LangChain OpenAI
- OpenAI Python SDK
- Memori v3
- SQLAlchemy
- CockroachDB / PostgreSQL / SQLite

## Install & Run

From the repo root:

```bash
uv sync
```

Create a `.env` file:

```bash
OPENAI_API_KEY=your_openai_key_here
MEMORI_DB_URL=postgresql+psycopg://user:password@host:26257/database
MEMORI_API_KEY=your_memori_key_here
STUDY_COACH_USER_ID=learner_001
STUDY_COACH_MODEL=gpt-4o-mini
```

Run the app:

```bash
uv run streamlit run app.py
```

Or with plain pip:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deployment

This project is ready for Streamlit Community Cloud, Render, Railway, or any Python web host that supports long-running Streamlit apps.

For Streamlit Community Cloud:

1. Push this repository to GitHub.
2. Create a new Streamlit app from `app.py`.
3. Add `OPENAI_API_KEY`, `MEMORI_API_KEY`, and `MEMORI_DB_URL` as app secrets.
4. Deploy.

## Environment Variables

| Variable | Required | Description |
| --- | --- | --- |
| `OPENAI_API_KEY` | Recommended | Enables OpenAI quiz generation, evaluation, and memory chat. |
| `MEMORI_API_KEY` | Recommended | Enables Memori v3 registration and advanced augmentation quotas. |
| `MEMORI_DB_URL` | Optional | SQLAlchemy database URL. Use CockroachDB for production. |
| `STUDY_COACH_USER_ID` | Optional | Stable learner identity for Memori attribution. |
| `STUDY_COACH_MODEL` | Optional | OpenAI model name. Defaults to `gpt-4o-mini`. |

## Project Structure

```text
.
├── app.py
├── study_coach/
│   ├── coach_graph.py
│   ├── memory.py
│   └── models.py
├── docs/
│   └── index.html
├── pyproject.toml
├── requirements.txt
├── .env.example
└── README.md
```

## Memori Integration

The app initializes the OpenAI client and registers it with Memori v3 when `OPENAI_API_KEY` and `MEMORI_API_KEY` are available:

```python
from memori import Memori
from openai import OpenAI

client = OpenAI()
mem = Memori().llm.register(client)
mem.attribution(entity_id="study_coach_user", process_id="study_coach_agent")
```

Structured learner profiles and study sessions are stored as tagged JSON records in the configured SQL database, which makes the data easy to inspect, migrate, and analyze.

## License

MIT
