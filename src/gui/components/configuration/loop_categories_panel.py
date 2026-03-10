"""UI panel for managing loop categories."""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QMessageBox, QGroupBox
)
from PyQt6.QtCore import Qt

from src.processing.loop_categories import LoopCategoriesManager


class LoopCategoriesPanel(QWidget):
    """Panel for creating, deleting, and renaming loop categories."""
    
    def __init__(self, categories_manager: LoopCategoriesManager, parent=None):
        super().__init__(parent)
        self.categories_manager = categories_manager
        self._build_ui()
        self._populate_list()
    
    def _build_ui(self):
        """Build the UI layout."""
        layout = QVBoxLayout(self)
        
        # Title
        title_label = QLabel("Loop Categories")
        title_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title_label)
        
        # Description
        desc_label = QLabel(
            "Organize your loops into custom categories. "
            "Categories are saved locally and persist between sessions."
        )
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)
        
        # -- Categories list --
        list_group = QGroupBox("Categories")
        list_layout = QVBoxLayout(list_group)
        
        self.categories_list = QListWidget()
        self.categories_list.itemSelectionChanged.connect(self._on_selection_changed)
        list_layout.addWidget(self.categories_list)
        
        layout.addWidget(list_group, stretch=1)
        
        # -- Add new category --
        add_group = QGroupBox("Add New Category")
        add_layout = QHBoxLayout(add_group)
        
        self.add_name_input = QLineEdit()
        self.add_name_input.setPlaceholderText("Enter new category name...")
        self.add_name_input.returnPressed.connect(self._add_category)
        add_layout.addWidget(self.add_name_input)
        
        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self._add_category)
        add_layout.addWidget(add_btn)
        
        layout.addWidget(add_group)
        
        # -- Rename category --
        rename_group = QGroupBox("Rename Selected")
        rename_layout = QHBoxLayout(rename_group)
        
        self.rename_input = QLineEdit()
        self.rename_input.setPlaceholderText("New name for selected category...")
        self.rename_input.returnPressed.connect(self._rename_category)
        self.rename_input.setEnabled(False)
        rename_layout.addWidget(self.rename_input)
        
        rename_btn = QPushButton("Rename")
        rename_btn.clicked.connect(self._rename_category)
        self.rename_btn = rename_btn
        self.rename_btn.setEnabled(False)
        rename_layout.addWidget(rename_btn)
        
        layout.addWidget(rename_group)
        
        # -- Delete category --
        delete_layout = QHBoxLayout()
        delete_layout.addStretch()
        
        delete_btn = QPushButton("Delete Selected")
        delete_btn.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold;")
        delete_btn.clicked.connect(self._delete_category)
        self.delete_btn = delete_btn
        self.delete_btn.setEnabled(False)
        delete_layout.addWidget(delete_btn)
        
        layout.addLayout(delete_layout)
    
    def _populate_list(self):
        """Populate the categories list."""
        self.categories_list.clear()
        for category in self.categories_manager.get_categories():
            item = QListWidgetItem(category.name)
            item.setData(Qt.ItemDataRole.UserRole, category.name)
            self.categories_list.addItem(item)
    
    def _on_selection_changed(self):
        """Enable/disable rename and delete buttons based on selection."""
        selected = self.categories_list.selectedItems()
        has_selection = len(selected) > 0
        
        self.rename_input.setEnabled(has_selection)
        self.rename_btn.setEnabled(has_selection)
        self.delete_btn.setEnabled(has_selection)
        
        # Pre-fill rename input with selected category name
        if has_selection:
            self.rename_input.setText(selected[0].text())
            self.rename_input.selectAll()
    
    def _add_category(self):
        """Add a new category."""
        name = self.add_name_input.text().strip()
        
        if not name:
            QMessageBox.warning(self, "Empty Name", "Please enter a category name.")
            return
        
        if self.categories_manager.add_category(name):
            self.add_name_input.clear()
            self._populate_list()
        else:
            QMessageBox.warning(
                self,
                "Duplicate Category",
                f"A category named '{name}' already exists."
            )
    
    def _rename_category(self):
        """Rename the selected category."""
        selected = self.categories_list.selectedItems()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please select a category to rename.")
            return
        
        old_name = selected[0].text()
        new_name = self.rename_input.text().strip()
        
        if not new_name:
            QMessageBox.warning(self, "Empty Name", "Please enter a new name.")
            return
        
        if old_name == new_name:
            return  # No change
        
        if self.categories_manager.rename_category(old_name, new_name):
            self._populate_list()
            self.rename_input.clear()
        else:
            QMessageBox.warning(
                self,
                "Rename Failed",
                f"Could not rename to '{new_name}'. Name may already exist."
            )
    
    def _delete_category(self):
        """Delete the selected category."""
        selected = self.categories_list.selectedItems()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please select a category to delete.")
            return
        
        name = selected[0].text()
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete category '{name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            if self.categories_manager.delete_category(name):
                self._populate_list()
                self.rename_input.clear()
            else:
                QMessageBox.warning(self, "Delete Failed", f"Could not delete '{name}'.")
