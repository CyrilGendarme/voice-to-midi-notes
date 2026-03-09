"""Tests for loop categories manager."""

import pytest
import tempfile
from pathlib import Path
from src.processing.loop_categories import LoopCategory, LoopCategoriesManager


class TestLoopCategory:
    """Tests for the LoopCategory class."""

    def test_create_category_with_name_only(self):
        """Test creating a category with just a name."""
        cat = LoopCategory("Jazz")
        assert cat.name == "Jazz"
        assert cat.description == ""

    def test_create_category_with_description(self):
        """Test creating a category with name and description."""
        cat = LoopCategory("Jazz", "Improvised music styles")
        assert cat.name == "Jazz"
        assert cat.description == "Improvised music styles"

    def test_category_repr(self):
        """Test category string representation."""
        cat = LoopCategory("Classical", "Orchestral works")
        assert repr(cat) == "LoopCategory(name='Classical', description='Orchestral works')"


class TestLoopCategoriesManager:
    """Tests for the LoopCategoriesManager class."""

    @pytest.fixture
    def temp_xml_file(self):
        """Create a temporary XML file for testing."""
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False) as f:
            temp_path = Path(f.name)
        yield temp_path
        # Cleanup
        if temp_path.exists():
            temp_path.unlink()

    def test_manager_initializes_with_defaults(self, temp_xml_file):
        """Test manager initializes with default categories."""
        manager = LoopCategoriesManager(temp_xml_file)
        assert len(manager.categories) > 0
        names = manager.get_category_names()
        assert "Ambient" in names
        assert "Jazz" in names

    def test_manager_loads_from_xml(self, temp_xml_file):
        """Test manager can save and load categories from XML."""
        # Create and save
        manager1 = LoopCategoriesManager(temp_xml_file)
        manager1.add_category("Rock", "Rock music")
        manager1.add_category("Blues", "Blues music")

        # Load in new manager instance
        manager2 = LoopCategoriesManager(temp_xml_file)
        names = manager2.get_category_names()
        assert "Rock" in names
        assert "Blues" in names

    def test_add_category(self, temp_xml_file):
        """Test adding a new category."""
        manager = LoopCategoriesManager(temp_xml_file)
        initial_count = len(manager.categories)
        
        result = manager.add_category("Reggae", "Reggae music")
        assert result is True
        assert len(manager.categories) == initial_count + 1
        assert "Reggae" in manager.get_category_names()

    def test_add_duplicate_category_fails(self, temp_xml_file):
        """Test adding a duplicate category returns False."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("Funk")
        
        result = manager.add_category("Funk")
        assert result is False

    def test_add_category_case_insensitive_duplicate(self, temp_xml_file):
        """Test that duplicate check is case-insensitive."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("Pop")
        
        result = manager.add_category("pop")
        assert result is False

    def test_delete_category(self, temp_xml_file):
        """Test deleting a category."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("Techno")
        initial_count = len(manager.categories)
        
        result = manager.delete_category("Techno")
        assert result is True
        assert len(manager.categories) == initial_count - 1
        assert "Techno" not in manager.get_category_names()

    def test_delete_nonexistent_category_fails(self, temp_xml_file):
        """Test deleting a non-existent category returns False."""
        manager = LoopCategoriesManager(temp_xml_file)
        
        result = manager.delete_category("Nonexistent")
        assert result is False

    def test_rename_category(self, temp_xml_file):
        """Test renaming a category."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("House")
        
        result = manager.rename_category("House", "Deep House")
        assert result is True
        assert "House" not in manager.get_category_names()
        assert "Deep House" in manager.get_category_names()

    def test_rename_to_existing_name_fails(self, temp_xml_file):
        """Test renaming to an existing name fails."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("Trance")
        manager.add_category("EDM")
        
        result = manager.rename_category("Trance", "EDM")
        assert result is False
        assert "Trance" in manager.get_category_names()

    def test_rename_nonexistent_category_fails(self, temp_xml_file):
        """Test renaming a non-existent category fails."""
        manager = LoopCategoriesManager(temp_xml_file)
        
        result = manager.rename_category("Nonexistent", "NewName")
        assert result is False

    def test_get_category_names(self, temp_xml_file):
        """Test getting all category names."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("Soul")
        manager.add_category("Funk")
        
        names = manager.get_category_names()
        assert isinstance(names, list)
        assert "Soul" in names
        assert "Funk" in names

    def test_get_categories(self, temp_xml_file):
        """Test getting all category objects."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("Gospel", "Gospel music")
        
        categories = manager.get_categories()
        assert isinstance(categories, list)
        assert all(isinstance(c, LoopCategory) for c in categories)
        names = [c.name for c in categories]
        assert "Gospel" in names

    def test_persistence_after_operations(self, temp_xml_file):
        """Test that categories persist after various operations."""
        # Create, add, rename, delete
        manager1 = LoopCategoriesManager(temp_xml_file)
        manager1.add_category("Metal")
        manager1.add_category("Punk")
        manager1.rename_category("Metal", "Heavy Metal")
        manager1.delete_category("Punk")

        # Load and verify
        manager2 = LoopCategoriesManager(temp_xml_file)
        names = manager2.get_category_names()
        assert "Heavy Metal" in names
        assert "Punk" not in names
        assert "Metal" not in names

    def test_xml_file_created(self, temp_xml_file):
        """Test that XML file is created after operations."""
        manager = LoopCategoriesManager(temp_xml_file)
        manager.add_category("Dubstep")
        
        assert temp_xml_file.exists()
        content = temp_xml_file.read_text()
        assert "loop_categories" in content
        assert "Dubstep" in content
