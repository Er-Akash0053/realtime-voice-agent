"""LiveKit Agents real-time voice assistant with slot-booking tool calling & latency logs."""

import logging
from uuid import uuid4

from livekit.agents import Agent, AgentSession, JobContext, WorkerOptions, cli, function_tool
from livekit.plugins import openai, silero

from voice_agent.booking_store import BookingStore
from voice_agent.config import settings
from voice_agent.latency import LatencyLogger, Timer, TurnLatencyMetric, now_iso

logger = logging.getLogger("voice_agent")


class SlotBookingAgent(Agent):
    """Voice assistant that listens, checks availability, books slots, and answers out loud."""

    def __init__(self, store: BookingStore, latency_logger: LatencyLogger) -> None:
        super().__init__(
            instructions=(
                "You are a helpful, concise voice receptionist. "
                "Keep spoken responses short and natural. "
                "Always check available slots before booking, confirm the customer's name and phone number, "
                "and read back the booking ID clearly."
            )
        )
        self.store = store
        self.latency_logger = latency_logger

    @function_tool()
    async def lookup_slots(self, slot_date: str | None = None) -> str:
        """Look up open appointment slots, optionally filtered by YYYY-MM-DD date."""
        timer = Timer()
        slots = self.store.list_available_slots(slot_date=slot_date)
        self.latency_logger.record(
            TurnLatencyMetric(
                turn_id=uuid4().hex[:8],
                timestamp_utc=now_iso(),
                tool_call_ms=timer.elapsed_ms(),
                tool_name="lookup_slots",
            )
        )
        if not slots:
            return "No open slots found for that date."
        lines = [
            f"{s.slot_id}: {s.slot_date} at {s.start_time} with {s.specialist}"
            for s in slots[:5]
        ]
        return "Available slots: " + "; ".join(lines)

    @function_tool()
    async def book_appointment(
        self, slot_id: str, customer_name: str, customer_phone: str
    ) -> str:
        """Book an available appointment slot for a customer."""
        timer = Timer()
        try:
            booking = self.store.book_slot(slot_id, customer_name, customer_phone)
            result = (
                f"Confirmed booking {booking.booking_id} for {booking.customer_name} "
                f"on slot {booking.slot_id}."
            )
        except ValueError as exc:
            result = f"Could not book slot: {exc}"

        self.latency_logger.record(
            TurnLatencyMetric(
                turn_id=uuid4().hex[:8],
                timestamp_utc=now_iso(),
                tool_call_ms=timer.elapsed_ms(),
                tool_name="book_appointment",
            )
        )
        return result

    @function_tool()
    async def cancel_appointment(self, booking_id: str) -> str:
        """Cancel an existing appointment by booking ID."""
        timer = Timer()
        try:
            booking = self.store.cancel_booking(booking_id)
            result = f"Cancelled booking {booking.booking_id} and reopened slot {booking.slot_id}."
        except ValueError as exc:
            result = f"Could not cancel booking: {exc}"

        self.latency_logger.record(
            TurnLatencyMetric(
                turn_id=uuid4().hex[:8],
                timestamp_utc=now_iso(),
                tool_call_ms=timer.elapsed_ms(),
                tool_name="cancel_appointment",
            )
        )
        return result


async def entrypoint(ctx: JobContext) -> None:
    """LiveKit worker entrypoint: connects to room and starts STT->LLM->TTS session."""
    await ctx.connect()
    store = BookingStore(settings.db_path)
    latency_logger = LatencyLogger(settings.latency_log_path)

    session = AgentSession(
        vad=silero.VAD.load(),
        stt=openai.STT(model=settings.stt_model),
        llm=openai.LLM(model=settings.llm_model),
        tts=openai.TTS(model=settings.tts_model, voice=settings.tts_voice),
    )

    @session.on("metrics_collected")
    def _on_metrics(ev) -> None:
        logger.info("LiveKit metrics: %s", ev)

    await session.start(
        room=ctx.room,
        agent=SlotBookingAgent(store=store, latency_logger=latency_logger),
    )
    await session.generate_reply(
        instructions="Greet the caller briefly and ask how you can help with booking an appointment."
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
