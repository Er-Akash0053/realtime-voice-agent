# Real-Time Voice Agent

A voice assistant that listens, looks things up, books a slot, and answers out loud — built with **LiveKit Agents**, **tool calling**, and **latency logs + test calls**.

## Architecture
- **LiveKit Agents (`src/voice_agent/agent.py`)**: Real-time audio streaming with Silero VAD, OpenAI STT, LLM tool calling (`lookup_slots`, `book_appointment`, `cancel_appointment`), and OpenAI TTS.
- **Booking Store (`src/voice_agent/booking_store.py`)**: SQLite-backed appointment slot inventory with atomic double-booking protection and cancellation.
- **Latency Logger (`src/voice_agent/latency.py`)**: Records per-turn tool-call latency (`latency.jsonl`) and LiveKit pipeline metrics.
- **Simulated Test Calls (`tests/test_voice_agent.py`)**: Verifies multi-turn tool calling, booking invariants, and latency logging without requiring a live room.

## Quickstart
```bash
uv sync --extra dev
uv run pytest
```

To run the LiveKit worker against a LiveKit server:
```bash
cp .env.example .env
# Fill in LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, and OPENAI_API_KEY
uv run python -m voice_agent.agent dev
```
