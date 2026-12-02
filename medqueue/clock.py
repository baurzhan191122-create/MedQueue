"""Уақыт белдеуі: Қазақстан 2024 жылдың 1 наурызынан бастап бірыңғай UTC+5 уақытында.

Сервер (мысалы, Render) UTC бойынша жұмыс істейді, сондықтан «бүгін» мен «қазір»
әрдайым жергілікті уақыт бойынша есептеледі.
"""

from __future__ import annotations

import datetime as dt

KZ_TZ = dt.timezone(dt.timedelta(hours=5), name="KZ")


def now() -> dt.datetime:
    return dt.datetime.now(KZ_TZ).replace(tzinfo=None)


def today() -> dt.date:
    return now().date()
