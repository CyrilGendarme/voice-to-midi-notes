from __future__ import annotations

from typing import Callable, TYPE_CHECKING

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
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
from src.processing.transposition import (
    transpose_notes_by_semitones,
    transpose_notes_by_octave,
    transpose_to_next_tonality,
)
from .loop_views import DrumLoopGridView, PianoLoopView
from src.gui.controllers.loop_playback_controller import LoopPlaybackController
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from src.modes.drum_sequencer import DrumSequencer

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
        self._current_octave = 3  # Middle C octave by default
        self._build_ui()
        self._update_keyboard_range()

        self._capture_timer = QTimer(self)
        self._capture_timer.setInterval(40)
        self._capture_timer.timeout.connect(self._refresh_capture_views)
        self._capture_timer.start()

        # Playback timer and logic moved to LoopPlaybackController
        self._playback_controller = LoopPlaybackController(
            sequencer=None,
            midi_output=None,
            settings=self.settings,
        )

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # -- Tonality and Octave display (side by side)
        tonality_octave_row = QHBoxLayout()
        self.tonality_label = QLabel("Tonality: —")
        self.tonality_label.setStyleSheet(
            "QLabel { color: #89b4fa; font-weight: bold; font-size: 12px; }"
        )
        tonality_octave_row.addWidget(self.tonality_label)
        self.octave_label = QLabel()
        self.octave_label.setStyleSheet(
            "QLabel { color: #89b4fa; font-weight: bold; font-size: 12px; }"
        )
        self._update_octave_label()
        tonality_octave_row.addWidget(self.octave_label)
        tonality_octave_row.addStretch()
        layout.addLayout(tonality_octave_row)

        # -- Draw/Erase/Displace/Empty Grid controls (shared for both tabs) --
        controls_row = QHBoxLayout()

        self.draw_btn = QPushButton("✏️ Draw")
        self.draw_btn.setCheckable(True)
        self.draw_btn.setMaximumWidth(100)
        self.draw_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #6c757d;
                color: white;
                font-weight: bold;
                border-radius: 3px;
                padding: 4px 8px;
            }
            QPushButton:checked {
                background-color: #2980b9;
                border: 2px solid #2471a3;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
            QPushButton:checked:hover {
                background-color: #1c5a8a;
            }
            """
        )
        self.draw_btn.clicked.connect(self._toggle_draw_mode)
        controls_row.addWidget(self.draw_btn)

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
        controls_row.addWidget(self.erase_btn)

        self.displace_btn = QPushButton("↔️ Displace")
        self.displace_btn.setCheckable(True)
        self.displace_btn.setMaximumWidth(100)
        self.displace_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #6c757d;
                color: white;
                font-weight: bold;
                border-radius: 3px;
                padding: 4px 8px;
            }
            QPushButton:checked {
                background-color: #27ae60;
                border: 2px solid #229954;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
            QPushButton:checked:hover {
                background-color: #1e8449;
            }
            """
        )
        self.displace_btn.clicked.connect(self._toggle_displace_mode)
        controls_row.addWidget(self.displace_btn)

        self.empty_grid_btn = QPushButton("🧹 Empty Grid")
        self.empty_grid_btn.setMaximumWidth(130)
        self.empty_grid_btn.setStyleSheet(
            "background-color: #f39c12; color: white; font-weight: bold;"
        )
        self.empty_grid_btn.clicked.connect(self._empty_grid)
        controls_row.addWidget(self.empty_grid_btn)

        controls_row.addStretch()
        layout.addLayout(controls_row)

        # -- Capture tabs --
        self.capture_tabs = QTabWidget()

        keyboard_tab = QWidget()
        keyboard_layout = QVBoxLayout(keyboard_tab)
        key_desc = QLabel(
            "Captured note commands are drawn on a piano roll over one loop."
        )
        key_desc.setWordWrap(True)
        keyboard_layout.addWidget(key_desc)

        # Transpose controls (keyboard only)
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
        self.octave_down_btn.clicked.connect(self._octave_down)
        transpose_row.addWidget(self.octave_down_btn)
        self.octave_up_btn = QPushButton("▲")
        self.octave_up_btn.setMaximumWidth(40)
        self.octave_up_btn.clicked.connect(self._octave_up)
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
        self._playback_controller.set_sequencer(sequencer)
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
        if self._playback_controller.is_active():
            self._playback_controller.stop()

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

    def _octave_up(self) -> None:
        """Shift the keyboard view up by one octave and transpose all notes up by one octave."""
        if self._sequencer is not None:
            notes = self._sequencer.get_captured_notes()
            transposed = transpose_notes_by_octave(notes, 1)
            self._sequencer.transpose_captured_loop(transposed)
        self._current_octave += 1
        self._update_keyboard_range()
        self._update_octave_label()
        self._refresh_capture_views()

    def _octave_down(self) -> None:
        """Shift the keyboard view down by one octave and transpose all notes down by one octave."""
        if self._sequencer is not None:
            notes = self._sequencer.get_captured_notes()
            transposed = transpose_notes_by_octave(notes, -1)
            self._sequencer.transpose_captured_loop(transposed)
        self._current_octave -= 1
        self._update_keyboard_range()
        self._update_octave_label()
        self._refresh_capture_views()

    def _update_keyboard_range(self):
        # Always show two full octaves, centered on the current octave
        # Center note is C of the selected octave
        center = self._current_octave * 12 + 12  # C-1 is MIDI 12
        self.keyboard_roll.low_note = center - 12  # Start one octave below center
        self.keyboard_roll.high_note = (
            center + 11
        )  # End one octave above center (inclusive)

    def _update_octave_label(self):
        self.octave_label.setText(f"Octave: {self._current_octave}")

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
        """Toggle erase mode on/off for the active grid."""
        grid = self._get_active_grid()
        grid.erase_mode = self.erase_btn.isChecked()
        grid.draw_mode = False
        grid.displace_mode = False
        self.draw_btn.setChecked(False)
        self.displace_btn.setChecked(False)
        grid._mouse_down = False
        grid._last_erased_notes = set()
        # Change cursor to indicate erase mode
        if self.erase_btn.isChecked():
            grid.setCursor(Qt.CursorShape.CrossCursor)
        else:
            grid.setCursor(Qt.CursorShape.ArrowCursor)
        grid.update()

    def _toggle_draw_mode(self) -> None:
        """Toggle draw mode on/off for the active grid."""
        grid = self._get_active_grid()
        grid.draw_mode = self.draw_btn.isChecked()
        grid.erase_mode = False
        grid.displace_mode = False
        self.erase_btn.setChecked(False)
        self.displace_btn.setChecked(False)
        grid._mouse_down = False
        grid._last_drawn_notes = set()
        # Change cursor to indicate draw mode
        if self.draw_btn.isChecked():
            grid.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            grid.setCursor(Qt.CursorShape.ArrowCursor)
        grid.update()

    def _toggle_displace_mode(self) -> None:
        """Toggle displace mode on/off for the active grid."""
        grid = self._get_active_grid()
        grid.displace_mode = self.displace_btn.isChecked()
        grid.draw_mode = False
        grid.erase_mode = False
        self.draw_btn.setChecked(False)
        self.erase_btn.setChecked(False)
        grid._mouse_down = False
        # Change cursor to indicate displace mode
        if self.displace_btn.isChecked():
            grid.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            grid.setCursor(Qt.CursorShape.ArrowCursor)
        grid.update()

    def _empty_grid(self) -> None:
        """Clear all notes from the current captured loop."""
        if self._sequencer is None:
            return
        if self._playback_controller.is_active():
            self._playback_controller.stop()
        self._sequencer.transpose_captured_loop([])
        self._refresh_capture_views()
        self.playback_btn.setEnabled(False)
        self.save_loop_btn.setEnabled(False)
        # Also clear grid UI state
        self.keyboard_roll._last_drawn_notes = set()
        self.keyboard_roll._last_erased_notes = set()
        self.drum_grid._last_drawn_notes = set()
        self.drum_grid._last_erased_notes = set()
        self.keyboard_roll._mouse_down = False
        self.drum_grid._mouse_down = False
        self.keyboard_roll.update()
        self.drum_grid.update()

    def _get_active_grid(self):
        """Return the currently visible grid widget (keyboard or drum)."""
        idx = self.capture_tabs.currentIndex()
        if idx == 0:
            return self.keyboard_roll
        else:
            return self.drum_grid

    def set_midi_output(self, midi_output) -> None:
        """Set the MIDI output for playback."""
        self._midi_output = midi_output
        self._playback_controller.set_midi_output(midi_output)

    def _toggle_playback(self) -> None:
        """Toggle playback of captured loop using LoopPlaybackController."""
        if self.playback_btn.isChecked():
            self._playback_controller.start()
        else:
            self._playback_controller.stop()
