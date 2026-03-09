"""Loop categories manager — create, delete, rename categories and persist to XML."""

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional
from loguru import logger


class LoopCategory:
    """Represents a single loop category."""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
    
    def __repr__(self):
        return f"LoopCategory(name={self.name!r}, description={self.description!r})"


class LoopCategoriesManager:
    """Manages loop categories with persistence to XML file."""
    
    # Default categories
    DEFAULT_CATEGORIES = [
        "Ambient",
        "Acoustic",
        "Electronic",
        "Jazz",
        "Classical",
        "World",
        "Experimental",
    ]
    
    def __init__(self, xml_path: Optional[Path] = None):
        """
        Initialize the categories manager.
        
        Args:
            xml_path: Path to the XML file for persistence.
                     If None, uses default location in user's data directory.
        """
        if xml_path is None:
            # Default to user's local data folder
            data_dir = Path.home() / ".voice-to-midi" / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            xml_path = data_dir / "loop_categories.xml"
        
        self.xml_path = xml_path
        self.categories: list[LoopCategory] = []
        
        # Load from file if it exists, otherwise create with defaults
        if self.xml_path.exists():
            self._load_from_xml()
        else:
            self._initialize_defaults()
            self._save_to_xml()
    
    def _initialize_defaults(self) -> None:
        """Initialize with default categories."""
        self.categories = [
            LoopCategory(name) for name in self.DEFAULT_CATEGORIES
        ]
    
    def add_category(self, name: str, description: str = "") -> bool:
        """
        Add a new category.
        
        Args:
            name: Name of the category
            description: Optional description
        
        Returns:
            True if added, False if name already exists
        """
        # Check for duplicates
        if any(c.name.lower() == name.lower() for c in self.categories):
            logger.warning(f"Category '{name}' already exists")
            return False
        
        self.categories.append(LoopCategory(name, description))
        self._save_to_xml()
        logger.info(f"Added category: {name}")
        return True
    
    def delete_category(self, name: str) -> bool:
        """
        Delete a category by name.
        
        Args:
            name: Name of the category to delete
        
        Returns:
            True if deleted, False if not found
        """
        original_count = len(self.categories)
        self.categories = [c for c in self.categories if c.name != name]
        
        if len(self.categories) < original_count:
            self._save_to_xml()
            logger.info(f"Deleted category: {name}")
            return True
        
        logger.warning(f"Category '{name}' not found")
        return False
    
    def rename_category(self, old_name: str, new_name: str) -> bool:
        """
        Rename a category.
        
        Args:
            old_name: Current name of the category
            new_name: New name for the category
        
        Returns:
            True if renamed, False if not found or new name already exists
        """
        # Check if new name already exists
        if any(c.name.lower() == new_name.lower() for c in self.categories):
            logger.warning(f"Category '{new_name}' already exists")
            return False
        
        for category in self.categories:
            if category.name == old_name:
                category.name = new_name
                self._save_to_xml()
                logger.info(f"Renamed category: {old_name} → {new_name}")
                return True
        
        logger.warning(f"Category '{old_name}' not found")
        return False
    
    def get_category_names(self) -> list[str]:
        """Get all category names."""
        return [c.name for c in self.categories]
    
    def get_categories(self) -> list[LoopCategory]:
        """Get all categories."""
        return self.categories.copy()
    
    def _save_to_xml(self) -> None:
        """Save categories to XML file."""
        root = ET.Element("loop_categories")
        
        for category in self.categories:
            cat_elem = ET.SubElement(root, "category")
            cat_elem.set("name", category.name)
            if category.description:
                cat_elem.set("description", category.description)
        
        tree = ET.ElementTree(root)
        self.xml_path.parent.mkdir(parents=True, exist_ok=True)
        tree.write(self.xml_path, encoding="utf-8", xml_declaration=True)
        logger.debug(f"Saved categories to {self.xml_path}")
    
    def _load_from_xml(self) -> None:
        """Load categories from XML file."""
        try:
            tree = ET.parse(self.xml_path)
            root = tree.getroot()
            
            self.categories = []
            for elem in root.findall("category"):
                name = elem.get("name")
                description = elem.get("description", "")
                if name:
                    self.categories.append(LoopCategory(name, description))
            
            logger.debug(f"Loaded {len(self.categories)} categories from {self.xml_path}")
        except Exception as e:
            logger.error(f"Failed to load categories from {self.xml_path}: {e}")
            self._initialize_defaults()
