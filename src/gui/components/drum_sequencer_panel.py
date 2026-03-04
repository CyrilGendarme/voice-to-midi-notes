"""
drum_sequencer_panel.py — GUI panel for drum mode quantization grid and metronome.

Layout
------
  ┌─ Tempo ─────────────────────────────────────────────────────────┐
  │  BPM: [120.0 ↕]   [Tap Tempo]                                  │
  ├─ Grid ──────────────────────────────────────────────────────────┤
  │  Steps/beat: [4▼]   Beats/measure: [4 ↕]   Measures/loop: [2 ↕]│
  ├─ Metronome ─────────────────────────────────────────────────────┤
  │  [✓] Enable   Volume: ──────●───────  60%                       │
  │  Click on: [●] Beats only   [○] Every step                      │
  ├─ Position ──────────────────────────────────────────────────────┤
  │  Loop 1/2  |  Measure 1/2  |  Beat 3/4  |  Step 2/4            │
  │  ■ □ □ □ | □ □ □ □ | □ □ □ □ | □ □ □ □  (beat/step LEDs)       │
  └─────────────────────────────────────────────────────────────────┘
"""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QCheckBox, QComboBox, QSlider, QGroupBox,
    QSpinBox, QDoubleSpinBox, QPushButton, QRadioButton,
    QButtonGroup, QFrame,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

from config.settings import DrumSequencerSettings
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.modes.drum_sequencer import DrumSequencer

# Maximum number of beat LEDs to show
_MAX_LED_BEATS = 16


def _sep() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    f.setFrameShadow(QFrame.Shadow.Sunken)
    return f


class DrumSequencerPanel(QWidget):
    """
    Control panel for the drum step-sequencer quantization grid and metronome.

    Call :meth:`attach_sequencer` once the sequencer is running so that
    the position display starts refreshing.  Call :meth:`detach_sequencer`
    (or ``attach_sequencer(None)``) when processing stops.
    """

    def __init__(self, settings: DrumSequencerSettings, parent=None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._sequencer: DrumSequencer | None = None
        self._beat_leds: list[QLabel] = []

        self._build_ui()
        self._sync_from_settings()

        # Position-display refresh timer (40 ms ≈ 25 Hz visual polling)
        self._pos_timer = QTimer(self)
        self._pos_timer.setInterval(40)
        self._pos_timer.timeout.connect(self._refresh_position)
        self._pos_timer.start()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        layout.addWidget(self._build_tempo_group())
        layout.addWidget(_sep())
        layout.addWidget(self._build_grid_group())
        layout.addWidget(_sep())
        layout.addWidget(self._build_metronome_group())
        layout.addWidget(_sep())
        layout.addWidget(self._build_position_group())
        layout.addStretch()

    # ── Tempo ───────────────────────────────────────────────────────────

    def _build_tempo_group(self) -> QGroupBox:
        grp = QGroupBox("Tempo")
        row = QHBoxLayout(grp)

        row.addWidget(QLabel("BPM:"))
        self.bpm_spin = QDoubleSpinBox()
        self.bpm_spin.setRange(20.0, 300.0)
        self.bpm_spin.setSingleStep(1.0)
        self.bpm_spin.setDecimals(1)
        self.bpm_spin.setMinimumWidth(80)
        self.bpm_spin.setToolTip("Beats per minute (20 – 300)")
        self.bpm_spin.valueChanged.connect(self._on_bpm_changed)
        row.addWidget(self.bpm_spin)

        self.tap_btn = QPushButton("Tap Tempo")
        self.tap_btn.setToolTip(
            "Click repeatedly in rhythm to set BPM automatically.\n"
            "Resets after 3 s of inactivity."
        )
        self.tap_btn.clicked.connect(self._on_tap_tempo)
        row.addWidget(self.tap_btn)

        self._tap_bpm_label = QLabel("")
        self._tap_bpm_label.setMinimumWidth(70)
        row.addWidget(self._tap_bpm_label)

        row.addStretch()
        return grp

    # ── Grid structure ──────────────────────────────────────────────────

    def _build_grid_group(self) -> QGroupBox:
        grp = QGroupBox("Quantization Grid")
        grid = QGridLayout(grp)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        grid.setColumnStretch(5, 1)

        # Steps per beat
        grid.addWidget(QLabel("Steps / beat:"), 0, 0)
        self.steps_combo = QComboBox()
        self.steps_combo.addItems(["1", "2", "4", "8", "16", "24", "32"])
        self.steps_combo.setToolTip(
            "Number of quantization steps within each beat.\n"
            "  1 = quarter notes, 4 = 16th notes (at 4/4), 8 = 32nd notes …"
        )
        self.steps_combo.currentTextChanged.connect(self._on_steps_changed)
        grid.addWidget(self.steps_combo, 0, 1)

        # Beats per measure
        grid.addWidget(QLabel("Beats / measure:"), 0, 2)
        self.beats_spin = QSpinBox()
        self.beats_spin.setRange(1, 16)
        self.beats_spin.setToolTip("Time-signature numerator (e.g. 4 for 4/4, 3 for 3/4)")
        self.beats_spin.valueChanged.connect(self._on_beats_changed)
        grid.addWidget(self.beats_spin, 0, 3)

        # Measures per loop
        grid.addWidget(QLabel("Measures / loop:"), 0, 4)
        self.measures_spin = QSpinBox()
        self.measures_spin.setRange(1, 32)
        self.measures_spin.setToolTip(
            "How many measures form one full loop (e.g. 2 = 8 bars at 4/4)"
        )
        self.measures_spin.valueChanged.connect(self._on_measures_changed)
        grid.addWidget(self.measures_spin, 0, 5)

        # Info readout
        self._grid_info_label = QLabel("")
        self._grid_info_label.setStyleSheet("color: #888;")
        grid.addWidget(self._grid_info_label, 1, 0, 1, 6)
        self._update_grid_info()

        return grp

    # ── Metronome ───────────────────────────────────────────────────────

    def _build_metronome_group(self) -> QGroupBox:
        grp = QGroupBox("Metronome")
        layout = QVBoxLayout(grp)

        top_row = QHBoxLayout()
        self.metro_check = QCheckBox("Enable")
        self.metro_check.setToolTip("Play an audio click track while running")
        self.metro_check.toggled.connect(self._on_metro_enabled_changed)
        top_row.addWidget(self.metro_check)

        top_row.addWidget(QLabel("Volume:"))
        self.metro_vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.metro_vol_slider.setRange(0, 100)
        self.metro_vol_slider.setTickInterval(10)
        self.metro_vol_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.metro_vol_slider.setToolTip("Metronome click volume (0 – 100 %)")
        self.metro_vol_slider.valueChanged.connect(self._on_metro_vol_changed)
        top_row.addWidget(self.metro_vol_slider, stretch=1)
        self._metro_vol_label = QLabel("50%")
        self._metro_vol_label.setMinimumWidth(36)
        top_row.addWidget(self._metro_vol_label)
        layout.addLayout(top_row)

        radio_row = QHBoxLayout()
        radio_row.addWidget(QLabel("Click on:"))
        self._click_btn_group = QButtonGroup(self)
        self.beats_only_radio = QRadioButton("Beats only  (downbeat accented)")
        self.every_step_radio = QRadioButton("Every step")
        self._click_btn_group.addButton(self.beats_only_radio, 0)
        self._click_btn_group.addButton(self.every_step_radio, 1)
        self._click_btn_group.idToggled.connect(self._on_click_mode_changed)
        radio_row.addWidget(self.beats_only_radio)
        radio_row.addWidget(self.every_step_radio)
        radio_row.addStretch()
        layout.addLayout(radio_row)

        return grp

    # ── Position display ───────────────────────────────────────────────

    def _build_position_group(self) -> QGroupBox:
        grp = QGroupBox("Live Position  (visible when running)")
        layout = QVBoxLayout(grp)

        # Text readout
        self._pos_text = QLabel("—  not running  —")
        _font = QFont()
        _font.setFamily("Courier New")
        _font.setPointSize(10)
        self._pos_text.setFont(_font)
        self._pos_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._pos_text)

        # LED strip — one box per beat in one measure (rebuilt when beats change)
        self._led_container = QWidget()
        self._led_layout = QHBoxLayout(self._led_container)
        self._led_layout.setContentsMargins(4, 2, 4, 2)
        self._led_layout.setSpacing(4)
        layout.addWidget(self._led_container)
        self._rebuild_leds()

        return grp

    def _rebuild_leds(self) -> None:
        """Recreate the beat LED strip to match beats_per_measure."""
        while self._led_layout.count():
            item = self._led_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._beat_leds.clear()

        n_beats = min(self._settings.beats_per_measure, _MAX_LED_BEATS)
        for i in range(n_beats):
            lbl = QLabel()
            lbl.setFixedSize(22, 22)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("QLabel { background: #333; border-radius: 3px; }")
            self._beat_leds.append(lbl)
            self._led_layout.addWidget(lbl)

        if self._settings.beats_per_measure > _MAX_LED_BEATS:
            overflow = QLabel(f"(+{self._settings.beats_per_measure - _MAX_LED_BEATS} more)")
            overflow.setStyleSheet("color: #888;")
            self._led_layout.addWidget(overflow)

        self._led_layout.addStretch()

    # ------------------------------------------------------------------
    # Sync widgets ← settings
    # ------------------------------------------------------------------

    def _sync_from_settings(self) -> None:
        s = self._settings

        self.bpm_spin.blockSignals(True)
        self.bpm_spin.setValue(s.bpm)
        self.bpm_spin.blockSignals(False)

        idx = self.steps_combo.findText(str(s.steps_per_beat))
        if idx >= 0:
            self.steps_combo.setCurrentIndex(idx)

        self.beats_spin.blockSignals(True)
        self.beats_spin.setValue(s.beats_per_measure)
        self.beats_spin.blockSignals(False)

        self.measures_spin.blockSignals(True)
        self.measures_spin.setValue(s.measures_per_loop)
        self.measures_spin.blockSignals(False)

        self.metro_check.blockSignals(True)
        self.metro_check.setChecked(s.metronome_enabled)
        self.metro_check.blockSignals(False)

        vol_pct = int(s.metronome_volume * 100)
        self.metro_vol_slider.blockSignals(True)
        self.metro_vol_slider.setValue(vol_pct)
        self.metro_vol_slider.blockSignals(False)
        self._metro_vol_label.setText(f"{vol_pct}%")

        self.beats_only_radio.blockSignals(True)
        self.every_step_radio.blockSignals(True)
        self.beats_only_radio.setChecked(s.metronome_beats_only)
        self.every_step_radio.setChecked(not s.metronome_beats_only)
        self.beats_only_radio.blockSignals(False)
        self.every_step_radio.blockSignals(False)

        self._update_grid_info()

    # ------------------------------------------------------------------
    # Sequencer attachment
    # ------------------------------------------------------------------

    def attach_sequencer(self, sequencer: "DrumSequencer | None") -> None:
        """Provide a running sequencer so the position display can poll it."""
        self._sequencer = sequencer

    # ------------------------------------------------------------------
    # Handlers — tempo
    # ------------------------------------------------------------------

    def _on_bpm_changed(self, value: float) -> None:
        self._settings.bpm = value
        if self._sequencer:
            self._sequencer.request_reset()

    def _on_tap_tempo(self) -> None:
        if self._sequencer:
            result = self._sequencer.tap_tempo()
        else:
            # Compute locally when sequencer isn't running yet
            import time
            now = time.perf_counter()
            if not hasattr(self, "_raw_taps"):
                self._raw_taps = []
            if self._raw_taps and (now - self._raw_taps[-1]) > 3.0:
                self._raw_taps.clear()
            self._raw_taps.append(now)
            if len(self._raw_taps) > 4:
                self._raw_taps = self._raw_taps[-4:]
            if len(self._raw_taps) < 2:
                self._tap_bpm_label.setText("  tap…")
                return
            intervals = [
                self._raw_taps[i + 1] - self._raw_taps[i]
                for i in range(len(self._raw_taps) - 1)
            ]
            result = round(60.0 / (sum(intervals) / len(intervals)), 1)
            self._settings.bpm = result

        if result:
            self.bpm_spin.blockSignals(True)
            self.bpm_spin.setValue(self._settings.bpm)
            self.bpm_spin.blockSignals(False)
            self._tap_bpm_label.setText(f"→ {self._settings.bpm:.1f}")

    # ------------------------------------------------------------------
    # Handlers — grid structure
    # ------------------------------------------------------------------

    def _on_steps_changed(self, text: str) -> None:
        try:
            self._settings.steps_per_beat = int(text)
        except ValueError:
            return
        self._update_grid_info()
        if self._sequencer:
            self._sequencer.request_reset()

    def _on_beats_changed(self, value: int) -> None:
        self._settings.beats_per_measure = value
        self._rebuild_leds()
        self._update_grid_info()
        if self._sequencer:
            self._sequencer.request_reset()

    def _on_measures_changed(self, value: int) -> None:
        self._settings.measures_per_loop = value
        self._update_grid_info()
        if self._sequencer:
            self._sequencer.request_reset()

    def _update_grid_info(self) -> None:
        s = self._settings
        total_steps = s.steps_per_beat * s.beats_per_measure * s.measures_per_loop
        beat_dur_ms = (60_000.0 / s.bpm) if s.bpm > 0 else 0
        step_dur_ms = beat_dur_ms / s.steps_per_beat if s.steps_per_beat > 0 else 0
        loop_dur_s = beat_dur_ms * s.beats_per_measure * s.measures_per_loop / 1000.0
        self._grid_info_label.setText(
            f"{total_steps} total steps  |  step = {step_dur_ms:.1f} ms  "
            f"|  loop = {loop_dur_s:.2f} s"
        )

    # ------------------------------------------------------------------
    # Handlers — metronome
    # ------------------------------------------------------------------

    def _on_metro_enabled_changed(self, checked: bool) -> None:
        self._settings.metronome_enabled = checked

    def _on_metro_vol_changed(self, value: int) -> None:
        vol = value / 100.0
        self._settings.metronome_volume = vol
        self._metro_vol_label.setText(f"{value}%")

    def _on_click_mode_changed(self, btn_id: int, checked: bool) -> None:
        if checked:
            self._settings.metronome_beats_only = (btn_id == 0)

    # ------------------------------------------------------------------
    # Position display (polled by QTimer)
    # ------------------------------------------------------------------

    def _refresh_position(self) -> None:
        seq = self._sequencer
        if seq is None or not seq._running:
            self._pos_text.setText("—  not running  —")
            for lbl in self._beat_leds:
                lbl.setStyleSheet("QLabel { background: #333; border-radius: 3px; }")
            return

        s = self._settings
        step_in_loop   = seq.current_step_in_loop
        beat_in_meas   = seq.current_beat_in_measure
        meas_in_loop   = seq.current_measure_in_loop
        step_in_beat   = step_in_loop % s.steps_per_beat

        total_steps    = s.steps_per_beat * s.beats_per_measure * s.measures_per_loop
        if total_steps == 0:
            return

        self._pos_text.setText(
            f"Loop  {meas_in_loop + 1:02d}/{s.measures_per_loop:02d}"
            f"   |   Measure  {meas_in_loop + 1:02d}/{s.measures_per_loop:02d}"
            f"   |   Beat  {beat_in_meas + 1:02d}/{s.beats_per_measure:02d}"
            f"   |   Step  {step_in_beat + 1:02d}/{s.steps_per_beat:02d}"
        )

        # Update beat LEDs
        for i, lbl in enumerate(self._beat_leds):
            if i == beat_in_meas:
                # Intensity based on step position within the beat
                brightness = max(80, 200 - step_in_beat * 15)
                lbl.setStyleSheet(
                    f"QLabel {{ background: rgb(46,{brightness},71); "
                    f"border-radius: 3px; border: 1px solid #2ecc71; }}"
                )
            else:
                lbl.setStyleSheet(
                    "QLabel { background: #333; border-radius: 3px; }"
                )

        # Update grid-info label (BPM may have been tapped)
        self._update_grid_info()
        self.bpm_spin.blockSignals(True)
        self.bpm_spin.setValue(self._settings.bpm)
        self.bpm_spin.blockSignals(False)
