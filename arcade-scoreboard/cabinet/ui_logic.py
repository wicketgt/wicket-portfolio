#!/usr/bin/env python3
"""
Pure (pygame-free) logic for the joystick-only cabinet UI.

Everything here is unit-testable without a display or a joystick:
letter cycling, the score digit editor, the character picker,
and list navigation. arcade_ui.py wraps these with rendering/input.
"""
from __future__ import annotations

# Player picks ONE of these characters/icons with the joystick.
# It is their visual identity when they skip initials - no keyboard needed.
CHARACTERS = [
    ("star",     "★", "Star"),
    ("heart",    "♥", "Heart"),
    ("spade",    "♠", "Spade"),
    ("club",     "♣", "Club"),
    ("diamond",  "♦", "Diamond"),
    ("circle",   "●", "Circle"),
    ("triangle", "▲", "Triangle"),
    ("square",   "■", "Square"),
    ("sun",      "☀", "Sun"),
    ("moon",     "☾", "Moon"),
    ("knight",   "♞", "Knight"),
    ("crown",    "♛", "Crown"),
]
GLYPH_BY_ID = {cid: glyph for cid, glyph, _ in CHARACTERS}
LABEL_BY_ID = {cid: label for cid, _, label in CHARACTERS}

# Last char is a space (blank slot) so players can enter 1-2 letters or none.
INITIALS_CHARSET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-!? "


class InitialsEditor:
    """3 (configurable) slots; up/down cycles a letter, left/right moves slot."""

    def __init__(self, slots=3, charset=INITIALS_CHARSET, initial=""):
        self.charset = charset
        self.cursor = 0
        self.slots = []
        initial = (initial or "").upper()
        for i in range(slots):
            ch = initial[i] if i < len(initial) and initial[i] in charset else "A"
            self.slots.append(ch)

    @property
    def current(self) -> str:
        return self.slots[self.cursor]

    def cycle(self, delta: int):
        idx = self.charset.index(self.slots[self.cursor])
        self.slots[self.cursor] = self.charset[(idx + delta) % len(self.charset)]

    def move(self, delta: int) -> bool:
        """Move cursor; returns False if already at the edge."""
        nxt = self.cursor + delta
        if 0 <= nxt < len(self.slots):
            self.cursor = nxt
            return True
        return False

    def advance(self) -> bool:
        """CONFIRM behaviour: next slot. False at last slot (caller moves on)."""
        if self.cursor < len(self.slots) - 1:
            self.cursor += 1
            return True
        return False

    def clear(self):
        """Blank every slot (anonymous entry)."""
        self.slots = [" "] * len(self.slots)
        self.cursor = 0

    def text(self) -> str:
        return "".join(self.slots).strip()

    def display(self) -> str:
        return " ".join(c if c != " " else "·" for c in self.slots)


class ScoreEditor:
    """
    Joystick number pad, any length:
      up/down  = change digit (wraps 0-9)
      confirm  = lock digit, add a new digit to the right
      back     = delete last digit
      start    = done
    """

    def __init__(self, max_digits=12, initial=None):
        self.max_digits = max_digits
        if initial is not None:
            self.digits = [int(c) for c in str(abs(int(initial)))[:max_digits]] or [0]
        else:
            self.digits = [0]

    @property
    def cursor(self) -> int:
        return len(self.digits) - 1

    def cycle(self, delta: int):
        self.digits[-1] = (self.digits[-1] + delta) % 10

    def set_digit(self, value: int):
        self.digits[-1] = int(value) % 10

    def append_digit(self) -> bool:
        if len(self.digits) < self.max_digits:
            self.digits.append(0)
            return True
        return False

    def backspace(self):
        if len(self.digits) > 1:
            self.digits.pop()
        else:
            self.digits[0] = 0

    def value(self) -> int:
        return int("".join(str(d) for d in self.digits) or "0")

    def text(self) -> str:
        return f"{self.value():,}"

    def display(self) -> str:
        return " ".join(str(d) for d in self.digits)


class GridPicker:
    """Cursor over a cols-wide grid (character picker). Wraps around."""

    def __init__(self, count: int, cols=4):
        self.count = max(1, count)
        self.cols = max(1, cols)
        self.index = 0

    @property
    def rows(self) -> int:
        return (self.count + self.cols - 1) // self.cols

    def move(self, dx: int, dy: int):
        row, col = divmod(self.index, self.cols)
        row = (row + dy) % self.rows
        col = (col + dx) % self.cols
        idx = row * self.cols + col
        self.index = idx if idx < self.count else self.index

    def select(self, index: int):
        if 0 <= index < self.count:
            self.index = index


class MenuList:
    """Scrolling list cursor with wrap. `window` keeps the view near cursor."""

    def __init__(self, items, window=10):
        self.items = list(items)
        self.window = max(1, window)
        self.index = 0

    def move(self, delta: int):
        if self.items:
            self.index = (self.index + delta) % len(self.items)

    def set_items(self, items):
        self.items = list(items)
        self.index = min(self.index, max(0, len(self.items) - 1))

    @property
    def current(self):
        return self.items[self.index] if self.items else None

    def visible(self):
        """(slice, start_offset) for rendering self.window rows around cursor."""
        n = len(self.items)
        if n <= self.window:
            return self.items, 0
        start = min(max(0, self.index - self.window // 2), n - self.window)
        return self.items[start:start + self.window], start


def player_display_name(initials: str, character: str) -> str:
    """What to show on a leaderboard row: initials, else character label."""
    if initials:
        return initials
    return LABEL_BY_ID.get(character, character or "???").upper()


def format_score(score) -> str:
    return f"{int(score):,}"
