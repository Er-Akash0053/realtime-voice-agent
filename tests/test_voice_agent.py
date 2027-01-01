"""Tests and simulated voice-call scenarios for the Real-Time Voice Agent."""

from pathlib import Path
import pytest

from voice_agent.agent import SlotBookingAgent
from voice_agent.booking_store import BookingStore
from voice_agent.latency import LatencyLogger


def test_booking_store_lookup_book_and_prevent_double_booking(tmp_path: Path):
    store = BookingStore(tmp_path / "bookings.db")
    slots = store.list_available_slots("2027-01-02")
    assert len(slots) == 3

    booking = store.book_slot("SLOT-101", "Aarav Sharma", "+1-555-0100")
    assert booking.status == "CONFIRMED"
    assert booking.slot_id == "SLOT-101"

    with pytest.raises(ValueError, match="already booked"):
        store.book_slot("SLOT-101", "Someone Else", "+1-555-0199")

    cancelled = store.cancel_booking(booking.booking_id)
    assert cancelled.status == "CANCELLED"
    assert any(s.slot_id == "SLOT-101" for s in store.list_available_slots("2027-01-02"))


@pytest.mark.asyncio
async def test_simulated_voice_call_tool_turns_and_latency_logs(tmp_path: Path):
    store = BookingStore(tmp_path / "call_test.db")
    latency_logger = LatencyLogger(tmp_path / "latency.jsonl")
    agent = SlotBookingAgent(store=store, latency_logger=latency_logger)

    # Turn 1: Caller asks for open slots
    lookup_reply = await agent.lookup_slots(slot_date="2027-01-02")
    assert "SLOT-101" in lookup_reply

    # Turn 2: Caller books SLOT-101
    book_reply = await agent.book_appointment(
        slot_id="SLOT-101",
        customer_name="Priya Nair",
        customer_phone="+1-555-0142",
    )
    assert "Confirmed booking BK-" in book_reply

    booking_id = book_reply.split("Confirmed booking ")[1].split(" ")[0]

    # Turn 3: Caller cancels the booking
    cancel_reply = await agent.cancel_appointment(booking_id=booking_id)
    assert f"Cancelled booking {booking_id}" in cancel_reply

    records = latency_logger.read_all()
    assert len(records) == 3
    assert [r["tool_name"] for r in records] == [
        "lookup_slots",
        "book_appointment",
        "cancel_appointment",
    ]
    assert all(r["tool_call_ms"] >= 0 for r in records)
