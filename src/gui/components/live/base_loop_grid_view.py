from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget

class BaseLoopGridView(QWidget):
    """Base class for piano/drum grid views with draw, erase, displace, and empty grid features."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._snapshot = self._empty_snapshot()
        self._sequencer = None
        self.erase_mode = False
        self.draw_mode = False
        self.displace_mode = False
        self._last_drawn_notes = set()
        self._last_erased_notes = set()
        self._mouse_down = False
        self._selected_note = None
        self._drag_offset = None
        self._drag_start_pos = None
        self.setMouseTracking(True)

    def set_sequencer(self, sequencer) -> None:
        self._sequencer = sequencer

    def clear(self) -> None:
        self._snapshot = self._empty_snapshot()
        self.update()

    def set_snapshot(self, snapshot: dict | None) -> None:
        self._snapshot = snapshot or self._empty_snapshot()
        self.update()

    def mousePressEvent(self, event) -> None:
        if self.displace_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = True
            self._selected_note = None
            self._drag_offset = None
            self._drag_start_pos = event.pos()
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
            drag_dist = (
                (event.pos() - self._drag_start_pos).manhattanLength()
                if self._drag_start_pos is not None else 0
            )
            if drag_dist > 2:
                new_step, new_note = self._get_grid_pos(event.pos())
                orig_step, orig_note = self._selected_note
                if new_step is not None and new_note is not None:
                    events = self._snapshot.get("events", {})
                    events = {k: list(v) for k, v in events.items()}
                    if orig_step in events and orig_note in events[orig_step]:
                        events[orig_step].remove(orig_note)
                        if not events[orig_step]:
                            del events[orig_step]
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
            self._hover_pos = event.pos()
            self.update()
        elif self.draw_mode and self._mouse_down:
            self._draw_at_position(event.pos())
        elif self.erase_mode and self._mouse_down:
            self._erase_at_position(event.pos())

    def _draw_at_position(self, pos):
        step, note = self._get_grid_pos(pos)
        if step is None or note is None:
            return
        draw_key = (step, note)
        if draw_key in self._last_drawn_notes:
            return
        events = {k: list(v) for k, v in self._snapshot.get("events", {}).items()}
        if step not in events:
            events[step] = []
        if note not in events[step]:
            events[step].append(note)
            self._last_drawn_notes.add(draw_key)
            self._update_events(events)

    def _erase_at_position(self, pos):
        step, note = self._get_grid_pos(pos)
        if step is None or note is None:
            return
        erase_key = (step, note)
        if erase_key in self._last_erased_notes:
            return
        events = {k: list(v) for k, v in self._snapshot.get("events", {}).items()}
        if step in events and note in events[step]:
            events[step].remove(note)
            self._last_erased_notes.add(erase_key)
            if not events[step]:
                del events[step]
            self._update_events(events)

    def _update_events(self, events):
        if self._sequencer:
            remaining_notes = []
            for step_num, notes_list in events.items():
                for note_val in notes_list:
                    remaining_notes.append((step_num, note_val))
            self._sequencer.transpose_captured_loop(remaining_notes)
        self.update()

    def _empty_snapshot(self):
        # To be implemented by subclass
        raise NotImplementedError

    def _get_grid_pos(self, pos):
        # To be implemented by subclass
        raise NotImplementedError

    def _find_note_at_pos(self, pos):
        # To be implemented by subclass
        raise NotImplementedError
