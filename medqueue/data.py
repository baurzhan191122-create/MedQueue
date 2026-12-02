"""Демонстрациялық анықтамалық деректер: емханалар, дәрігерлер, жұмыс кестесі.

Барлық есімдер мен емханалар ойдан шығарылған (оқу жобасы).
"""

from __future__ import annotations

import datetime as dt

CLINICS = [
    "Астана қалалық №1 емхана",
    "Астана қалалық №4 емхана",
    "MedLine медициналық орталығы",
]

# start/end — қабылдау басталатын және аяқталатын сағат; 13:00–14:00 — түскі үзіліс.
DOCTORS = [
    {"id": 1, "name": "Айдана Ермекқызы", "role": "Терапевт", "clinic": CLINICS[0],
     "initials": "АЕ", "color": "mint", "experience": "8 жыл", "start": 9, "end": 17, "prefix": "Т"},
    {"id": 2, "name": "Данияр Нұрланұлы", "role": "Кардиолог", "clinic": CLINICS[1],
     "initials": "ДН", "color": "blue", "experience": "12 жыл", "start": 10, "end": 18, "prefix": "К"},
    {"id": 3, "name": "Аружан Бақытқызы", "role": "Педиатр", "clinic": CLINICS[0],
     "initials": "АБ", "color": "peach", "experience": "6 жыл", "start": 8, "end": 16, "prefix": "П"},
    {"id": 4, "name": "Мәдина Асқарқызы", "role": "Невропатолог", "clinic": CLINICS[2],
     "initials": "МА", "color": "lavender", "experience": "10 жыл", "start": 9, "end": 17, "prefix": "Н"},
    {"id": 5, "name": "Ерасыл Қайратұлы", "role": "Офтальмолог", "clinic": CLINICS[1],
     "initials": "ЕҚ", "color": "blue", "experience": "7 жыл", "start": 11, "end": 19, "prefix": "О"},
    {"id": 6, "name": "Жанар Серікқызы", "role": "Дерматолог", "clinic": CLINICS[2],
     "initials": "ЖС", "color": "mint", "experience": "9 жыл", "start": 9, "end": 16, "prefix": "Д"},
]

ROLES = list(dict.fromkeys(d["role"] for d in DOCTORS))

LUNCH_HOUR = 13
SLOT_MINUTES = 30
MAX_DAYS_AHEAD = 30

# Ішкі статус коды → интерфейстегі қазақша атауы
STATUS_LABELS = {
    "waiting": "Күтілуде",
    "called": "Шақырылды",
    "done": "Қабылданды",
    "no_show": "Келмеді",
    "cancelled": "Бас тартылды",
}
ACTIVE_STATUSES = ("waiting", "called")

# Тіркеуші қай статустан қай статусқа ауыстыра алады
ALLOWED_TRANSITIONS = {
    "waiting": {"called", "cancelled", "no_show"},
    "called": {"done", "no_show", "waiting"},
    "done": set(),
    "no_show": set(),
    "cancelled": set(),
}


def doctor_by_id(doctor_id: int) -> dict | None:
    return next((d for d in DOCTORS if d["id"] == doctor_id), None)


def doctor_hours(doctor: dict) -> str:
    return f"{doctor['start']:02d}:00–{doctor['end']:02d}:00"


def day_slots(doctor: dict, day: dt.date) -> list[str]:
    """Дәрігердің берілген күндегі барлық слоттары (демалыс күндері — бос тізім)."""
    if day.weekday() >= 5:  # сенбі, жексенбі — демалыс
        return []
    slots = []
    minutes = doctor["start"] * 60
    while minutes < doctor["end"] * 60:
        hour, minute = divmod(minutes, 60)
        if hour != LUNCH_HOUR:
            slots.append(f"{hour:02d}:{minute:02d}")
        minutes += SLOT_MINUTES
    return slots
