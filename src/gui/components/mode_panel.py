from __future__ import annotations

from typing import Callable, TYPE_CHECKING

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QGroupBox,
    QSlider,
    QTabWidget,
)

from config.settings import AppSettings
from src.processing.tonality_analyzer import analyze_tonality
from src.processing.transposition import (
    transpose_notes_by_semitones,
    transpose_notes_by_octave,
    transpose_to_next_tonality,
)

if TYPE_CHECKING:
    from src.modes.drum_sequencer import DrumSequencer


_DRUM_LANES: list[tuple[int, str, str]] = [
    (49, "Crash", "#f5c542"),
    (46, "Open Hat", "#89b4fa"),
    (42, "Closed Hat", "#74c7ec"),
    (38, "Snare", "#f38ba8"),
    (36, "Kick", "#a6e3a1"),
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


class DrumLoopGridView(QWidget):
    """DAW-style drum grid that shows captured hits across one loop."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._snapshot = _empty_snapshot()
        self._sequencer = None
        self.setMinimumHeight(220)

    def set_sequencer(self, sequencer) -> None:
        """Provide sequencer reference for erase functionality."""
        self._sequencer = sequencer

    def clear(self) -> None:
        self._snapshot = _empty_snapshot()
        self.update()

    def set_snapshot(self, snapshot: dict | None) -> None:
        self._snapshot = snapshot or _empty_snapshot()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.fillRect(self.rect(), QColor("#0f1319"))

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

        painter.setPen(QColor("#c9d1d9"))
        for row, (_note, label, _color) in enumerate(_DRUM_LANES):
            y = grid_top + row * row_h
            h = row_h if row < rows - 1 else (grid_top + grid_h - y)
            bg = QColor("#161d26") if row % 2 == 0 else QColor("#131922")
            painter.fillRect(grid_left, y, grid_w, h, bg)
            painter.drawText(
                8,
                y,
                margin_left - 12,
                h,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

            painter.setPen(QPen(QColor("#2c3642"), 1))
            painter.drawLine(grid_left, y, grid_left + grid_w, y)
            painter.setPen(QColor("#c9d1d9"))

        for step in range(total_steps + 1):
            x = grid_left + int(step * step_w)
            is_beat = (step % steps_per_beat) == 0
            color = QColor("#3f4b59") if is_beat else QColor("#27303a")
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
                painter.fillRect(x, y, w, h, QColor(lane_color))
                painter.setPen(QPen(QColor("#0a0f14"), 1))
                painter.drawRect(x, y, w, h)

        playhead_x = grid_left + int(current_step * step_w)
        painter.setPen(QPen(QColor("#ffd166"), 2))
        painter.drawLine(playhead_x, grid_top, playhead_x, grid_top + grid_h)

        painter.setPen(QPen(QColor("#4b5563"), 1))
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
        self._sequencer = None  # Reference to sequencer for updating captured notes

        # Erase mode
        self.erase_mode = False
        self.setMouseTracking(True)
        self._last_erased_notes = set()  # Track notes already erased in this drag
        self._mouse_down = False

    def set_sequencer(self, sequencer) -> None:
        """Set the sequencer reference for updating captured notes."""
        self._sequencer = sequencer

    def clear(self) -> None:
        self._snapshot = _empty_snapshot()
        self._tonality = None
        self.update()

    def set_snapshot(self, snapshot: dict | None) -> None:
        self._snapshot = snapshot or _empty_snapshot()
        # Calculate tonality from all notes in the captured loop
        events = self._snapshot.get("events", {})
        all_notes = []
        for notes in events.values():
            all_notes.extend(notes)
        self._tonality = analyze_tonality(all_notes) if all_notes else None
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.fillRect(self.rect(), QColor("#10131a"))

        keyboard_left = 8
        keyboard_w = 56
        timeline_left = keyboard_left + keyboard_w + 4
        timeline_right_margin = 10
        top = 30  # Increased to make room for tonality label
        bottom = 10

        # Draw tonality label at the top
        if self._tonality:
            painter.setPen(QColor("#89b4fa"))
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
            key_color = QColor("#1d2530") if is_black else QColor("#dce3ea")
            key_text = QColor("#f8fafc") if is_black else QColor("#1a2027")
            row_bg = QColor("#18202a") if is_black else QColor("#1f2832")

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

            painter.setPen(QPen(QColor("#2a3440"), 1))
            painter.drawLine(timeline_left, y0, timeline_left + timeline_w, y0)

        for step in range(total_steps + 1):
            x = timeline_left + int(step * step_w)
            is_beat = (step % steps_per_beat) == 0
            color = QColor("#445261") if is_beat else QColor("#2a3340")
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
                color = QColor.fromHsv((note * 7) % 360, 170, 235)
                painter.fillRect(x, y0, w, h, color)
                painter.setPen(QPen(QColor("#0b1118"), 1))
                painter.drawRect(x, y0, w, h)

        playhead_x = timeline_left + int(current_step * step_w)
        painter.setPen(QPen(QColor("#ffd166"), 2))
        painter.drawLine(playhead_x, top, playhead_x, top + timeline_h)

        painter.setPen(QPen(QColor("#4b5563"), 1))
        painter.drawRect(timeline_left, top, timeline_w, timeline_h)

    def mousePressEvent(self, event) -> None:
        """Start erasing notes on left mouse click."""
        if self.erase_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = True
            self._last_erased_notes = set()
            self._erase_at_position(event.pos())

    def mouseReleaseEvent(self, event) -> None:
        """Stop erasing on mouse release."""
        if self.erase_mode and event.button() == Qt.MouseButton.LeftButton:
            self._mouse_down = False
            self._last_erased_notes = set()

    def mouseMoveEvent(self, event) -> None:
        """Erase notes while mouse is held down in erase mode."""
        if self.erase_mode and self._mouse_down:
            self._erase_at_position(event.pos())

    def _erase_at_position(self, pos) -> None:
        """Remove any note at the given pixel position."""
        if not self._snapshot:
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

        # Track which notes we've erased to avoid duplicates in one drag
        erase_key = (step, note)
        if erase_key in self._last_erased_notes:
            return

        # Remove the note if it exists at this step (events dict uses int keys)
        if step in events and note in events[step]:
            # Convert tuple to list for modification
            events[step] = list(events[step])
            events[step].remove(note)
            self._last_erased_notes.add(erase_key)

            # Update the sequencer's captured loop
            if self._sequencer:
                # Collect all remaining notes from the events
                remaining_notes = []
                for step_num, notes_list in events.items():
                    for note_val in notes_list:
                        remaining_notes.append((step_num, note_val))
                # Update the sequencer
                self._sequencer.transpose_captured_loop(remaining_notes)

            self.update()


class ModePanel(QWidget):
    """Capture control panel: Keyboard/Drums tabs + live loop views + transport."""

    mode_changed = pyqtSignal(
        str
    )  # Emitted when mode switches; arg is "keyboard" or "drum"

    def __init__(
        self,
        settings: AppSettings,
        on_start: Callable,
        on_stop: Callable,
        parent=None,
    ):
        super().__init__(parent)
        self.settings = settings
        self._on_start = on_start
        self._on_stop = on_stop
        self._running = False
        self._sequencer: DrumSequencer | None = None
        self._midi_output = None
        self._playback_active = False
        self._build_ui()

        self._capture_timer = QTimer(self)
        self._capture_timer.setInterval(40)
        self._capture_timer.timeout.connect(self._refresh_capture_views)
        self._capture_timer.start()

        self._playback_timer = QTimer(self)
        self._playback_timer.setInterval(50)  # 50ms update for smooth playback
        self._playback_timer.timeout.connect(self._playback_tick)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # -- Capture tabs --
        self.capture_tabs = QTabWidget()

        keyboard_tab = QWidget()
        keyboard_layout = QVBoxLayout(keyboard_tab)
        key_desc = QLabel(
            "Captured note commands are drawn on a piano roll over one loop."
        )
        key_desc.setWordWrap(True)
        keyboard_layout.addWidget(key_desc)

        # Tonality display
        self.tonality_label = QLabel("Tonality: —")
        self.tonality_label.setStyleSheet(
            "QLabel { color: #89b4fa; font-weight: bold; font-size: 12px; }"
        )
        keyboard_layout.addWidget(self.tonality_label)

        # -- Transpose controls --
        transpose_group = QGroupBox("Transpose")
        transpose_layout = QVBoxLayout(transpose_group)

        # Single row: all transpose pairs side by side
        transpose_row = QHBoxLayout()

        transpose_row.addWidget(QLabel("Semitone:"))
        self.semitone_down_btn = QPushButton("▼")
        self.semitone_down_btn.setMaximumWidth(40)
        self.semitone_down_btn.clicked.connect(self._transpose_semitone_down)
        transpose_row.addWidget(self.semitone_down_btn)
        self.semitone_up_btn = QPushButton("▲")
        self.semitone_up_btn.setMaximumWidth(40)
        self.semitone_up_btn.clicked.connect(self._transpose_semitone_up)
        transpose_row.addWidget(self.semitone_up_btn)

        transpose_row.addSpacing(18)

        transpose_row.addWidget(QLabel("Octave:"))
        self.octave_down_btn = QPushButton("▼")
        self.octave_down_btn.setMaximumWidth(40)
        self.octave_down_btn.clicked.connect(self._transpose_octave_down)
        transpose_row.addWidget(self.octave_down_btn)
        self.octave_up_btn = QPushButton("▲")
        self.octave_up_btn.setMaximumWidth(40)
        self.octave_up_btn.clicked.connect(self._transpose_octave_up)
        transpose_row.addWidget(self.octave_up_btn)

        transpose_row.addSpacing(18)

        transpose_row.addWidget(QLabel("Tonality:"))
        self.tonality_down_btn = QPushButton("▼")
        self.tonality_down_btn.setMaximumWidth(40)
        self.tonality_down_btn.clicked.connect(self._transpose_tonality_down)
        transpose_row.addWidget(self.tonality_down_btn)
        self.tonality_up_btn = QPushButton("▲")
        self.tonality_up_btn.setMaximumWidth(40)
        self.tonality_up_btn.clicked.connect(self._transpose_tonality_up)
        transpose_row.addWidget(self.tonality_up_btn)

        # Erase button
        transpose_row.addSpacing(18)
        self.erase_btn = QPushButton("🗑️ Erase")
        self.erase_btn.setCheckable(True)
        self.erase_btn.setMaximumWidth(100)
        self.erase_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #6c757d; 
                color: white; 
                font-weight: bold;
                border-radius: 3px;
                padding: 4px 8px;
            }
            QPushButton:checked {
                background-color: #e74c3c;
                border: 2px solid #c0392b;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
            QPushButton:checked:hover {
                background-color: #d62c1a;
            }
            """
        )
        self.erase_btn.clicked.connect(self._toggle_erase_mode)
        transpose_row.addWidget(self.erase_btn)

        self.empty_grid_btn = QPushButton("🧹 Empty Grid")
        self.empty_grid_btn.setMaximumWidth(130)
        self.empty_grid_btn.setStyleSheet(
            "background-color: #f39c12; color: white; font-weight: bold;"
        )
        self.empty_grid_btn.clicked.connect(self._empty_grid)
        transpose_row.addWidget(self.empty_grid_btn)

        transpose_row.addStretch()

        transpose_layout.addLayout(transpose_row)

        keyboard_layout.addWidget(transpose_group)

        self.keyboard_roll = PianoLoopView()
        keyboard_layout.addWidget(self.keyboard_roll, stretch=1)

        drums_tab = QWidget()
        drums_layout = QVBoxLayout(drums_tab)
        drum_desc = QLabel(
            "Captured drum commands are drawn on a DAW-style drum grid over one loop."
        )
        drum_desc.setWordWrap(True)
        drums_layout.addWidget(drum_desc)
        self.drum_grid = DrumLoopGridView()
        drums_layout.addWidget(self.drum_grid, stretch=1)

        self.capture_tabs.addTab(keyboard_tab, "Keyboard")
        self.capture_tabs.addTab(drums_tab, "Drums")
        self.capture_tabs.setCurrentIndex(0 if self.settings.mode == "keyboard" else 1)
        self.capture_tabs.currentChanged.connect(self._on_capture_tab_changed)
        layout.addWidget(self.capture_tabs, stretch=1)

        # -- Pitch detection sensitivity (confidence threshold) --
        sens_group = QGroupBox("Pitch Detection Sensitivity")
        sens_layout = QHBoxLayout(sens_group)
        sens_layout.addWidget(QLabel("Low"))
        self.sensitivity_slider = QSlider(Qt.Orientation.Horizontal)
        self.sensitivity_slider.setRange(10, 90)
        self.sensitivity_slider.setValue(50)
        self.sensitivity_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.sensitivity_slider.setTickInterval(10)
        sens_layout.addWidget(self.sensitivity_slider, stretch=1)
        sens_layout.addWidget(QLabel("High"))
        layout.addWidget(sens_group)

        # -- Start / Stop --
        ctrl_layout = QHBoxLayout()
        self.start_btn = QPushButton("▶  Start")
        self.start_btn.setMinimumHeight(44)
        self.start_btn.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold; font-size: 14px;")
        self.start_btn.clicked.connect(self._start)

        self.stop_btn = QPushButton("■  Stop")
        self.stop_btn.setMinimumHeight(44)
        self.stop_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; font-size: 14px;")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop)

        self.playback_btn = QPushButton("🎤  Playback")
        self.playback_btn.setCheckable(True)
        self.playback_btn.setMinimumHeight(44)
        self.playback_btn.setStyleSheet(
            "background-color: #9b59b6; color: white; font-weight: bold; font-size: 14px;"
        )
        self.playback_btn.setEnabled(False)
        self.playback_btn.clicked.connect(self._toggle_playback)

        self.save_loop_btn = QPushButton("💾  Save Loop")
        self.save_loop_btn.setMinimumHeight(44)
        self.save_loop_btn.setStyleSheet(
            "background-color: #3498db; color: white; font-weight: bold; font-size: 14px;"
        )
        self.save_loop_btn.setEnabled(False)

        ctrl_layout.addWidget(self.start_btn)
        ctrl_layout.addWidget(self.stop_btn)
        ctrl_layout.addWidget(self.playback_btn)
        ctrl_layout.addWidget(self.save_loop_btn)
        layout.addLayout(ctrl_layout)

    # ------------------------------------------------------------------

    def attach_sequencer(self, sequencer: "DrumSequencer | None") -> None:
        if sequencer is None:
            # Keep the last sequencer reference so loop edits still work while stopped.
            return
        self._sequencer = sequencer
        # Provide sequencer reference to views for erase functionality
        self.keyboard_roll.set_sequencer(sequencer)
        self.drum_grid.set_sequencer(sequencer)
        self._refresh_capture_views()

    def _refresh_capture_views(self) -> None:
        if self._sequencer is None:
            return
        snapshot = self._sequencer.get_loop_snapshot()
        self.keyboard_roll.set_snapshot(snapshot)
        self.drum_grid.set_snapshot(snapshot)
        # Update the tonality label
        if self.keyboard_roll._tonality:
            self.tonality_label.setText(f"Tonality: {self.keyboard_roll._tonality}")
        else:
            self.tonality_label.setText("Tonality: —")

    def _on_capture_tab_changed(self, index: int):
        self.settings.mode = "keyboard" if index == 0 else "drum"
        self.mode_changed.emit(self.settings.mode)

    def _start(self):
        self._running = True
        self.capture_tabs.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.playback_btn.setEnabled(False)  # Disable playback during capture
        self._on_start()

    def _stop(self):
        self._running = False
        self.capture_tabs.setEnabled(True)
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

        # Stop playback if active
        if self._playback_active:
            self._stop_playback()

        # Enable playback if there are captured notes
        snapshot = self._sequencer.get_loop_snapshot() if self._sequencer else None
        has_notes = bool(
            snapshot and snapshot.get("events") and any(snapshot["events"].values())
        )
        self.playback_btn.setEnabled(has_notes)
        self.save_loop_btn.setEnabled(True)  # Can save after capturing
        self._on_stop()

    def get_current_loop_data(self) -> tuple[str, dict, dict] | None:
        """
        Get the current captured loop data.

        Returns:
            Tuple of (mode, events, loop_metadata) or None if no loop captured
        """
        if self._sequencer is None:
            return None

        snapshot = self._sequencer.get_loop_snapshot()
        events = snapshot.get("events", {})

        if not events:
            return None

        mode = self.settings.mode  # "keyboard" or "drum"

        loop_metadata = {
            "total_steps": snapshot.get("total_steps", 16),
            "steps_per_beat": snapshot.get("steps_per_beat", 4),
            "beats_per_measure": snapshot.get("beats_per_measure", 4),
            "measures_per_loop": snapshot.get("measures_per_loop", 2),
        }

        return mode, events, loop_metadata

    def load_loop_data(self, mode: str, events: dict, loop_metadata: dict) -> None:
        """
        Load loop data into the sequencer visualization.

        Args:
            mode: "keyboard" or "drum"
            events: Loop events dict {step: [notes], ...}
            loop_metadata: Loop metadata dict
        """
        if self._sequencer is None:
            return

        # Set the mode
        mode_index = 0 if mode == "keyboard" else 1
        self.capture_tabs.setCurrentIndex(mode_index)

        # Replace the captured loop with the loaded data
        self._sequencer.transpose_captured_loop(
            [(int(step), note) for step, notes in events.items() for note in notes]
        )

        # Refresh display
        self._refresh_capture_views()

    @property
    def confidence_threshold(self) -> float:
        return self.sensitivity_slider.value() / 100.0

    # ------------------------------------------------------------------
    # Transposition handlers
    # ------------------------------------------------------------------

    def _transpose_semitone_up(self) -> None:
        """Transpose all notes up by one semitone."""
        if self._sequencer is None:
            return
        notes = self._sequencer.get_captured_notes()
        transposed = transpose_notes_by_semitones(notes, 1)
        self._sequencer.transpose_captured_loop(transposed)
        self._refresh_capture_views()

    def _transpose_semitone_down(self) -> None:
        """Transpose all notes down by one semitone."""
        if self._sequencer is None:
            return
        notes = self._sequencer.get_captured_notes()
        transposed = transpose_notes_by_semitones(notes, -1)
        self._sequencer.transpose_captured_loop(transposed)
        self._refresh_capture_views()

    def _transpose_octave_up(self) -> None:
        """Transpose all notes up by one octave."""
        if self._sequencer is None:
            return
        notes = self._sequencer.get_captured_notes()
        transposed = transpose_notes_by_octave(notes, 1)
        self._sequencer.transpose_captured_loop(transposed)
        self._refresh_capture_views()

    def _transpose_octave_down(self) -> None:
        """Transpose all notes down by one octave."""
        if self._sequencer is None:
            return
        notes = self._sequencer.get_captured_notes()
        transposed = transpose_notes_by_octave(notes, -1)
        self._sequencer.transpose_captured_loop(transposed)
        self._refresh_capture_views()

    def _transpose_tonality_up(self) -> None:
        """Transpose to the next tonality up."""
        if self._sequencer is None:
            return
        notes = self._sequencer.get_captured_notes()
        transposed = transpose_to_next_tonality(notes, direction=1)
        self._sequencer.transpose_captured_loop(transposed)
        self._refresh_capture_views()

    def _transpose_tonality_down(self) -> None:
        """Transpose to the next tonality down."""
        if self._sequencer is None:
            return
        notes = self._sequencer.get_captured_notes()
        transposed = transpose_to_next_tonality(notes, direction=-1)
        self._sequencer.transpose_captured_loop(transposed)
        self._refresh_capture_views()

    def _toggle_erase_mode(self) -> None:
        """Toggle erase mode on/off."""
        self.keyboard_roll.erase_mode = self.erase_btn.isChecked()
        self.keyboard_roll._mouse_down = False
        self.keyboard_roll._last_erased_notes = set()
        # Change cursor to indicate erase mode
        if self.erase_btn.isChecked():
            self.keyboard_roll.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.keyboard_roll.setCursor(Qt.CursorShape.ArrowCursor)
        self.keyboard_roll.update()

    def _empty_grid(self) -> None:
        """Clear all notes from the current captured loop."""
        if self._sequencer is None:
            return

        if self._playback_active:
            self._stop_playback()

        self._sequencer.transpose_captured_loop([])
        self._refresh_capture_views()
        self.playback_btn.setEnabled(False)
        self.save_loop_btn.setEnabled(False)

    def set_midi_output(self, midi_output) -> None:
        """Set the MIDI output for playback."""
        self._midi_output = midi_output

    def _toggle_playback(self) -> None:
        """Toggle playback of captured loop."""
        if self.playback_btn.isChecked():
            self._start_playback()
        else:
            self._stop_playback()

    def _start_playback(self) -> None:
        """Start playing back the captured loop."""
        if not self._midi_output or not self._sequencer:
            self.playback_btn.setChecked(False)
            return

        snapshot = self._sequencer.get_loop_snapshot()
        if not snapshot or not snapshot.get("events"):
            self.playback_btn.setChecked(False)
            return

        self._playback_active = True
        self._playback_step = 0
        self._playback_total_steps = snapshot.get("total_steps", 16)
        self._playback_events = snapshot.get("events", {})
        self._playback_active_notes = {}  # Track playing notes per channel
        self._playback_tick_count = 0
        self._playback_bpm = self.settings.drum_sequencer.bpm
        self._playback_steps_per_beat = self.settings.drum_sequencer.steps_per_beat
        self._timer_interval_ms = 50  # From playback_timer interval
        # ms per step = (60000 ms/min / BPM) / steps_per_beat
        self._ms_per_step = (60000 / self._playback_bpm) / self._playback_steps_per_beat
        self._ticks_per_step = self._ms_per_step / self._timer_interval_ms
        self._playback_last_step = -1
        self._playback_timer.start()

    def _stop_playback(self) -> None:
        """Stop playback and silence all notes."""
        self._playback_timer.stop()
        self._playback_active = False

        # Send note-offs for all active notes
        if self._midi_output:
            for channel, notes in self._playback_active_notes.items():
                for note in notes:
                    self._midi_output.send_note_off(note, channel)

        self._playback_active_notes = {}
        self.playback_btn.setChecked(False)

    def _playback_tick(self) -> None:
        """Playback timer callback to emit notes at appropriate times."""
        if not self._playback_active or not self._midi_output:
            self._stop_playback()
            return

        self._playback_tick_count += 1

        # Calculate current step based on ticks
        current_step = (
            int(self._playback_tick_count / self._ticks_per_step)
            if self._ticks_per_step > 0
            else 0
        )
        current_step = current_step % max(1, self._playback_total_steps)

        # Only update notes when step changes
        if current_step == self._playback_last_step:
            return

        self._playback_last_step = current_step

        # Turn off notes from previous step
        for channel, notes in list(self._playback_active_notes.items()):
            for note in list(notes):
                self._midi_output.send_note_off(note, channel)
                notes.discard(note)

        # Turn on notes for current step
        step_key = str(current_step)
        if step_key in self._playback_events:
            for note in self._playback_events[step_key]:
                channel = 1  # Default channel
                # Use channel 10 for drum mode
                if self.settings.mode == "drum":
                    channel = 10

                self._midi_output.send_note_on(note, 100, channel)
                if channel not in self._playback_active_notes:
                    self._playback_active_notes[channel] = set()
                self._playback_active_notes[channel].add(note)
