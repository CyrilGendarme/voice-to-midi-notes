"""
voocoder_panel.py — Voocoder Engine + Effects Chain parameter panel.

Layout
------
  ┌─ Preset bar (name / save / load / dropdown) ────────────────────────┐
  ├─ Engine group ───────────────────────────────────────────────────────┤
  │  enable · carrier waveform · bands · carrier pitch · envelope smooth │
  │  formant shift · pitch shift (semitones)                            │
  ├─ Effects chain group ────────────────────────────────────────────────┤
  │  Reverb  (enable · mix · decay)                                     │
  │  Chorus  (enable · depth · rate)                                    │
  │  Distortion (enable · drive)                                        │
  │  Output Gain                                                        │
  └──────────────────────────────────────────────────────────────────────┘
"""

from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QCheckBox, QComboBox, QSlider, QGroupBox,
    QSpinBox, QDoubleSpinBox, QPushButton, QLineEdit,
    QFileDialog, QScrollArea, QFrame, QMessageBox,
)
from PyQt6.QtCore import Qt

from qt_ui_kit.theme import SPACE_MD, SPACE_SM, SPACE_XS
from src.voocoder.voocoder_engine import VoocoderEngine
from src.voocoder.effects_chain import EffectsChain
from src.voocoder.preset_manager import (
    VoocoderPreset, save_preset, load_preset, list_presets, PRESET_DIR,
)
from config.settings import AppSettings


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _hslider(lo: int, hi: int, val: int, tick: int = 0) -> QSlider:
    s = QSlider(Qt.Orientation.Horizontal)
    s.setRange(lo, hi)
    s.setValue(val)
    if tick:
        s.setTickInterval(tick)
        s.setTickPosition(QSlider.TickPosition.TicksBelow)
    return s


def _sep() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.Shape.HLine)
    f.setFrameShadow(QFrame.Shadow.Sunken)
    return f


def _val_label(text: str, width: int = 60) -> QLabel:
    lbl = QLabel(text)
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    lbl.setMinimumWidth(width)
    return lbl


# ---------------------------------------------------------------------------
# VoocoderPanel
# ---------------------------------------------------------------------------

class VoocoderPanel(QWidget):
    """Combined Voocoder Engine + Effects Chain panel with XML preset management."""

    PRESET_DIR = PRESET_DIR

    def __init__(
        self,
        voocoder: VoocoderEngine,
        effects: EffectsChain,
        settings: AppSettings,
        parent=None,
    ):
        super().__init__(parent)
        self.voocoder = voocoder
        self.effects = effects
        self.settings = settings
        self._build_ui()
        self._sync_from_settings()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(SPACE_MD, SPACE_SM, SPACE_MD, SPACE_SM)
        layout.setSpacing(SPACE_SM)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        layout.addWidget(self._build_preset_bar())
        layout.addWidget(_sep())
        layout.addWidget(self._build_engine_group())
        layout.addWidget(self._build_effects_group())
        layout.addStretch()

    # ── Preset bar ──────────────────────────────────────────────────────

    def _build_preset_bar(self) -> QWidget:
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, SPACE_XS, 0, SPACE_XS)

        row.addWidget(QLabel("Preset:"))

        self.preset_name_edit = QLineEdit("Default")
        self.preset_name_edit.setPlaceholderText("Preset name…")
        self.preset_name_edit.setMaximumWidth(150)
        row.addWidget(self.preset_name_edit)

        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(170)
        self.preset_combo.setToolTip("Select a saved preset")
        self._refresh_preset_list()
        row.addWidget(self.preset_combo)

        load_btn = QPushButton("Apply")
        load_btn.setToolTip("Apply the preset selected in the dropdown")
        load_btn.clicked.connect(self._load_selected_preset)
        row.addWidget(load_btn)

        browse_btn = QPushButton("Load file…")
        browse_btn.setToolTip("Load any .xml preset file")
        browse_btn.clicked.connect(self._browse_load_preset)
        row.addWidget(browse_btn)

        save_btn = QPushButton("Save")
        save_btn.setToolTip("Save current settings as a named preset (.xml)")
        save_btn.clicked.connect(self._save_preset)
        row.addWidget(save_btn)

        refresh_btn = QPushButton("⟳")
        refresh_btn.setToolTip("Refresh preset list from disk")
        refresh_btn.clicked.connect(self._refresh_preset_list)
        row.addWidget(refresh_btn)

        row.addStretch()
        return w

    # ── Engine group ────────────────────────────────────────────────────

    def _build_engine_group(self) -> QGroupBox:
        grp = QGroupBox("Voocoder Engine")
        layout = QVBoxLayout(grp)
        layout.setSpacing(SPACE_SM)

        # Enable toggle
        self.enable_check = QCheckBox("Enable voocoder (real-time voice effect)")
        self.enable_check.toggled.connect(self._on_enable_toggled)
        layout.addWidget(self.enable_check)

        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        layout.addLayout(grid)
        row = 0

        # Row 0 — carrier waveform | bands
        grid.addWidget(QLabel("Carrier Waveform:"), row, 0)
        self.carrier_combo = QComboBox()
        self.carrier_combo.addItems(["Sawtooth", "Square", "Noise", "Sine"])
        self.carrier_combo.currentTextChanged.connect(self._on_carrier_changed)
        grid.addWidget(self.carrier_combo, row, 1)

        grid.addWidget(QLabel("Frequency Bands:"), row, 2)
        self.bands_spin = QSpinBox()
        self.bands_spin.setRange(4, 32)
        self.bands_spin.setSingleStep(4)
        self.bands_spin.setSuffix(" bands")
        self.bands_spin.valueChanged.connect(self._on_bands_changed)
        grid.addWidget(self.bands_spin, row, 3)
        row += 1

        # Row 1 — carrier pitch | envelope smooth Hz
        grid.addWidget(QLabel("Carrier Pitch:"), row, 0)
        self.carrier_pitch_lbl = _val_label("130 Hz")
        pitch_row = QHBoxLayout()
        self.pitch_slider = _hslider(40, 800, 130, 100)
        self.pitch_slider.valueChanged.connect(self._on_carrier_pitch_changed)
        pitch_row.addWidget(self.pitch_slider)
        pitch_row.addWidget(self.carrier_pitch_lbl)
        grid.addLayout(pitch_row, row, 1)

        grid.addWidget(QLabel("Envelope Smooth:"), row, 2)
        self.envelope_spin = QDoubleSpinBox()
        self.envelope_spin.setRange(5.0, 200.0)
        self.envelope_spin.setSingleStep(5.0)
        self.envelope_spin.setDecimals(1)
        self.envelope_spin.setSuffix(" Hz")
        self.envelope_spin.setToolTip(
            "Low-pass filter cutoff of the per-band envelope follower.\n"
            "Lower = smoother (slower response), higher = punchier (faster)."
        )
        self.envelope_spin.valueChanged.connect(self._on_envelope_smooth_changed)
        grid.addWidget(self.envelope_spin, row, 3)
        row += 1

        # Row 2 — formant shift | pitch shift
        grid.addWidget(QLabel("Formant Shift:"), row, 0)
        self.formant_lbl = _val_label("1.00×")
        formant_row = QHBoxLayout()
        self.formant_slider = _hslider(50, 200, 100, 25)
        self.formant_slider.setToolTip("Shift modulator frequency bands up or down (0.50× – 2.00×)")
        self.formant_slider.valueChanged.connect(self._on_formant_changed)
        formant_row.addWidget(self.formant_slider)
        formant_row.addWidget(self.formant_lbl)
        grid.addLayout(formant_row, row, 1)

        grid.addWidget(QLabel("Pitch Shift:"), row, 2)
        self.pitch_shift_lbl = _val_label("+0.0 st")
        shift_row = QHBoxLayout()
        # slider step = 0.5 semitone → range −24..+24 maps to −12..+12 st
        self.pitch_shift_slider = _hslider(-24, 24, 0, 4)
        self.pitch_shift_slider.setToolTip("Semitone shift applied to the carrier pitch (±12 st)")
        self.pitch_shift_slider.valueChanged.connect(self._on_pitch_shift_changed)
        shift_row.addWidget(self.pitch_shift_slider)
        shift_row.addWidget(self.pitch_shift_lbl)
        grid.addLayout(shift_row, row, 3)

        return grp

    # ── Effects chain group ─────────────────────────────────────────────

    def _build_effects_group(self) -> QGroupBox:
        grp = QGroupBox("Effects Chain  (applied after voocoder)")
        layout = QVBoxLayout(grp)
        layout.setSpacing(SPACE_XS)
        layout.addWidget(self._build_reverb_row())
        layout.addWidget(_sep())
        layout.addWidget(self._build_chorus_row())
        layout.addWidget(_sep())
        layout.addWidget(self._build_distortion_row())
        layout.addWidget(_sep())
        layout.addWidget(self._build_gain_row())
        return grp

    def _build_reverb_row(self) -> QWidget:
        w = QWidget()
        g = QGridLayout(w)
        g.setColumnStretch(2, 1)
        g.setColumnStretch(5, 1)

        self.reverb_check = QCheckBox("Reverb")
        self.reverb_check.toggled.connect(self._on_reverb_enabled_changed)
        g.addWidget(self.reverb_check, 0, 0)

        g.addWidget(QLabel("Mix:"), 0, 1)
        self.reverb_mix_lbl = _val_label("30%")
        self.reverb_mix_slider = _hslider(0, 100, 30, 10)
        self.reverb_mix_slider.setToolTip("Dry/wet balance (0% = dry, 100% = fully wet)")
        self.reverb_mix_slider.valueChanged.connect(self._on_reverb_mix_changed)
        g.addWidget(self.reverb_mix_slider, 0, 2)
        g.addWidget(self.reverb_mix_lbl, 0, 3)

        g.addWidget(QLabel("Decay:"), 0, 4)
        self.reverb_decay_lbl = _val_label("0.50 s")
        self.reverb_decay_slider = _hslider(1, 200, 50)
        self.reverb_decay_slider.setToolTip("Reverb tail length (0.01 – 2.00 s)")
        self.reverb_decay_slider.valueChanged.connect(self._on_reverb_decay_changed)
        g.addWidget(self.reverb_decay_slider, 0, 5)
        g.addWidget(self.reverb_decay_lbl, 0, 6)
        return w

    def _build_chorus_row(self) -> QWidget:
        w = QWidget()
        g = QGridLayout(w)
        g.setColumnStretch(2, 1)
        g.setColumnStretch(5, 1)

        self.chorus_check = QCheckBox("Chorus")
        self.chorus_check.toggled.connect(self._on_chorus_enabled_changed)
        g.addWidget(self.chorus_check, 0, 0)

        g.addWidget(QLabel("Depth:"), 0, 1)
        self.chorus_depth_spin = QDoubleSpinBox()
        self.chorus_depth_spin.setRange(0.5, 20.0)
        self.chorus_depth_spin.setSingleStep(0.5)
        self.chorus_depth_spin.setDecimals(1)
        self.chorus_depth_spin.setSuffix(" ms")
        self.chorus_depth_spin.setToolTip("Modulation delay depth in milliseconds")
        self.chorus_depth_spin.valueChanged.connect(self._on_chorus_depth_changed)
        g.addWidget(self.chorus_depth_spin, 0, 2)

        g.addWidget(QLabel("Rate:"), 0, 3)
        self.chorus_rate_lbl = _val_label("1.0 Hz")
        self.chorus_rate_slider = _hslider(1, 50, 10)
        self.chorus_rate_slider.setToolTip("LFO modulation rate (0.1 – 5.0 Hz)")
        self.chorus_rate_slider.valueChanged.connect(self._on_chorus_rate_changed)
        g.addWidget(self.chorus_rate_slider, 0, 4)
        g.addWidget(self.chorus_rate_lbl, 0, 5)
        return w

    def _build_distortion_row(self) -> QWidget:
        w = QWidget()
        g = QGridLayout(w)
        g.setColumnStretch(2, 1)

        self.distortion_check = QCheckBox("Distortion")
        self.distortion_check.toggled.connect(self._on_distortion_enabled_changed)
        g.addWidget(self.distortion_check, 0, 0)

        g.addWidget(QLabel("Drive:"), 0, 1)
        self.distortion_lbl = _val_label("50%")
        self.distortion_slider = _hslider(0, 100, 50, 10)
        self.distortion_slider.setToolTip("Soft-clip waveshaper drive (0% = clean, 100% = heavy)")
        self.distortion_slider.valueChanged.connect(self._on_distortion_drive_changed)
        g.addWidget(self.distortion_slider, 0, 2)
        g.addWidget(self.distortion_lbl, 0, 3)
        return w

    def _build_gain_row(self) -> QWidget:
        w = QWidget()
        row = QHBoxLayout(w)
        row.addWidget(QLabel("Output Gain:"))
        self.gain_spin = QDoubleSpinBox()
        self.gain_spin.setRange(-24.0, 24.0)
        self.gain_spin.setSingleStep(0.5)
        self.gain_spin.setDecimals(1)
        self.gain_spin.setSuffix(" dB")
        self.gain_spin.setToolTip("Post-effects output level (−24 – +24 dB)")
        self.gain_spin.valueChanged.connect(self._on_gain_changed)
        row.addWidget(self.gain_spin)
        row.addStretch()
        return w

    # ------------------------------------------------------------------
    # Sync widgets ← settings / effects state
    # ------------------------------------------------------------------

    def _sync_from_settings(self) -> None:
        """Block signals while populating all widgets from current state."""
        vs = self.settings.voocoder
        ef = self.effects

        # ── Engine ────────────────────────────────────────────────────
        self.enable_check.setChecked(vs.enabled)
        self.carrier_combo.setCurrentText(vs.carrier.capitalize())
        self.bands_spin.setValue(vs.num_bands)

        self.pitch_slider.setValue(int(vs.carrier_pitch_hz))
        self.carrier_pitch_lbl.setText(f"{int(vs.carrier_pitch_hz)} Hz")

        self.envelope_spin.setValue(vs.envelope_smooth_hz)

        self.formant_slider.setValue(int(round(vs.formant_shift * 100)))
        self.formant_lbl.setText(f"{vs.formant_shift:.2f}×")

        self.pitch_shift_slider.setValue(int(round(vs.pitch_shift_semitones * 2)))
        self.pitch_shift_lbl.setText(f"{vs.pitch_shift_semitones:+.1f} st")

        # ── Effects ────────────────────────────────────────────────────
        self.reverb_check.setChecked(ef.reverb_enabled)
        self.reverb_mix_slider.setValue(int(ef.reverb_mix * 100))
        self.reverb_mix_lbl.setText(f"{int(ef.reverb_mix * 100)}%")
        self.reverb_decay_slider.setValue(int(ef.reverb_decay * 100))
        self.reverb_decay_lbl.setText(f"{ef.reverb_decay:.2f} s")

        self.chorus_check.setChecked(ef.chorus_enabled)
        self.chorus_depth_spin.setValue(ef.chorus_depth_ms)
        self.chorus_rate_slider.setValue(int(ef.chorus_rate_hz * 10))
        self.chorus_rate_lbl.setText(f"{ef.chorus_rate_hz:.1f} Hz")

        self.distortion_check.setChecked(ef.distortion_enabled)
        self.distortion_slider.setValue(int(ef.distortion_drive * 100))
        self.distortion_lbl.setText(f"{int(ef.distortion_drive * 100)}%")

        self.gain_spin.setValue(ef.gain_db)

    # ------------------------------------------------------------------
    # Engine handlers
    # ------------------------------------------------------------------

    def _on_enable_toggled(self, checked: bool) -> None:
        self.settings.voocoder.enabled = checked

    def _on_carrier_changed(self, text: str) -> None:
        ct = text.lower()
        self.voocoder.set_carrier_type(ct)
        self.settings.voocoder.carrier = ct          # type: ignore[assignment]

    def _on_bands_changed(self, value: int) -> None:
        self.settings.voocoder.num_bands = value
        self.voocoder.set_num_bands(value)

    def _on_carrier_pitch_changed(self, value: int) -> None:
        self.carrier_pitch_lbl.setText(f"{value} Hz")
        self.voocoder.set_carrier_pitch(float(value))
        self.settings.voocoder.carrier_pitch_hz = float(value)

    def _on_envelope_smooth_changed(self, value: float) -> None:
        self.settings.voocoder.envelope_smooth_hz = value
        self.voocoder.set_envelope_smooth(value)

    def _on_formant_changed(self, value: int) -> None:
        ratio = value / 100.0
        self.formant_lbl.setText(f"{ratio:.2f}×")
        self.voocoder.formant_shift = ratio
        self.settings.voocoder.formant_shift = ratio

    def _on_pitch_shift_changed(self, value: int) -> None:
        semitones = value / 2.0
        self.pitch_shift_lbl.setText(f"{semitones:+.1f} st")
        self.settings.voocoder.pitch_shift_semitones = semitones

    # ------------------------------------------------------------------
    # Effects handlers
    # ------------------------------------------------------------------

    def _on_reverb_enabled_changed(self, checked: bool) -> None:
        self.effects.reverb_enabled = checked
        self.settings.voocoder.reverb_enabled = checked

    def _on_reverb_mix_changed(self, value: int) -> None:
        mix = value / 100.0
        self.reverb_mix_lbl.setText(f"{value}%")
        self.effects.reverb_mix = mix
        self.settings.voocoder.reverb_mix = mix

    def _on_reverb_decay_changed(self, value: int) -> None:
        decay = value / 100.0
        self.reverb_decay_lbl.setText(f"{decay:.2f} s")
        self.effects.reverb_decay = decay
        self.settings.voocoder.reverb_decay = decay

    def _on_chorus_enabled_changed(self, checked: bool) -> None:
        self.effects.chorus_enabled = checked
        self.settings.voocoder.chorus_enabled = checked

    def _on_chorus_depth_changed(self, value: float) -> None:
        self.effects.chorus_depth_ms = value
        self.settings.voocoder.chorus_depth_ms = value

    def _on_chorus_rate_changed(self, value: int) -> None:
        rate = value / 10.0
        self.chorus_rate_lbl.setText(f"{rate:.1f} Hz")
        self.effects.chorus_rate_hz = rate
        self.settings.voocoder.chorus_rate_hz = rate

    def _on_distortion_enabled_changed(self, checked: bool) -> None:
        self.effects.distortion_enabled = checked
        self.settings.voocoder.distortion_enabled = checked

    def _on_distortion_drive_changed(self, value: int) -> None:
        drive = value / 100.0
        self.distortion_lbl.setText(f"{value}%")
        self.effects.distortion_drive = drive
        self.settings.voocoder.distortion_drive = drive

    def _on_gain_changed(self, value: float) -> None:
        self.effects.gain_db = value
        self.settings.voocoder.gain_db = value

    # ------------------------------------------------------------------
    # Preset helpers
    # ------------------------------------------------------------------

    def _refresh_preset_list(self) -> None:
        self.preset_combo.clear()
        for path in list_presets(self.PRESET_DIR):
            self.preset_combo.addItem(path.stem, userData=path)

    def _collect_preset(self) -> VoocoderPreset:
        """Build a VoocoderPreset from the current widget state."""
        vs = self.settings.voocoder
        ef = self.effects
        return VoocoderPreset(
            name=self.preset_name_edit.text().strip() or "Unnamed",
            enabled=vs.enabled,
            carrier=vs.carrier,
            num_bands=vs.num_bands,
            carrier_pitch_hz=vs.carrier_pitch_hz,
            formant_shift=vs.formant_shift,
            pitch_shift_semitones=vs.pitch_shift_semitones,
            envelope_smooth_hz=vs.envelope_smooth_hz,
            reverb_enabled=ef.reverb_enabled,
            reverb_mix=ef.reverb_mix,
            reverb_decay=ef.reverb_decay,
            chorus_enabled=ef.chorus_enabled,
            chorus_depth_ms=ef.chorus_depth_ms,
            chorus_rate_hz=ef.chorus_rate_hz,
            distortion_enabled=ef.distortion_enabled,
            distortion_drive=ef.distortion_drive,
            gain_db=ef.gain_db,
        )

    def _apply_preset(self, preset: VoocoderPreset) -> None:
        """Push a loaded preset into settings, live engine, and widgets."""
        vs = self.settings.voocoder
        ef = self.effects

        # Settings
        vs.enabled                 = preset.enabled
        vs.carrier                 = preset.carrier             # type: ignore[assignment]
        vs.num_bands               = preset.num_bands
        vs.carrier_pitch_hz        = preset.carrier_pitch_hz
        vs.formant_shift           = preset.formant_shift
        vs.pitch_shift_semitones   = preset.pitch_shift_semitones
        vs.envelope_smooth_hz      = preset.envelope_smooth_hz
        vs.reverb_enabled          = preset.reverb_enabled
        vs.reverb_mix              = preset.reverb_mix
        vs.reverb_decay            = preset.reverb_decay
        vs.chorus_enabled          = preset.chorus_enabled
        vs.chorus_depth_ms         = preset.chorus_depth_ms
        vs.chorus_rate_hz          = preset.chorus_rate_hz
        vs.distortion_enabled      = preset.distortion_enabled
        vs.distortion_drive        = preset.distortion_drive
        vs.gain_db                 = preset.gain_db

        # Live engine
        self.voocoder.set_carrier_type(preset.carrier)
        self.voocoder.set_num_bands(preset.num_bands)
        self.voocoder.set_carrier_pitch(preset.carrier_pitch_hz)
        self.voocoder.formant_shift = preset.formant_shift
        self.voocoder.set_envelope_smooth(preset.envelope_smooth_hz)

        # Live effects chain
        ef.reverb_enabled    = preset.reverb_enabled
        ef.reverb_mix        = preset.reverb_mix
        ef.reverb_decay      = preset.reverb_decay
        ef.chorus_enabled    = preset.chorus_enabled
        ef.chorus_depth_ms   = preset.chorus_depth_ms
        ef.chorus_rate_hz    = preset.chorus_rate_hz
        ef.distortion_enabled = preset.distortion_enabled
        ef.distortion_drive  = preset.distortion_drive
        ef.gain_db           = preset.gain_db

        # Update name field + widgets
        self.preset_name_edit.setText(preset.name)
        self._sync_from_settings()

    # ------------------------------------------------------------------
    # Preset actions
    # ------------------------------------------------------------------

    def _save_preset(self) -> None:
        name = self.preset_name_edit.text().strip() or "Unnamed"
        safe = "".join(c if c.isalnum() or c in " _-" else "_" for c in name)
        self.PRESET_DIR.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Voocoder Preset",
            str(self.PRESET_DIR / f"{safe}.xml"),
            "Voocoder Presets (*.xml)",
        )
        if not path:
            return
        try:
            save_preset(self._collect_preset(), Path(path))
            self._refresh_preset_list()
            QMessageBox.information(self, "Preset Saved",
                                    f"Saved: {Path(path).name}")
        except Exception as exc:
            QMessageBox.warning(self, "Save Error", str(exc))

    def _load_selected_preset(self) -> None:
        path: Path | None = self.preset_combo.currentData()
        if not path:
            return
        try:
            self._apply_preset(load_preset(path))
        except Exception as exc:
            QMessageBox.warning(self, "Load Error", str(exc))

    def _browse_load_preset(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Load Voocoder Preset",
            str(self.PRESET_DIR),
            "Voocoder Presets (*.xml)",
        )
        if not path:
            return
        try:
            self._apply_preset(load_preset(Path(path)))
            self._refresh_preset_list()
        except Exception as exc:
            QMessageBox.warning(self, "Load Error", str(exc))
