from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget
from src.processing.tonality_analyzer import analyze_tonality
from src.gui import canvas_palette as cp

_DRUM_LANES = [
    (49, "Crash", cp.DRUM_LANE_COLOURS[49]),
    (46, "Open Hat", cp.DRUM_LANE_COLOURS[46]),
    (42, "Closed Hat", cp.DRUM_LANE_COLOURS[42]),
    (38, "Snare", cp.DRUM_LANE_COLOURS[38]),
    (36, "Kick", cp.DRUM_LANE_COLOURS[36]),
]
_PIANO_LOW_NOTE = 36
_PIANO_HIGH_NOTE = 84


def _is_black_key(note: int) -> bool:
    return note % 12 in {1, 3, 6, 8, 10}


def _c_note_label(note: int) -> str:
    if note % 12 != 0:
        return ""
    octave = (note // 12) - 1
    return f"C{octave}"


def _empty_snapshot() -> dict:
    return {
        "total_steps": 16,
        "steps_per_beat": 4,
        "current_step": 0,
        "events": {},
    }


from .base_loop_grid_view import BaseLoopGridView


class DrumLoopGridView(BaseLoopGridView):
    """DAW-style drum grid that shows captured hits across one loop, with draw/erase/displace/empty features."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)

    def _empty_snapshot(self):
        return {
            "total_steps": 16,
            "steps_per_beat": 4,
            "current_step": 0,
            "events": {},
        }

    def _get_grid_pos(self, pos):
        margin_left = 86
        margin_right = 10
        margin_top = 8
        margin_bottom = 10
        grid_left = margin_left
        grid_top = margin_top
        grid_w = max(1, self.width() - margin_left - margin_right)
        grid_h = max(1, self.height() - margin_top - margin_bottom)
        total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
        rows = len(_DRUM_LANES)
        row_h = grid_h / float(max(1, rows))
        step_w = grid_w / float(total_steps)
        if pos.x() < grid_left or pos.x() > grid_left + grid_w:
            return None, None
        if pos.y() < grid_top or pos.y() > grid_top + grid_h:
            return None, None
        step = int((pos.x() - grid_left) / step_w) if step_w > 0 else 0
        row = int((pos.y() - grid_top) / row_h) if row_h > 0 else 0
        if step < 0 or step >= total_steps or row < 0 or row >= rows:
            return None, None
        note = _DRUM_LANES[row][0]
        return step, note

    def _find_note_at_pos(self, pos):
        margin_left = 86
        margin_right = 10
        margin_top = 8
        margin_bottom = 10
        grid_left = margin_left
        grid_top = margin_top
        grid_w = max(1, self.width() - margin_left - margin_right)
        grid_h = max(1, self.height() - margin_top - margin_bottom)
        total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
        events = self._snapshot.get("events", {})
        rows = len(_DRUM_LANES)
        row_h = grid_h / float(max(1, rows))
        step_w = grid_w / float(total_steps)
        for step, notes in events.items():
            if step < 0 or step >= total_steps:
                continue
            x = grid_left + int(step * step_w) + 1
            w = max(2, int(step_w) - 2)
            for row, (lane_note, _label, _lane_color) in enumerate(_DRUM_LANES):
                if lane_note not in notes:
                    continue
                y = grid_top + row * row_h + 2
                h = max(4, row_h - 4)
                if (x <= pos.x() <= x + w) and (y <= pos.y() <= y + h):
                    return (step, lane_note, False)
        return None

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.fillRect(self.rect(), QColor(cp.CANVAS_BG))
        margin_left = 86
        margin_right = 10
        margin_top = 8
        margin_bottom = 10
        grid_left = margin_left
        grid_top = margin_top
        grid_w = max(1, self.width() - margin_left - margin_right)
        grid_h = max(1, self.height() - margin_top - margin_bottom)
        total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
        steps_per_beat = max(1, int(self._snapshot.get("steps_per_beat", 4)))
        current_step = int(self._snapshot.get("current_step", 0)) % total_steps
        events = self._snapshot.get("events", {})
        rows = len(_DRUM_LANES)
        row_h = max(1, grid_h // max(1, rows))
        step_w = grid_w / float(total_steps)
        painter.setPen(QColor(cp.LABEL_TEXT))
        for row, (_note, label, _color) in enumerate(_DRUM_LANES):
            y = grid_top + row * row_h
            h = row_h if row < rows - 1 else (grid_top + grid_h - y)
            bg = QColor(cp.LANE_BG) if row % 2 == 0 else QColor(cp.LANE_BG_ALT)
            painter.fillRect(grid_left, y, grid_w, h, bg)
            painter.drawText(
                8,
                y,
                margin_left - 12,
                h,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )
            painter.setPen(QPen(QColor(cp.GRID_ROW_LINE), 1))
            painter.drawLine(grid_left, y, grid_left + grid_w, y)
            painter.setPen(QColor(cp.LABEL_TEXT))
        for step in range(total_steps + 1):
            x = grid_left + int(step * step_w)
            is_beat = (step % steps_per_beat) == 0
            color = QColor(cp.GRID_BEAT_LINE) if is_beat else QColor(cp.GRID_STEP_LINE)
            painter.setPen(QPen(color, 1))
            painter.drawLine(x, grid_top, x, grid_top + grid_h)
        for step, notes in events.items():
            if step < 0 or step >= total_steps:
                continue
            x = grid_left + int(step * step_w) + 1
            w = max(2, int(step_w) - 2)
            note_set = set(notes)
            for row, (lane_note, _label, lane_color) in enumerate(_DRUM_LANES):
                if lane_note not in note_set:
                    continue
                y = grid_top + row * row_h + 2
                h = max(4, row_h - 4)
                # Highlight if selected/dragged
                if (
                    self.displace_mode
                    and self._selected_note == (step, lane_note)
                    and self._mouse_down
                ):
                    painter.fillRect(x, y, w, h, cp.qcolor(cp.NOTE_SELECTED, cp.SELECTED_ALPHA))
                else:
                    painter.fillRect(x, y, w, h, QColor(lane_color))
                painter.setPen(QPen(QColor(cp.NOTE_OUTLINE), 1))
                painter.drawRect(x, y, w, h)
        playhead_x = grid_left + int(current_step * step_w)
        painter.setPen(QPen(QColor(cp.PLAYHEAD), 2))
        painter.drawLine(playhead_x, grid_top, playhead_x, grid_top + grid_h)
        painter.setPen(QPen(QColor(cp.GRID_FRAME), 1))
        painter.drawRect(grid_left, grid_top, grid_w, grid_h)


class PianoLoopView(QWidget):
    """Piano-roll style view that shows captured notes over one loop."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.low_note = _PIANO_LOW_NOTE
        self.high_note = _PIANO_HIGH_NOTE
        self._snapshot = _empty_snapshot()
        self._tonality: str | None = None
        self.setMinimumHeight(260)
        self._sequencer = None
        self.erase_mode = False
        self.draw_mode = False
        self._last_drawn_notes = set()
        self._last_erased_notes = set()
        self._mouse_down = False
        self.displace_mode = False
        self._selected_note = None
        self._drag_offset = None
        self.setMouseTracking(True)
        self._center_octave = 3

    def mousePressEvent(self, event) -> None:
        if self.displace_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = True
            self._selected_note = None
            self._drag_offset = None
            self._drag_start_pos = event.pos()
            # Find note under cursor
            note_info = self._find_note_at_pos(event.pos())
            if note_info:
                step, note, is_end = note_info
                self._selected_note = (step, note)
                self._drag_offset = (event.pos(), is_end)
        elif self.draw_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = True
            self._last_drawn_notes = set()
            self._draw_at_position(event.pos())
        elif self.erase_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = True
            self._last_erased_notes = set()
            self._erase_at_position(event.pos())

    def mouseReleaseEvent(self, event) -> None:
        if self.displace_mode and self._mouse_down and self._selected_note:
            # Only move if drag distance is significant (not a click)
            drag_dist = (
                (event.pos() - self._drag_start_pos).manhattanLength()
                if hasattr(self, "_drag_start_pos")
                else 0
            )
            if drag_dist > 2:  # Only treat as drag if moved >2px
                pos = event.pos()
                keyboard_left = 8
                keyboard_w = 56
                timeline_left = keyboard_left + keyboard_w + 4
                timeline_right_margin = 10
                top = 30
                bottom = 10
                timeline_w = max(
                    1, self.width() - timeline_left - timeline_right_margin
                )
                timeline_h = max(1, self.height() - top - bottom)
                total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
                rows = self.high_note - self.low_note + 1
                row_h = timeline_h / float(max(1, rows))
                step_w = timeline_w / float(total_steps)
                # Clamp to grid
                if (
                    pos.x() < timeline_left
                    or pos.x() > timeline_left + timeline_w
                    or pos.y() < top
                    or pos.y() > top + timeline_h
                ):
                    new_step, new_note = None, None
                else:
                    step_offset = pos.x() - timeline_left
                    row_offset = pos.y() - top
                    new_step = int(step_offset / step_w) if step_w > 0 else 0
                    new_row = int(row_offset / row_h) if row_h > 0 else 0
                    new_note = self.high_note - new_row
                    if (
                        new_step < 0
                        or new_step >= total_steps
                        or new_note < self.low_note
                        or new_note > self.high_note
                    ):
                        new_step, new_note = None, None
                orig_step, orig_note = self._selected_note
                if new_step is not None and new_note is not None:
                    # Work on a single events dict
                    events = self._snapshot.get("events", {})
                    events = {k: list(v) for k, v in events.items()}
                    # Remove the original note
                    if orig_step in events and orig_note in events[orig_step]:
                        events[orig_step].remove(orig_note)
                        if not events[orig_step]:
                            del events[orig_step]
                    # Add at new location if different
                    if (new_step, new_note) != (orig_step, orig_note):
                        if new_step not in events:
                            events[new_step] = []
                        if new_note not in events[new_step]:
                            events[new_step].append(new_note)
                    self._update_events(events)
            self._selected_note = None
            self._drag_offset = None
            self._mouse_down = False
            self.update()
        elif self.draw_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = False
            self._last_drawn_notes = set()
        elif self.erase_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = False
            self._last_erased_notes = set()

    def mouseMoveEvent(self, event) -> None:
        if self.displace_mode and self._mouse_down and self._selected_note:
            # Just update for visual feedback
            self._hover_pos = event.pos()
            self.update()
        elif self.draw_mode and self._mouse_down:
            self._draw_at_position(event.pos())
        elif self.erase_mode and self._mouse_down:
            self._erase_at_position(event.pos())

    def _find_note_at_pos(self, pos):
        """Return (step, note, is_end) if a note is under the cursor, else None."""
        if not self._snapshot:
            return None
        keyboard_left = 8
        keyboard_w = 56
        timeline_left = keyboard_left + keyboard_w + 4
        timeline_right_margin = 10
        top = 30
        bottom = 10
        timeline_w = max(1, self.width() - timeline_left - timeline_right_margin)
        timeline_h = max(1, self.height() - top - bottom)
        total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
        events = self._snapshot.get("events", {})
        rows = self.high_note - self.low_note + 1
        row_h = timeline_h / float(max(1, rows))
        step_w = timeline_w / float(total_steps)
        for step, notes in events.items():
            if step < 0 or step >= total_steps:
                continue
            x = timeline_left + int(step * step_w) + 1
            w = max(2, int(step_w) - 2)
            for note in notes:
                if note < self.low_note or note > self.high_note:
                    continue
                row = self.high_note - note
                y0 = top + int(row * row_h) + 1
                y1 = top + int((row + 1) * row_h) - 1
                h = max(2, y1 - y0)
                note_rect = (x, y0, w, h)
                if (x <= pos.x() <= x + w) and (y0 <= pos.y() <= y0 + h):
                    # If near right edge, treat as end for duplication
                    is_end = x + w - 6 <= pos.x() <= x + w
                    return (step, note, is_end)
        return None

    def _add_note(self, step, note):
        events = self._snapshot.get("events", {})
        events = {k: list(v) for k, v in events.items()}
        if step not in events:
            events[step] = []
        if note not in events[step]:
            events[step].append(note)
        self._update_events(events)

    def _remove_note(self, step, note):
        events = self._snapshot.get("events", {})
        events = {k: list(v) for k, v in events.items()}
        if step in events and note in events[step]:
            events[step].remove(note)
        self._update_events(events)

    def _update_events(self, events):
        # Update the sequencer's captured loop
        if self._sequencer:
            remaining_notes = []
            for step_num, notes_list in events.items():
                for note_val in notes_list:
                    remaining_notes.append((step_num, note_val))
            self._sequencer.transpose_captured_loop(remaining_notes)
        self.update()

    def _draw_at_position(self, pos) -> None:
        if not self._snapshot or not self._sequencer:
            return
        keyboard_left = 8
        keyboard_w = 56
        timeline_left = keyboard_left + keyboard_w + 4
        timeline_right_margin = 10
        top = 30
        bottom = 10
        timeline_w = max(1, self.width() - timeline_left - timeline_right_margin)
        timeline_h = max(1, self.height() - top - bottom)
        total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
        events = self._snapshot.get("events", {})
        rows = self.high_note - self.low_note + 1
        row_h = timeline_h / float(max(1, rows))
        step_w = timeline_w / float(total_steps)
        # Check if click is within the timeline area
        if pos.x() < timeline_left or pos.x() > timeline_left + timeline_w:
            return
        if pos.y() < top or pos.y() > top + timeline_h:
            return
        # Calculate which step and note is under the cursor
        step_offset = pos.x() - timeline_left
        row_offset = pos.y() - top
        step = int(step_offset / step_w) if step_w > 0 else 0
        row = int(row_offset / row_h) if row_h > 0 else 0
        note = self.high_note - row
        # Clamp to valid range
        if step < 0 or step >= total_steps:
            return
        if note < self.low_note or note > self.high_note:
            return
        draw_key = (step, note)
        if draw_key in self._last_drawn_notes:
            return
        # Add the note if not already present
        events = {k: list(v) for k, v in events.items()}
        if step not in events:
            events[step] = []
        if note not in events[step]:
            events[step].append(note)
            self._last_drawn_notes.add(draw_key)
            # Update the sequencer's captured loop
            remaining_notes = []
            for step_num, notes_list in events.items():
                for note_val in notes_list:
                    remaining_notes.append((step_num, note_val))
            self._sequencer.transpose_captured_loop(remaining_notes)
            self.update()

    def _erase_at_position(self, pos) -> None:
        if not self._snapshot or not self._sequencer:
            return
        keyboard_left = 8
        keyboard_w = 56
        timeline_left = keyboard_left + keyboard_w + 4
        timeline_right_margin = 10
        top = 30
        bottom = 10
        timeline_w = max(1, self.width() - timeline_left - timeline_right_margin)
        timeline_h = max(1, self.height() - top - bottom)
        total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
        events = self._snapshot.get("events", {})
        rows = self.high_note - self.low_note + 1
        row_h = timeline_h / float(max(1, rows))
        step_w = timeline_w / float(total_steps)
        # Check if click is within the timeline area
        if pos.x() < timeline_left or pos.x() > timeline_left + timeline_w:
            return
        if pos.y() < top or pos.y() > top + timeline_h:
            return
        # Calculate which step and note is under the cursor
        step_offset = pos.x() - timeline_left
        row_offset = pos.y() - top
        step = int(step_offset / step_w) if step_w > 0 else 0
        row = int(row_offset / row_h) if row_h > 0 else 0
        note = self.high_note - row
        # Clamp to valid range
        if step < 0 or step >= total_steps:
            return
        if note < self.low_note or note > self.high_note:
            return
        erase_key = (step, note)
        if erase_key in self._last_erased_notes:
            return
        # Remove the note if it exists at this step (events dict uses int keys)
        events = {k: list(v) for k, v in events.items()}
        if step in events and note in events[step]:
            events[step].remove(note)
            self._last_erased_notes.add(erase_key)
            # Update the sequencer's captured loop
            remaining_notes = []
            for step_num, notes_list in events.items():
                for note_val in notes_list:
                    remaining_notes.append((step_num, note_val))
            self._sequencer.transpose_captured_loop(remaining_notes)
            self.update()

    def set_sequencer(self, sequencer) -> None:
        self._sequencer = sequencer

    def clear(self) -> None:
        self._snapshot = _empty_snapshot()
        self._tonality = None
        self.update()

    def set_snapshot(self, snapshot: dict | None) -> None:
        self._snapshot = snapshot or _empty_snapshot()
        events = self._snapshot.get("events", {})
        all_notes = []
        for notes in events.values():
            all_notes.extend(notes)
        self._tonality = analyze_tonality(all_notes) if all_notes else None
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.fillRect(self.rect(), QColor(cp.CANVAS_BG))
        keyboard_left = 8
        keyboard_w = 56
        timeline_left = keyboard_left + keyboard_w + 4
        timeline_right_margin = 10
        top = 30
        bottom = 10
        if self._tonality:
            painter.setPen(QColor(cp.INFO_TEXT))
            painter.setFont(painter.font())
            painter.drawText(
                8,
                5,
                self.width() - 16,
                20,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                f"Tonality: {self._tonality}",
            )
        timeline_w = max(1, self.width() - timeline_left - timeline_right_margin)
        timeline_h = max(1, self.height() - top - bottom)
        total_steps = max(1, int(self._snapshot.get("total_steps", 16)))
        steps_per_beat = max(1, int(self._snapshot.get("steps_per_beat", 4)))
        current_step = int(self._snapshot.get("current_step", 0)) % total_steps
        events = self._snapshot.get("events", {})
        rows = self.high_note - self.low_note + 1
        row_h = timeline_h / float(max(1, rows))
        step_w = timeline_w / float(total_steps)
        for row in range(rows):
            note = self.high_note - row
            y0 = top + int(row * row_h)
            y1 = top + int((row + 1) * row_h)
            h = max(1, y1 - y0)
            is_black = _is_black_key(note)
            key_color = QColor(cp.KEY_BLACK) if is_black else QColor(cp.KEY_WHITE)
            key_text = QColor(cp.KEY_BLACK_TEXT) if is_black else QColor(cp.KEY_WHITE_TEXT)
            row_bg = QColor(cp.LANE_BG_ALT) if is_black else QColor(cp.LANE_BG)
            painter.fillRect(keyboard_left, y0, keyboard_w, h, key_color)
            painter.fillRect(timeline_left, y0, timeline_w, h, row_bg)
            label = _c_note_label(note)
            if label:
                painter.setPen(key_text)
                painter.drawText(
                    keyboard_left + 4,
                    y0,
                    keyboard_w - 6,
                    h,
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    label,
                )
            painter.setPen(QPen(QColor(cp.GRID_ROW_LINE), 1))
            painter.drawLine(timeline_left, y0, timeline_left + timeline_w, y0)
        for step in range(total_steps + 1):
            x = timeline_left + int(step * step_w)
            is_beat = (step % steps_per_beat) == 0
            color = QColor(cp.GRID_BEAT_LINE) if is_beat else QColor(cp.GRID_STEP_LINE)
            painter.setPen(QPen(color, 1))
            painter.drawLine(x, top, x, top + timeline_h)
        for step, notes in events.items():
            if step < 0 or step >= total_steps:
                continue
            x = timeline_left + int(step * step_w) + 1
            w = max(2, int(step_w) - 2)
            for note in notes:
                if note < self.low_note or note > self.high_note:
                    continue
                row = self.high_note - note
                y0 = top + int(row * row_h) + 1
                y1 = top + int((row + 1) * row_h) - 1
                h = max(2, y1 - y0)
                color = QColor(cp.NOTE_FILL)
                # Highlight if selected/dragged
                if (
                    self.displace_mode
                    and self._selected_note == (step, note)
                    and self._mouse_down
                ):
                    painter.fillRect(x, y0, w, h, cp.qcolor(cp.NOTE_SELECTED, cp.SELECTED_ALPHA))
                else:
                    painter.fillRect(x, y0, w, h, color)
                painter.setPen(QPen(QColor(cp.NOTE_OUTLINE), 1))
                painter.drawRect(x, y0, w, h)
        playhead_x = timeline_left + int(current_step * step_w)
        painter.setPen(QPen(QColor(cp.PLAYHEAD), 2))
        painter.drawLine(playhead_x, top, playhead_x, top + timeline_h)
        painter.setPen(QPen(QColor(cp.GRID_FRAME), 1))
        painter.drawRect(timeline_left, top, timeline_w, timeline_h)
