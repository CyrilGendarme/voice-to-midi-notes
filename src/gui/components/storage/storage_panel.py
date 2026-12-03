"""Storage panel with loop management interface."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel,
    QPushButton, QListWidget, QListWidgetItem, QMessageBox
)
from PyQt6.QtCore import pyqtSignal
from loguru import logger
from qt_ui_kit import HeaderLabel
from qt_ui_kit.theme import SPACE_MD, SPACE_SM

from src.processing.loop_storage import LoopStorageManager
from src.processing.loop_categories import LoopCategoriesManager


class LoopsTab(QWidget):
    """Tab for managing saved loops."""

    loop_loaded = pyqtSignal(str)  # Emits loop_id when a loop is selected

    def __init__(
        self,
        loop_storage_manager: LoopStorageManager,
        loop_categories_manager: LoopCategoriesManager,
        parent=None
    ):
        super().__init__(parent)
        self.loop_storage_manager = loop_storage_manager
        self.loop_categories_manager = loop_categories_manager
        self._build_ui()
        self._refresh_loop_list()

    def _build_ui(self) -> None:
        """Build the loops management UI."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE_MD, SPACE_MD, SPACE_MD, SPACE_MD)
        layout.setSpacing(SPACE_SM)

        # Title
        title = HeaderLabel("📁 Saved Loops")
        layout.addWidget(title)

        # Loop list
        self.loop_list = QListWidget()
        self.loop_list.itemSelectionChanged.connect(self._on_loop_selected)
        layout.addWidget(self.loop_list)

        # Button row
        button_layout = QHBoxLayout()
        
        self.load_btn = QPushButton("▶ Load Loop")
        self.load_btn.clicked.connect(self._load_selected_loop)
        button_layout.addWidget(self.load_btn)

        self.rename_btn = QPushButton("✏️ Rename")
        self.rename_btn.clicked.connect(self._rename_selected_loop)
        button_layout.addWidget(self.rename_btn)

        self.delete_btn = QPushButton("🗑️ Delete")
        self.delete_btn.clicked.connect(self._delete_selected_loop)
        button_layout.addWidget(self.delete_btn)

        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.clicked.connect(self._refresh_loop_list)
        button_layout.addWidget(self.refresh_btn)

        layout.addLayout(button_layout)

    def _refresh_loop_list(self) -> None:
        """Refresh the loop list from storage."""
        self.loop_list.clear()
        loops = self.loop_storage_manager.get_all_loops()
        
        if not loops:
            from PyQt6.QtCore import Qt
            item = QListWidgetItem("(No loops saved)")
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.loop_list.addItem(item)
            return

        for loop in sorted(loops, key=lambda l: l.timestamp, reverse=True):
            display_text = f"{loop.name}  [{loop.category}]  ({loop.mode})"
            item = QListWidgetItem(display_text)
            item.setData(256, loop.loop_id)  # Store loop_id in custom role
            self.loop_list.addItem(item)

    def _on_loop_selected(self) -> None:
        """Handle loop selection."""
        current = self.loop_list.currentItem()
        if current and current.data(256):  # Check if valid loop (has loop_id)
            self.load_btn.setEnabled(True)
            self.rename_btn.setEnabled(True)
            self.delete_btn.setEnabled(True)
        else:
            self.load_btn.setEnabled(False)
            self.rename_btn.setEnabled(False)
            self.delete_btn.setEnabled(False)

    def _load_selected_loop(self) -> None:
        """Load the selected loop."""
        current = self.loop_list.currentItem()
        if not current or not current.data(256):
            QMessageBox.warning(self, "No Selection", "Please select a loop to load.")
            return

        loop_id = current.data(256)
        loop = self.loop_storage_manager.load_loop(loop_id)
        if loop:
            self.loop_loaded.emit(loop_id)
            logger.info(f"Loaded loop: {loop.name} ({loop_id[:8]}...)")
            QMessageBox.information(self, "Loop Loaded", f"Loaded: {loop.name}")
        else:
            QMessageBox.critical(self, "Error", "Failed to load loop.")

    def _rename_selected_loop(self) -> None:
        """Rename the selected loop."""
        current = self.loop_list.currentItem()
        if not current or not current.data(256):
            QMessageBox.warning(self, "No Selection", "Please select a loop to rename.")
            return

        loop_id = current.data(256)
        loop = self.loop_storage_manager.load_loop(loop_id)
        if not loop:
            return

        # Simple rename dialog using input
        from PyQt6.QtWidgets import QInputDialog
        new_name, ok = QInputDialog.getText(
            self,
            "Rename Loop",
            f"New name for '{loop.name}':",
            text=loop.name
        )

        if ok and new_name:
            if self.loop_storage_manager.rename_loop(loop_id, new_name):
                logger.info(f"Renamed loop to: {new_name}")
                self._refresh_loop_list()
                QMessageBox.information(self, "Success", f"Loop renamed to: {new_name}")
            else:
                QMessageBox.critical(self, "Error", "Failed to rename loop.")

    def _delete_selected_loop(self) -> None:
        """Delete the selected loop."""
        current = self.loop_list.currentItem()
        if not current or not current.data(256):
            QMessageBox.warning(self, "No Selection", "Please select a loop to delete.")
            return

        loop_id = current.data(256)
        loop = self.loop_storage_manager.load_loop(loop_id)
        if not loop:
            return

        # Confirm deletion
        reply = QMessageBox.question(
            self,
            "Delete Loop",
            f"Are you sure you want to delete '{loop.name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            if self.loop_storage_manager.delete_loop(loop_id):
                logger.info(f"Deleted loop: {loop.name}")
                self._refresh_loop_list()
                QMessageBox.information(self, "Success", "Loop deleted.")
            else:
                QMessageBox.critical(self, "Error", "Failed to delete loop.")


class StoragePanel(QWidget):
    """Storage tab with subtabs for managing loops and other saved data."""

    def __init__(
        self,
        loop_storage_manager: LoopStorageManager,
        loop_categories_manager: LoopCategoriesManager,
        parent=None
    ):
        super().__init__(parent)
        self.loop_storage_manager = loop_storage_manager
        self.loop_categories_manager = loop_categories_manager
        self._build_ui()

    def _build_ui(self) -> None:
        """Build the storage panel with subtabs."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Subtabs for Storage
        subtabs = QTabWidget()
        subtabs.setDocumentMode(True)

        self.loops_tab = LoopsTab(
            self.loop_storage_manager,
            self.loop_categories_manager
        )
        subtabs.addTab(self.loops_tab, "Loops")

        layout.addWidget(subtabs)
