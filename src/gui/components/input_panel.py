from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QFileDialog, QGroupBox, QSpinBox
)
from PyQt6.QtCore import Qt

from config.settings import AppSettings
from src.audio.device_probe import get_available_input_devices


class InputPanel(QWidget):
    """Panel for selecting the audio input source and device."""

    def __init__(self, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.selected_file: str = ""
        self.selected_device: int = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # -- Input type selector --
        type_group = QGroupBox("Input Source")
        type_layout = QHBoxLayout(type_group)

        type_layout.addWidget(QLabel("Type:"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(["Microphone / USB", "Audio File", "Software / Virtual"])
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)
        type_layout.addWidget(self.type_combo)
        layout.addWidget(type_group)

        # -- Device selector (mic / software) --
        self.device_group = QGroupBox("Device")
        device_layout = QHBoxLayout(self.device_group)

        self.device_combo = QComboBox()
        self._populate_devices()
        device_layout.addWidget(self.device_combo)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._populate_devices)
        device_layout.addWidget(refresh_btn)
        layout.addWidget(self.device_group)

        # -- File selector --
        self.file_group = QGroupBox("Audio File")
        file_layout = QHBoxLayout(self.file_group)
        self.file_label = QLabel("No file selected")
        self.file_label.setWordWrap(True)
        file_layout.addWidget(self.file_label, stretch=1)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_file)
        file_layout.addWidget(browse_btn)
        layout.addWidget(self.file_group)
        self.file_group.setVisible(False)

        # -- Buffer size --
        buf_group = QGroupBox("Buffer Size (samples)")
        buf_layout = QHBoxLayout(buf_group)
        self.buffer_spin = QSpinBox()
        self.buffer_spin.setRange(128, 4096)
        self.buffer_spin.setSingleStep(128)
        self.buffer_spin.setValue(self.settings.audio.buffer_size)
        self.buffer_spin.valueChanged.connect(lambda v: setattr(self.settings.audio, "buffer_size", v))
        buf_layout.addWidget(self.buffer_spin)
        layout.addWidget(buf_group)

        layout.addStretch()

    # ------------------------------------------------------------------

    def _populate_devices(self):
        """Populate device combo with only available (plugged-in) devices."""
        self.device_combo.clear()
        available_devices = get_available_input_devices()

        if not available_devices:
            self.device_combo.addItem("(no audio devices found)", userData=-1)
        else:
            for device in available_devices:
                label = f"[{device['id']}] {device['name']} ({device['channels']}ch)"
                self.device_combo.addItem(label, userData=device["id"])

        if self.device_combo.count() > 0:
            self.selected_device = self.device_combo.currentData()
        self.device_combo.currentIndexChanged.connect(self._on_device_changed)

    def _on_device_changed(self, _):
        self.selected_device = self.device_combo.currentData()

    def _on_type_changed(self, index: int):
        is_file = index == 1
        self.file_group.setVisible(is_file)
        self.device_group.setVisible(not is_file)
        type_map = {0: "mic", 1: "file", 2: "software"}
        self.settings.input_type = type_map[index]

    def _browse_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Audio File", "",
            "Audio Files (*.wav *.mp3 *.flac *.ogg *.aiff);;All Files (*)"
        )
        if path:
            self.selected_file = path
            self.file_label.setText(path)
