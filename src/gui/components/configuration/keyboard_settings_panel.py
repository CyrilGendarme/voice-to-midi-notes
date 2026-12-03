from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, QRadioButton, QButtonGroup, QComboBox
)
from PyQt6.QtCore import Qt

from qt_ui_kit.theme import SPACE_MD, SPACE_SM
from config.settings import KeyboardSettings


class KeyboardSettingsPanel(QWidget):
    """Configuration panel for keyboard mode (capture mode, chord voicing, tonality)."""

    def __init__(self, keyboard_settings: KeyboardSettings, parent=None):
        super().__init__(parent)
        self.keyboard_settings = keyboard_settings
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE_MD)
        layout.setContentsMargins(SPACE_SM, SPACE_SM, SPACE_SM, SPACE_SM)

        # ── Capture Mode ──────────────────────────────────────────────
        capture_group = QGroupBox("🎵 Capture Mode", self)
        capture_layout = QVBoxLayout(capture_group)
        self.capture_button_group = QButtonGroup()

        self.single_note_radio = QRadioButton("Single Note (default)")
        self.multi_notes_radio = QRadioButton("Multi Notes")
        self.chord_radio = QRadioButton("Chord")

        self.capture_button_group.addButton(self.single_note_radio, 0)
        self.capture_button_group.addButton(self.multi_notes_radio, 1)
        self.capture_button_group.addButton(self.chord_radio, 2)

        capture_layout.addWidget(self.single_note_radio)
        capture_layout.addWidget(self.multi_notes_radio)
        capture_layout.addWidget(self.chord_radio)

        # Set current mode
        if self.keyboard_settings.capture_mode == "single_note":
            self.single_note_radio.setChecked(True)
        elif self.keyboard_settings.capture_mode == "multi_notes":
            self.multi_notes_radio.setChecked(True)
        elif self.keyboard_settings.capture_mode == "chord":
            self.chord_radio.setChecked(True)

        self.single_note_radio.toggled.connect(self._on_capture_mode_changed)
        self.multi_notes_radio.toggled.connect(self._on_capture_mode_changed)
        self.chord_radio.toggled.connect(self._on_capture_mode_changed)

        layout.addWidget(capture_group)

        # ── Chord Settings (shown only in chord mode) ──────────────────
        chord_group = QGroupBox("🎼 Chord Settings", self)
        chord_layout = QVBoxLayout(chord_group)

        # Chord Voicing
        voicing_layout = QHBoxLayout()
        voicing_layout.addWidget(QLabel("Chord Type:"))
        self.voicing_combo = QComboBox()
        self.voicing_combo.addItems(["Triad", "Power", "Seventh"])
        self.voicing_combo.currentTextChanged.connect(self._on_voicing_changed)
        
        # Set current voicing
        voicing_idx = {"triad": 0, "power": 1, "seventh": 2}.get(
            self.keyboard_settings.chord_voicing.lower(), 0
        )
        self.voicing_combo.setCurrentIndex(voicing_idx)
        voicing_layout.addWidget(self.voicing_combo)
        voicing_layout.addStretch()
        chord_layout.addLayout(voicing_layout)

        # Tonality
        tonality_layout = QHBoxLayout()
        tonality_layout.addWidget(QLabel("Tonality:"))
        self.tonality_combo = QComboBox()
        self.tonality_combo.addItems(["Major", "Minor", "Pentatonic"])
        self.tonality_combo.currentTextChanged.connect(self._on_tonality_changed)
        
        # Set current tonality
        tonality_idx = {"major": 0, "minor": 1, "pentatonic": 2}.get(
            self.keyboard_settings.tonality.lower(), 0
        )
        self.tonality_combo.setCurrentIndex(tonality_idx)
        tonality_layout.addWidget(self.tonality_combo)
        tonality_layout.addStretch()
        chord_layout.addLayout(tonality_layout)

        self.chord_group = chord_group
        layout.addWidget(chord_group)

        # Update visibility based on current mode
        self._update_chord_group_visibility()

        layout.addStretch()

    def _on_capture_mode_changed(self):
        if self.single_note_radio.isChecked():
            self.keyboard_settings.capture_mode = "single_note"
        elif self.multi_notes_radio.isChecked():
            self.keyboard_settings.capture_mode = "multi_notes"
        elif self.chord_radio.isChecked():
            self.keyboard_settings.capture_mode = "chord"
        self._update_chord_group_visibility()

    def _on_voicing_changed(self, text: str):
        voicing_map = {"Triad": "triad", "Power": "power", "Seventh": "seventh"}
        self.keyboard_settings.chord_voicing = voicing_map.get(text, "triad").lower()

    def _on_tonality_changed(self, text: str):
        tonality_map = {"Major": "major", "Minor": "minor", "Pentatonic": "pentatonic"}
        self.keyboard_settings.tonality = tonality_map.get(text, "major").lower()

    def _update_chord_group_visibility(self):
        """Show chord settings only in chord mode."""
        is_chord_mode = self.keyboard_settings.capture_mode == "chord"
        self.chord_group.setVisible(is_chord_mode)
