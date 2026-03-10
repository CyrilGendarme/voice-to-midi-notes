import sys

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QGroupBox, QSpinBox, QLineEdit, QPushButton, QFileDialog
)

from config.settings import AppSettings


def _load_winmm_devices() -> list[dict]:
    """Try to load WinMM device list; return empty list on non-Windows."""
    if sys.platform != "win32":
        return []
    try:
        from src.output.winmm_output import list_winmm_output_devices
        return list_winmm_output_devices()
    except Exception:
        return []


def _load_rtmidi_ports() -> list[str]:
    """Return available rtmidi output port names; empty list on Windows or if unavailable."""
    if sys.platform == "win32":
        return []
    try:
        import rtmidi
        return rtmidi.MidiOut().get_ports()
    except Exception:
        return []


class OutputPanel(QWidget):
    """Panel for configuring MIDI / audio output options."""

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._winmm_devices: list[dict] = _load_winmm_devices()
        self._rtmidi_ports: list[str] = _load_rtmidi_ports()
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # -- Output type --
        type_group = QGroupBox("Output Type")
        type_layout = QHBoxLayout(type_group)
        type_layout.addWidget(QLabel("Type:"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(
            [
                "Live MIDI (auto-route)",
                "MIDI File (.mid)",
                "Audio (voocoder)",
                "Speakers only",
            ]
        )
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        type_layout.addWidget(self.type_combo)
        layout.addWidget(type_group)

        # -- MIDI port name (used on macOS/Linux as virtual port name) --
        self.midi_group = QGroupBox("MIDI Options")
        midi_layout = QVBoxLayout(self.midi_group)
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Port name:"))
        self.port_name_edit = QLineEdit("VoiceToMIDI")
        port_row.addWidget(self.port_name_edit)
        midi_layout.addLayout(port_row)

        # -- Windows: WinMM device selector (hidden on macOS/Linux) --
        self.winmm_group = QGroupBox("Windows MIDI Device")
        winmm_layout = QVBoxLayout(self.winmm_group)
        winmm_row = QHBoxLayout()
        winmm_row.addWidget(QLabel("Output device:"))
        self.winmm_combo = QComboBox()
        if self._winmm_devices:
            for d in self._winmm_devices:
                self.winmm_combo.addItem(d["name"], userData=d["index"])
        else:
            self.winmm_combo.addItem("(no MIDI devices found — run midi_bridge.py)", userData=-1)
        winmm_row.addWidget(self.winmm_combo, stretch=1)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_winmm_devices)
        winmm_row.addWidget(refresh_btn)
        winmm_layout.addLayout(winmm_row)
        bridge_lbl = QLabel(
            "No device?  Run <b>tools/midi_bridge.py</b> once, then click Refresh."
        )
        bridge_lbl.setWordWrap(True)
        winmm_layout.addWidget(bridge_lbl)
        # Only show on Windows
        self.winmm_group.setVisible(sys.platform == "win32")
        midi_layout.addWidget(self.winmm_group)

        # -- macOS / Linux: rtmidi port selector (hidden on Windows) --------
        self.rtmidi_group = QGroupBox("macOS / Linux MIDI Port")
        rtmidi_layout = QVBoxLayout(self.rtmidi_group)
        rtmidi_info = QLabel(
            "Select an existing MIDI output port, or leave as "
            "<b>(create virtual port)</b> to expose a new virtual device."
        )
        rtmidi_info.setWordWrap(True)
        rtmidi_layout.addWidget(rtmidi_info)
        rtmidi_row = QHBoxLayout()
        rtmidi_row.addWidget(QLabel("Output port:"))
        self.rtmidi_combo = QComboBox()
        self._populate_rtmidi_combo()
        rtmidi_row.addWidget(self.rtmidi_combo, stretch=1)
        rtmidi_refresh_btn = QPushButton("Refresh")
        rtmidi_refresh_btn.clicked.connect(self._refresh_rtmidi_ports)
        rtmidi_row.addWidget(rtmidi_refresh_btn)
        rtmidi_layout.addLayout(rtmidi_row)
        # Only show on non-Windows
        self.rtmidi_group.setVisible(sys.platform != "win32")
        midi_layout.addWidget(self.rtmidi_group)

        ch_row = QHBoxLayout()
        ch_row.addWidget(QLabel("MIDI channel:"))
        self.channel_spin = QSpinBox()
        self.channel_spin.setRange(1, 16)
        self.channel_spin.setValue(self.settings.midi.channel)
        self.channel_spin.valueChanged.connect(lambda v: setattr(self.settings.midi, "channel", v))
        ch_row.addWidget(self.channel_spin)
        midi_layout.addLayout(ch_row)

        vel_row = QHBoxLayout()
        vel_row.addWidget(QLabel("Default velocity:"))
        self.vel_spin = QSpinBox()
        self.vel_spin.setRange(1, 127)
        self.vel_spin.setValue(self.settings.midi.velocity_default)
        self.vel_spin.valueChanged.connect(lambda v: setattr(self.settings.midi, "velocity_default", v))
        vel_row.addWidget(self.vel_spin)
        midi_layout.addLayout(vel_row)
        layout.addWidget(self.midi_group)

        # -- MIDI file path --
        self.file_group = QGroupBox("MIDI File Path")
        file_layout = QHBoxLayout(self.file_group)
        self.file_edit = QLineEdit("output.mid")
        file_layout.addWidget(self.file_edit, stretch=1)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_save)
        file_layout.addWidget(browse_btn)
        layout.addWidget(self.file_group)
        self.file_group.setVisible(False)

        layout.addStretch()

    # ------------------------------------------------------------------

    def _populate_rtmidi_combo(self) -> None:
        """Fill rtmidi combo box from the cached port list."""
        self.rtmidi_combo.clear()
        self.rtmidi_combo.addItem("(create virtual port)", userData=-1)
        for idx, name in enumerate(self._rtmidi_ports):
            self.rtmidi_combo.addItem(name, userData=idx)

    def _on_type_changed(self, index: int):
        type_map = {0: "midi_live", 1: "midi_file", 2: "audio", 3: "speakers_only"}
        self.settings.output_type = type_map.get(index, "midi_live")
        self.file_group.setVisible(index == 1)

    def _refresh_winmm_devices(self) -> None:
        self._winmm_devices = _load_winmm_devices()
        self.winmm_combo.clear()
        if self._winmm_devices:
            for d in self._winmm_devices:
                self.winmm_combo.addItem(d["name"], userData=d["index"])
        else:
            self.winmm_combo.addItem(
                "(no MIDI devices found — run midi_bridge.py)", userData=-1
            )

    def _refresh_rtmidi_ports(self) -> None:
        self._rtmidi_ports = _load_rtmidi_ports()
        self._populate_rtmidi_combo()

    def _browse_save(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save MIDI File", "output.mid", "MIDI Files (*.mid)"
        )
        if path:
            self.file_edit.setText(path)

    @property
    def midi_port_name(self) -> str:
        return self.port_name_edit.text() or "VoiceToMIDI"

    @property
    def midi_file_path(self) -> str:
        return self.file_edit.text() or "output.mid"

    @property
    def winmm_device_index(self) -> int:
        """Return the selected WinMM device index, or -1 (auto) on non-Windows."""
        if sys.platform != "win32":
            return -1
        data = self.winmm_combo.currentData()
        return data if data is not None else -1

    @property
    def rtmidi_port_index(self) -> int:
        """Return the selected rtmidi port index, or -1 to create a virtual port.

        On Windows always returns -1 (WinMM is used instead).
        """
        if sys.platform == "win32":
            return -1
        data = self.rtmidi_combo.currentData()
        return data if data is not None else -1
