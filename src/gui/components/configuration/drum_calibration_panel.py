from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QGroupBox, QComboBox, QProgressBar, QMessageBox, QListWidget
)
from PyQt6.QtCore import Qt, QTimer
from loguru import logger

from src.processing.voice_calibrator import VoiceCalibrator
from src.processing.pitch_detector import PitchDetector


class DrumCalibrationPanel(QWidget):
    """
    Voice-test / calibration panel for drum mode.

    Guides the user through pronouncing each drum element so the system can
    learn their voice's frequency ranges.
    """

    STEPS = [
        ("kick",  "🦵 Pronounce a KICK  — deep 'boom' or 'bd'"),
        ("snare", "🪘 Pronounce a SNARE — sharp 'ts' or 'ka'"),
        ("hihat", "🎩 Pronounce a HI-HAT — short 'tss' or 'ch'"),
        ("crash", "💥 Pronounce a CRASH  — long 'tshhh' or 'psh'"),
    ]

    def __init__(
        self,
        calibrator: VoiceCalibrator,
        pitch_detector: PitchDetector,
        parent=None,
    ):
        super().__init__(parent)
        self.calibrator = calibrator
        self.pitch_detector = pitch_detector
        self._current_step = 0
        self._listening = False
        self._listen_timer = QTimer(self)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # -- Profile management --
        profiles_group = QGroupBox("Saved Profiles")
        profiles_layout = QVBoxLayout(profiles_group)
        self.profiles_list = QListWidget()
        self._refresh_profiles()
        profiles_layout.addWidget(self.profiles_list)

        row = QHBoxLayout()
        load_btn = QPushButton("Load Selected")
        load_btn.clicked.connect(self._load_profile)
        delete_btn = QPushButton("Delete")
        delete_btn.clicked.connect(self._delete_profile)
        row.addWidget(load_btn)
        row.addWidget(delete_btn)
        profiles_layout.addLayout(row)
        layout.addWidget(profiles_group)

        # -- Calibration wizard --
        cal_group = QGroupBox("New Calibration (Voice Test)")
        cal_layout = QVBoxLayout(cal_group)

        self.instruction_label = QLabel("Press 'Start Calibration' to begin.")
        self.instruction_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.instruction_label.setWordWrap(True)
        cal_layout.addWidget(self.instruction_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, len(self.STEPS))
        self.progress_bar.setValue(0)
        cal_layout.addWidget(self.progress_bar)

        # Sample count indicators
        sample_row = QHBoxLayout()
        self._sample_labels: dict[str, QLabel] = {}
        for element, _ in self.STEPS:
            lbl = QLabel(f"{element}: 0")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._sample_labels[element] = lbl
            sample_row.addWidget(lbl)
        cal_layout.addLayout(sample_row)

        btn_row = QHBoxLayout()
        self.start_cal_btn = QPushButton("▶  Start Calibration")
        self.start_cal_btn.clicked.connect(self._start_calibration)
        self.record_btn = QPushButton("🎤  Record Sample")
        self.record_btn.setEnabled(False)
        self.record_btn.clicked.connect(self._record_next)
        self.save_btn = QPushButton("💾  Save Profile")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self._save_profile)
        btn_row.addWidget(self.start_cal_btn)
        btn_row.addWidget(self.record_btn)
        btn_row.addWidget(self.save_btn)
        cal_layout.addLayout(btn_row)
        layout.addWidget(cal_group)

        layout.addStretch()

    # ------------------------------------------------------------------

    def _refresh_profiles(self):
        self.profiles_list.clear()
        for name in self.calibrator.list_profiles():
            self.profiles_list.addItem(name)

    @property
    def selected_profile(self) -> str:
        item = self.profiles_list.currentItem()
        return item.text() if item else "default_profile"

    def _load_profile(self):
        name = self.selected_profile
        try:
            self.calibrator.load_profile(name)
            QMessageBox.information(self, "Profile Loaded", f"Profile '{name}' loaded.")
        except Exception as e:
            QMessageBox.warning(self, "Error", str(e))

    def _delete_profile(self):
        name = self.selected_profile
        profile_path = self.calibrator.profiles_dir / f"{name}.json"
        if profile_path.exists():
            profile_path.unlink()
            self._refresh_profiles()

    def _start_calibration(self):
        self.calibrator.reset()
        self._current_step = 0
        self.progress_bar.setValue(0)
        self.record_btn.setEnabled(True)
        self.save_btn.setEnabled(False)
        self._update_instruction()

    def _update_instruction(self):
        if self._current_step < len(self.STEPS):
            _, msg = self.STEPS[self._current_step]
            self.instruction_label.setText(msg + "\n(then press 'Record Sample')")
        else:
            self.instruction_label.setText("✅ All elements recorded! Press 'Save Profile'.")
            self.record_btn.setEnabled(False)
            self.save_btn.setEnabled(True)

    def feed_audio(self, audio_chunk, frequency: float):
        """
        Called externally with detected frequency so the panel can collect
        calibration samples when a recording is active.
        """
        if not self._listening:
            return
        if self._current_step < len(self.STEPS):
            element, _ = self.STEPS[self._current_step]
            self.calibrator.add_sample(element, frequency)
            count = self.calibrator.sample_count(element)
            self._sample_labels[element].setText(f"{element}: {count}")

    def _record_next(self):
        """Trigger a 1-second recording window for the current step."""
        if self._current_step >= len(self.STEPS):
            return
        element, _ = self.STEPS[self._current_step]
        self._listening = True
        self.record_btn.setEnabled(False)
        self.instruction_label.setText(f"🔴 Recording {element}… speak now!")

        def _finish():
            self._listening = False
            self._current_step += 1
            self.progress_bar.setValue(self._current_step)
            self._update_instruction()
            if self._current_step < len(self.STEPS):
                self.record_btn.setEnabled(True)

        QTimer.singleShot(1500, _finish)

    def _save_profile(self):
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Profile Name", "Enter a name for this profile:")
        if ok and name.strip():
            try:
                profile = self.calibrator.compute_profile(name.strip())
                self.calibrator.save_profile(profile)
                self._refresh_profiles()
                QMessageBox.information(self, "Saved", f"Profile '{name}' saved successfully.")
            except Exception as e:
                QMessageBox.warning(self, "Error", str(e))
