"""Tests for loop storage manager."""

import pytest
import tempfile
from pathlib import Path
from src.processing.loop_storage import LoopData, LoopStorageManager


class TestLoopData:
    """Tests for the LoopData class."""

    def test_create_loop_data(self):
        """Test creating a loop data object."""
        loop = LoopData(
            name="Test Loop",
            category="Jazz",
            mode="keyboard",
            events={0: [60, 64], 4: [67]},
            loop_metadata={"total_steps": 16, "steps_per_beat": 4},
        )
        assert loop.name == "Test Loop"
        assert loop.category == "Jazz"
        assert loop.mode == "keyboard"
        assert loop.loop_id is not None

    def test_loop_data_to_dict(self):
        """Test converting loop data to dictionary."""
        loop = LoopData(
            name="Test",
            category="Pop",
            mode="drum",
            events={0: [36]},
            loop_metadata={"total_steps": 8},
        )
        data = loop.to_dict()
        assert data["name"] == "Test"
        assert data["category"] == "Pop"
        assert data["mode"] == "drum"
        assert "loop_id" in data
        assert "timestamp" in data

    def test_loop_data_from_dict(self):
        """Test creating loop data from dictionary."""
        original = LoopData(
            name="Song",
            category="Blues",
            mode="keyboard",
            events={1: [60, 63, 67]},
            loop_metadata={"steps": 32},
        )
        data_dict = original.to_dict()
        restored = LoopData.from_dict(data_dict)
        
        assert restored.name == original.name
        assert restored.category == original.category
        assert restored.mode == original.mode
        assert restored.loop_id == original.loop_id


class TestLoopStorageManager:
    """Tests for the LoopStorageManager class."""

    @pytest.fixture
    def temp_json_file(self):
        """Create a temporary JSON file for testing."""
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            temp_path = Path(f.name)
        yield temp_path
        # Cleanup
        if temp_path.exists():
            temp_path.unlink()

    def test_manager_creates_new_storage(self, temp_json_file):
        """Test creating a new storage manager."""
        manager = LoopStorageManager(temp_json_file)
        assert manager.get_loop_count() == 0

    def test_save_and_load_loop(self, temp_json_file):
        """Test saving and loading a loop."""
        manager1 = LoopStorageManager(temp_json_file)
        
        loop = manager1.save_loop(
            name="My Loop",
            category="Ambient",
            mode="keyboard",
            events={0: [60, 64], 8: [67, 71]},
            loop_metadata={"total_steps": 16},
        )
        
        assert manager1.get_loop_count() == 1
        
        # Load in new manager
        manager2 = LoopStorageManager(temp_json_file)
        loaded = manager2.load_loop(loop.loop_id)
        assert loaded is not None
        assert loaded.name == "My Loop"
        assert loaded.category == "Ambient"
        assert loaded.mode == "keyboard"

    def test_get_loop_by_name(self, temp_json_file):
        """Test retrieving a loop by name."""
        manager = LoopStorageManager(temp_json_file)
        manager.save_loop(
            name="Named Loop",
            category="Jazz",
            mode="drum",
            events={},
            loop_metadata={},
        )
        
        found = manager.get_loop_by_name("Named Loop")
        assert found is not None
        assert found.name == "Named Loop"

    def test_delete_loop(self, temp_json_file):
        """Test deleting a loop."""
        manager = LoopStorageManager(temp_json_file)
        loop = manager.save_loop(
            name="Deletable",
            category="Pop",
            mode="keyboard",
            events={},
            loop_metadata={},
        )
        
        assert manager.get_loop_count() == 1
        result = manager.delete_loop(loop.loop_id)
        assert result is True
        assert manager.get_loop_count() == 0

    def test_delete_nonexistent_loop(self, temp_json_file):
        """Test deleting a non-existent loop."""
        manager = LoopStorageManager(temp_json_file)
        result = manager.delete_loop("nonexistent_id")
        assert result is False

    def test_get_loops_by_category(self, temp_json_file):
        """Test filtering loops by category."""
        manager = LoopStorageManager(temp_json_file)
        manager.save_loop("Loop1", "Jazz", "keyboard", {}, {})
        manager.save_loop("Loop2", "Jazz", "drum", {}, {})
        manager.save_loop("Loop3", "Blues", "keyboard", {}, {})
        
        jazz_loops = manager.get_loops_by_category("Jazz")
        assert len(jazz_loops) == 2
        assert all(l.category == "Jazz" for l in jazz_loops)

    def test_get_loops_by_mode(self, temp_json_file):
        """Test filtering loops by mode."""
        manager = LoopStorageManager(temp_json_file)
        manager.save_loop("Loop1", "Pop", "keyboard", {}, {})
        manager.save_loop("Loop2", "Pop", "keyboard", {}, {})
        manager.save_loop("Loop3", "Rock", "drum", {}, {})
        
        keyboard_loops = manager.get_loops_by_mode("keyboard")
        assert len(keyboard_loops) == 2
        assert all(l.mode == "keyboard" for l in keyboard_loops)

    def test_rename_loop(self, temp_json_file):
        """Test renaming a loop."""
        manager = LoopStorageManager(temp_json_file)
        loop = manager.save_loop("Old Name", "Jazz", "keyboard", {}, {})
        
        result = manager.rename_loop(loop.loop_id, "New Name")
        assert result is True
        
        renamed = manager.load_loop(loop.loop_id)
        assert renamed.name == "New Name"

    def test_reassign_category(self, temp_json_file):
        """Test changing a loop's category."""
        manager = LoopStorageManager(temp_json_file)
        loop = manager.save_loop("Song", "Jazz", "keyboard", {}, {})
        
        result = manager.reassign_category(loop.loop_id, "Blues")
        assert result is True
        
        updated = manager.load_loop(loop.loop_id)
        assert updated.category == "Blues"

    def test_persistence_across_instances(self, temp_json_file):
        """Test that loops persist across manager instances."""
        # Save loops in first instance
        manager1 = LoopStorageManager(temp_json_file)
        loop1 = manager1.save_loop("Persistent1", "Ambient", "keyboard", {0: [60]}, {})
        loop2 = manager1.save_loop("Persistent2", "Electronic", "drum", {}, {})

        # Load in second instance
        manager2 = LoopStorageManager(temp_json_file)
        assert manager2.get_loop_count() == 2
        assert manager2.load_loop(loop1.loop_id) is not None
        assert manager2.load_loop(loop2.loop_id) is not None

    def test_get_all_loops(self, temp_json_file):
        """Test retrieving all loops."""
        manager = LoopStorageManager(temp_json_file)
        for i in range(5):
            manager.save_loop(f"Loop{i}", "Pop", "keyboard", {}, {})
        
        all_loops = manager.get_all_loops()
        assert len(all_loops) == 5

    def test_json_file_format(self, temp_json_file):
        """Test that loops are saved in properly formatted JSON."""
        manager = LoopStorageManager(temp_json_file)
        manager.save_loop("Test", "Jazz", "keyboard", {0: [60, 64]}, {})
        
        # Read and verify JSON structure
        with open(temp_json_file, "r") as f:
            import json
            data = json.load(f)
        
        assert "version" in data
        assert "loops" in data
        assert len(data["loops"]) == 1
        assert data["loops"][0]["name"] == "Test"
