"""Colours for the custom-painted views (waveform, pitch meter, piano roll,
drum grid, beat LEDs), derived from the qt_ui_kit theme palette.

qt_ui_kit has no canvas palette yet: this module is a kit candidate.
Every value is a hex string; paint with ``QColor(canvas_palette.X)`` or
``qcolor(X, alpha)``.
"""

from __future__ import annotations

from PyQt6.QtGui import QColor
from qt_ui_kit import theme


def mix(a: str, b: str, t: float) -> str:
    """Blend colour `a` towards `b` by `t` (0..1) and return a hex string."""
    t = min(max(float(t), 0.0), 1.0)
    ca, cb = QColor(a), QColor(b)
    return QColor(
        round(ca.red() + (cb.red() - ca.red()) * t),
        round(ca.green() + (cb.green() - ca.green()) * t),
        round(ca.blue() + (cb.blue() - ca.blue()) * t),
    ).name()


def qcolor(colour: str, alpha: int = 255) -> QColor:
    """QColor for a hex colour with an optional alpha (0..255)."""
    c = QColor(colour)
    c.setAlpha(alpha)
    return c


# ── Surfaces and grid ──────────────────────────────────────────────────────
CANVAS_BG = theme.BG                 # behind the piano roll / drum grid
LANE_BG = theme.BG_CARD              # even rows / white-key rows
LANE_BG_ALT = theme.BG_PANEL         # odd rows / black-key rows
GRID_ROW_LINE = theme.SEPARATOR      # horizontal row separators
GRID_STEP_LINE = theme.BORDER        # step lines
GRID_BEAT_LINE = mix(theme.BORDER, theme.FG_DIM, 0.35)  # beat lines (stronger)
GRID_FRAME = theme.FG_DISABLED       # outline of the whole grid
LABEL_TEXT = theme.FG                # lane labels
INFO_TEXT = theme.ACCENT_TEXT        # "Tonality: ..." overlay

# ── Piano keyboard ─────────────────────────────────────────────────────────
KEY_WHITE = theme.FG
KEY_WHITE_TEXT = theme.BG
KEY_BLACK = theme.BG_INPUT
KEY_BLACK_TEXT = theme.FG_BRIGHT

# ── Notes, selection, playhead ─────────────────────────────────────────────
NOTE_FILL = theme.ACCENT
NOTE_OUTLINE = theme.BG
NOTE_SELECTED = theme.FG_BRIGHT      # paint with alpha SELECTED_ALPHA while dragged
SELECTED_ALPHA = 140
PLAYHEAD = theme.WARNING

# Drum lanes (MIDI note -> colour): kit status/text colours, one per instrument.
DRUM_LANE_COLOURS = {
    49: theme.WARNING,      # crash
    46: theme.FG,           # open hat
    42: theme.FG_DIM,       # closed hat
    38: theme.ACCENT_TEXT,  # snare
    36: theme.SUCCESS,      # kick
}

# ── Waveform and pitch meter ───────────────────────────────────────────────
WAVE_BG = theme.BG_CARD
WAVE_CENTRE = theme.BORDER
WAVE_LINE = theme.ACCENT_TEXT
METER_BG = theme.BG_CARD
METER_TEXT = theme.FG_BRIGHT
METER_TRACK = theme.BG_HOVER
METER_GOOD = theme.SUCCESS           # confidence > 0.6
METER_WEAK = theme.WARNING

# ── Beat LEDs ──────────────────────────────────────────────────────────────
LED_OFF = theme.BG_HOVER
LED_ON = theme.SUCCESS               # full intensity (start of the beat)
LED_ON_DIM = mix(theme.BG_HOVER, theme.SUCCESS, 0.35)  # end of the beat
LED_BORDER = theme.SUCCESS
