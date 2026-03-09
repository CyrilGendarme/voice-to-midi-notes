from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTabWidget
)

from .input_panel import InputPanel
from .output_panel import OutputPanel
from .drum_calibration_panel import DrumCalibrationPanel
from .drum_sequencer_panel import DrumSequencerPanel
from .loop_categories_panel import LoopCategoriesPanel
from .loops_management_panel import LoopsManagementPanel
from config.settings import AppSettings
from src.processing.voice_calibrator import VoiceCalibrator
from src.processing.pitch_detector import PitchDetector
from src.processing.loop_categories import LoopCategoriesManager
from src.processing.loop_storage import LoopStorageManager


class ConfigurationPanel(QWidget):
    """Container panel that holds all configuration subtabs."""

    def __init__(
        self,
        settings: AppSettings,
        voice_calibrator: VoiceCalibrator,
        pitch_detector: PitchDetector,
        categories_manager: LoopCategoriesManager,
        storage_manager: LoopStorageManager,
        parent=None,
    ):
        super().__init__(parent)
        self.settings = settings
        self.voice_calibrator = voice_calibrator
        self.pitch_detector = pitch_detector
        self.categories_manager = categories_manager
        self.storage_manager = storage_manager
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Create subtabs
        tabs = QTabWidget()

        # Input subtab
        self.input_panel = InputPanel(self.settings)
        tabs.addTab(self.input_panel, "🎙️ Input")

        # Output subtab
        self.output_panel = OutputPanel(self.settings)
        tabs.addTab(self.output_panel, "🔊 Output")

        # Grid subtab
        self.grid_panel = DrumSequencerPanel(self.settings.drum_sequencer)
        tabs.addTab(self.grid_panel, "Grid")

        # Drum Calibration subtab
        self.drum_cal_panel = DrumCalibrationPanel(self.voice_calibrator, self.pitch_detector)
        tabs.addTab(self.drum_cal_panel, "🥁 Drum Calibration")

        # Loop Categories subtab
        self.loop_categories_panel = LoopCategoriesPanel(self.categories_manager)
        tabs.addTab(self.loop_categories_panel, "📁 Loop Categories")

        # Loop Storage subtab
        self.loops_mgmt_panel = LoopsManagementPanel(
            self.storage_manager, self.categories_manager
        )
        tabs.addTab(self.loops_mgmt_panel, "💾 Loop Storage")

        layout.addWidget(tabs)

    @property
    def input_panel_ref(self):
        """Expose input panel for external access."""
        return self.input_panel

    @property
    def output_panel_ref(self):
        """Expose output panel for external access."""
        return self.output_panel

    @property
    def grid_panel_ref(self):
        """Expose grid panel for external access."""
        return self.grid_panel

    @property
    def drum_cal_panel_ref(self):
        """Expose drum calibration panel for external access."""
        return self.drum_cal_panel

    @property
    def loop_categories_panel_ref(self):
        """Expose loop categories panel for external access."""
        return self.loop_categories_panel

    @property
    def loops_mgmt_panel_ref(self):
        """Expose loop storage/management panel for external access."""
        return self.loops_mgmt_panel
