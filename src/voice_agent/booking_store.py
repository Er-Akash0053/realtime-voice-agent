"""SQLite-backed slot availability and booking store for voice agent tool calls."""

from dataclasses import dataclass
from pathlib import Path
import sqlite3
from uuid import uuid4


@dataclass
class TimeSlot:
    slot_id: str
    slot_date: str
    start_time: str
    specialist: str
    is_booked: bool


@dataclass
class BookingRecord:
    booking_id: str
    slot_id: str
    customer_name: str
    customer_phone: str
    status: str


class BookingStore:
    """Thread-safe SQLite store for checking availability and booking appointment slots."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_default_slots()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS slots (
                    slot_id TEXT PRIMARY KEY,
                    slot_date TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    specialist TEXT NOT NULL,
                    is_booked INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bookings (
                    booking_id TEXT PRIMARY KEY,
                    slot_id TEXT NOT NULL REFERENCES slots(slot_id),
                    customer_name TEXT NOT NULL,
                    customer_phone TEXT NOT NULL,
                    status TEXT NOT NULL
                )
                """
            )

    def _seed_default_slots(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
            if count > 0:
                return
            default_slots = [
                ("SLOT-101", "2027-01-02", "09:00", "Dr. Maya Rao"),
                ("SLOT-102", "2027-01-02", "11:00", "Dr. Maya Rao"),
                ("SLOT-103", "2027-01-02", "14:30", "Dr. Alex Kim"),
                ("SLOT-104", "2027-01-03", "10:00", "Dr. Alex Kim"),
                ("SLOT-105", "2027-01-03", "16:00", "Dr. Maya Rao"),
            ]
            conn.executemany(
                "INSERT INTO slots (slot_id, slot_date, start_time, specialist, is_booked) VALUES (?, ?, ?, ?, 0)",
                default_slots,
            )

    def list_available_slots(self, slot_date: str | None = None) -> list[TimeSlot]:
        with self._connect() as conn:
            if slot_date:
                rows = conn.execute(
                    "SELECT * FROM slots WHERE is_booked = 0 AND slot_date = ? ORDER BY slot_date, start_time",
                    (slot_date,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM slots WHERE is_booked = 0 ORDER BY slot_date, start_time"
                ).fetchall()
        return [
            TimeSlot(
                slot_id=r["slot_id"],
                slot_date=r["slot_date"],
                start_time=r["start_time"],
                specialist=r["specialist"],
                is_booked=bool(r["is_booked"]),
            )
            for r in rows
        ]

    def book_slot(self, slot_id: str, customer_name: str, customer_phone: str) -> BookingRecord:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE slots SET is_booked = 1 WHERE slot_id = ? AND is_booked = 0",
                (slot_id,),
            )
            if cur.rowcount == 0:
                existing = conn.execute(
                    "SELECT is_booked FROM slots WHERE slot_id = ?", (slot_id,)
                ).fetchone()
                if existing is None:
                    raise ValueError(f"Slot {slot_id} does not exist.")
                raise ValueError(f"Slot {slot_id} is already booked.")

            booking_id = f"BK-{uuid4().hex[:8].upper()}"
            conn.execute(
                "INSERT INTO bookings (booking_id, slot_id, customer_name, customer_phone, status) "
                "VALUES (?, ?, ?, ?, 'CONFIRMED')",
                (booking_id, slot_id, customer_name.strip(), customer_phone.strip()),
            )
        return BookingRecord(
            booking_id=booking_id,
            slot_id=slot_id,
            customer_name=customer_name.strip(),
            customer_phone=customer_phone.strip(),
            status="CONFIRMED",
        )

    def cancel_booking(self, booking_id: str) -> BookingRecord:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM bookings WHERE booking_id = ?", (booking_id,)
            ).fetchone()
            if row is None:
                raise ValueError(f"Booking {booking_id} not found.")
            if row["status"] == "CANCELLED":
                raise ValueError(f"Booking {booking_id} is already cancelled.")

            conn.execute(
                "UPDATE bookings SET status = 'CANCELLED' WHERE booking_id = ?", (booking_id,)
            )
            conn.execute("UPDATE slots SET is_booked = 0 WHERE slot_id = ?", (row["slot_id"],))
        return BookingRecord(
            booking_id=row["booking_id"],
            slot_id=row["slot_id"],
            customer_name=row["customer_name"],
            customer_phone=row["customer_phone"],
            status="CANCELLED",
        )
