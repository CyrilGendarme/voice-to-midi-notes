from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTabWidget
)

from .input_panel import InputPanel
from .output_panel import OutputPanel
from .drum_calibration_panel import DrumCalibrationPanel
from ..live.drum.drum_sequencer_panel import DrumSequencerPanel
from .keyboard_settings_panel import KeyboardSettingsPanel
from .loop_categories_panel import LoopCategoriesPanel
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
        self.tabs = None
        self.keyboard_settings_tab_index = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Create subtabs
        self.tabs = QTabWidget()

        # Input subtab
        self.input_panel = InputPanel(self.settings)
        self.tabs.addTab(self.input_panel, "🎙️ Input")

        # Output subtab
        self.output_panel = OutputPanel(self.settings)
        self.tabs.addTab(self.output_panel, "🔊 Output")

        # Grid subtab
        self.grid_panel = DrumSequencerPanel(self.settings.drum_sequencer)
        self.tabs.addTab(self.grid_panel, "Grid")

        # Keyboard Settings subtab (only shown in keyboard mode)
        self.keyboard_settings_panel = KeyboardSettingsPanel(self.settings.keyboard)
        self.keyboard_settings_tab_index = self.tabs.addTab(
            self.keyboard_settings_panel, "⌨️ Keyboard"
        )

        # Drum Calibration subtab
        self.drum_cal_panel = DrumCalibrationPanel(self.voice_calibrator, self.pitch_detector)
        self.tabs.addTab(self.drum_cal_panel, "🥁 Drum Calibration")

        # Loop Categories subtab
        self.loop_categories_panel = LoopCategoriesPanel(self.categories_manager)
        self.tabs.addTab(self.loop_categories_panel, "📁 Loop Categories")

        layout.addWidget(self.tabs)

        # Update keyboard tab visibility based on current mode
        self.update_keyboard_tab_visibility()

    def update_keyboard_tab_visibility(self):
        """Show/hide keyboard settings tab based on app mode."""
        is_keyboard_mode = self.settings.mode == "keyboard"
        if self.keyboard_settings_tab_index is not None:
            widget = self.tabs.widget(self.keyboard_settings_tab_index)
            if widget is not None:
                self.tabs.setTabVisible(
                    self.keyboard_settings_tab_index, is_keyboard_mode
                )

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
    def keyboard_settings_panel_ref(self):
        """Expose keyboard settings panel for external access."""
        return self.keyboard_settings_panel

    @property
    def drum_cal_panel_ref(self):
        """Expose drum calibration panel for external access."""
        return self.drum_cal_panel

    @property
    def loop_categories_panel_ref(self):
        """Expose loop categories panel for external access."""
        return self.loop_categories_panel
