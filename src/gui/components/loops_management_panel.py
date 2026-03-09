"""UI panel for saving, loading, and managing loops."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QMessageBox, QGroupBox, QComboBox,
    QDialog, QSpinBox
)
from PyQt6.QtCore import Qt, pyqtSignal

from src.processing.loop_storage import LoopStorageManager, LoopData
from src.processing.loop_categories import LoopCategoriesManager


class SaveLoopDialog(QDialog):
    """Dialog for saving the current loop."""
    
    def __init__(self, categories_manager: LoopCategoriesManager, parent=None):
        super().__init__(parent)
        self.categories_manager = categories_manager
        self.loop_name = ""
        self.category = ""
        self._build_ui()
    
    def _build_ui(self):
        """Build dialog UI."""
        self.setWindowTitle("Save Loop")
        self.setMinimumWidth(400)
        
        layout = QVBoxLayout(self)
        
        # Loop name
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Loop name:"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter loop name...")
        name_layout.addWidget(self.name_input)
        layout.addLayout(name_layout)
        
        # Category selection
        cat_layout = QHBoxLayout()
        cat_layout.addWidget(QLabel("Category:"))
        self.category_combo = QComboBox()
        for cat_name in self.categories_manager.get_category_names():
            self.category_combo.addItem(cat_name)
        cat_layout.addWidget(self.category_combo)
        layout.addLayout(cat_layout)
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(save_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addLayout(btn_layout)
    
    def get_data(self) -> tuple[str, str]:
        """Get the entered name and category."""
        return self.name_input.text().strip(), self.category_combo.currentText()


class LoopsManagementPanel(QWidget):
    """Panel for managing saved loops (save, load, delete)."""
    
    loop_loaded = pyqtSignal(LoopData)  # Emitted when a loop is loaded
    
    def __init__(
        self,
        storage_manager: LoopStorageManager,
        categories_manager: LoopCategoriesManager,
        parent=None
    ):
        super().__init__(parent)
        self.storage_manager = storage_manager
        self.categories_manager = categories_manager
        self._build_ui()
        self._populate_lists()
    
    def _build_ui(self):
        """Build the UI layout."""
        layout = QVBoxLayout(self)
        
        # Title
        title_label = QLabel("Loop Storage")
        title_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title_label)
        
        # Description
        desc_label = QLabel(
            "Save and load keyboard/drum loops with category organization."
        )
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)
        
        # -- Filter/View options --
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Filter by:"))
        
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["All", "Keyboard", "Drum"])
        self.filter_combo.currentIndexChanged.connect(self._on_filter_changed)
        filter_layout.addWidget(self.filter_combo)
        
        filter_layout.addWidget(QLabel("Category:"))
        self.category_filter_combo = QComboBox()
        self.category_filter_combo.addItem("All")
        for cat in self.categories_manager.get_category_names():
            self.category_filter_combo.addItem(cat)
        self.category_filter_combo.currentIndexChanged.connect(self._on_filter_changed)
        filter_layout.addWidget(self.category_filter_combo)
        
        layout.addLayout(filter_layout)
        
        # -- Saved loops list --
        list_group = QGroupBox("Saved Loops")
        list_layout = QVBoxLayout(list_group)
        
        self.loops_list = QListWidget()
        self.loops_list.itemSelectionChanged.connect(self._on_selection_changed)
        list_layout.addWidget(self.loops_list)
        
        layout.addWidget(list_group, stretch=1)
        
        # -- Load/Delete buttons --
        action_layout = QHBoxLayout()
        
        self.load_btn = QPushButton("Load Selected")
        self.load_btn.setStyleSheet("background-color: #2ecc71; color: white; font-weight: bold;")
        self.load_btn.clicked.connect(self._load_loop)
        self.load_btn.setEnabled(False)
        action_layout.addWidget(self.load_btn)
        
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold;")
        self.delete_btn.clicked.connect(self._delete_loop)
        self.delete_btn.setEnabled(False)
        action_layout.addWidget(self.delete_btn)
        
        layout.addLayout(action_layout)
    
    def save_current_loop(
        self,
        mode: str,
        events: dict,
        loop_metadata: dict,
    ) -> bool:
        """
        Save the current loop.
        
        Args:
            mode: "keyboard" or "drum"
            events: Loop events dict
            loop_metadata: Loop metadata dict
        
        Returns:
            True if saved, False if cancelled
        """
        dialog = SaveLoopDialog(self.categories_manager, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        
        name, category = dialog.get_data()
        
        if not name:
            QMessageBox.warning(self, "Empty Name", "Please enter a loop name.")
            return False
        
        self.storage_manager.save_loop(name, category, mode, events, loop_metadata)
        self._populate_lists()
        
        QMessageBox.information(self, "Success", f"Loop '{name}' saved successfully!")
        return True
    
    def _populate_lists(self):
        """Populate the loops list with current filter."""
        self._on_filter_changed()
    
    def _on_filter_changed(self):
        """Update list based on filter selections."""
        self.loops_list.clear()
        
        # Get filter values
        mode_filter = self.filter_combo.currentText()
        category_filter = self.category_filter_combo.currentText()
        
        # Get loops matching filters
        loops = self.storage_manager.get_all_loops()
        
        if mode_filter != "All":
            mode_val = "keyboard" if mode_filter == "Keyboard" else "drum"
            loops = [l for l in loops if l.mode == mode_val]
        
        if category_filter != "All":
            loops = [l for l in loops if l.category == category_filter]
        
        # Populate list
        for loop in sorted(loops, key=lambda l: l.timestamp, reverse=True):
            mode_icon = "🎹" if loop.mode == "keyboard" else "🥁"
            display_text = f"{mode_icon} {loop.name} ({loop.category}) - {loop.timestamp[:10]}"
            
            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, loop.loop_id)
            self.loops_list.addItem(item)
    
    def _on_selection_changed(self):
        """Enable/disable action buttons based on selection."""
        has_selection = len(self.loops_list.selectedItems()) > 0
        self.load_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)
    
    def _load_loop(self):
        """Load the selected loop."""
        selected = self.loops_list.selectedItems()
        if not selected:
            return
        
        loop_id = selected[0].data(Qt.ItemDataRole.UserRole)
        loop = self.storage_manager.load_loop(loop_id)
        
        if loop:
            self.loop_loaded.emit(loop)
            QMessageBox.information(self, "Loaded", f"Loaded loop: {loop.name}")
        else:
            QMessageBox.warning(self, "Error", "Could not load loop.")
    
    def _delete_loop(self):
        """Delete the selected loop."""
        selected = self.loops_list.selectedItems()
        if not selected:
            return
        
        loop_name = selected[0].text()
        loop_id = selected[0].data(Qt.ItemDataRole.UserRole)
        
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete loop '{loop_name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            if self.storage_manager.delete_loop(loop_id):
                self._populate_lists()
                QMessageBox.information(self, "Deleted", "Loop deleted successfully!")
            else:
                QMessageBox.warning(self, "Error", "Could not delete loop.")
