"""Structured per-turn latency logger for STT, LLM, tool calls, and TTS."""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import time


@dataclass
class TurnLatencyMetric:
    turn_id: str
    timestamp_utc: str
    stt_ms: float | None = None
    llm_ttft_ms: float | None = None
    tool_call_ms: float | None = None
    tts_ttfb_ms: float | None = None
    total_turn_ms: float | None = None
    tool_name: str | None = None


class LatencyLogger:
    """Appends JSONL latency records for every voice turn and tool invocation."""

    def __init__(self, log_path: Path) -> None:
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, metric: TurnLatencyMetric) -> None:
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(metric)) + "\n")

    def read_all(self) -> list[dict]:
        if not self.log_path.exists():
            return []
        return [
            json.loads(line)
            for line in self.log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Timer:
    """Simple monotonic millisecond timer."""

    def __init__(self) -> None:
        self._start = time.perf_counter()

    def elapsed_ms(self) -> float:
        return round((time.perf_counter() - self._start) * 1000.0, 2)
