"""Locale-independent Spanish clock formatting for the Otelax OS desktop."""

from __future__ import annotations

from datetime import datetime

SPANISH_WEEKDAYS: tuple[str, ...] = (
    "LUNES",
    "MARTES",
    "MIÉRCOLES",
    "JUEVES",
    "VIERNES",
    "SÁBADO",
    "DOMINGO",
)

SPANISH_MONTHS: tuple[str, ...] = (
    "ENE",
    "FEB",
    "MAR",
    "ABR",
    "MAY",
    "JUN",
    "JUL",
    "AGO",
    "SEP",
    "OCT",
    "NOV",
    "DIC",
)


def format_spanish_clock(dt: datetime) -> dict[str, str]:
    weekday = SPANISH_WEEKDAYS[dt.weekday()]
    month = SPANISH_MONTHS[dt.month - 1]
    return {
        "weekday": weekday,
        "date": f"{dt.day:02d} {month} {dt.year}",
        "time": f"— {dt.hour:02d}:{dt.minute:02d} —",
    }
