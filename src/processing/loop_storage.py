"""Loop storage manager — save, load, and manage keyboard/drum loops."""

import json
from pathlib import Path
from typing import Optional
from datetime import datetime
from loguru import logger


class LoopData:
    """Represents a saved loop with metadata."""
    
    def __init__(
        self,
        name: str,
        category: str,
        mode: str,  # "keyboard" or "drum"
        events: dict,  # {step: [notes], ...}
        loop_metadata: dict,  # {total_steps, steps_per_beat, ...}
        timestamp: Optional[str] = None,
        loop_id: Optional[str] = None,
    ):
        self.name = name
        self.category = category
        self.mode = mode
        self.events = events
        self.loop_metadata = loop_metadata
        self.timestamp = timestamp or datetime.now().isoformat()
        self.loop_id = loop_id or self._generate_id()
    
    def _generate_id(self) -> str:
        """Generate a unique ID for this loop."""
        import hashlib
        content = f"{self.name}{self.timestamp}{self.mode}"
        return hashlib.md5(content.encode()).hexdigest()[:16]
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "loop_id": self.loop_id,
            "name": self.name,
            "category": self.category,
            "mode": self.mode,
            "events": self.events,
            "loop_metadata": self.loop_metadata,
            "timestamp": self.timestamp,
        }
    
    @staticmethod
    def from_dict(data: dict) -> "LoopData":
        """Create from dictionary."""
        return LoopData(
            name=data["name"],
            category=data["category"],
            mode=data["mode"],
            events=data["events"],
            loop_metadata=data["loop_metadata"],
            timestamp=data.get("timestamp"),
            loop_id=data.get("loop_id"),
        )
    
    def __repr__(self):
        return (
            f"LoopData(name={self.name!r}, category={self.category!r}, "
            f"mode={self.mode!r}, id={self.loop_id[:8]}...)"
        )


class LoopStorageManager:
    """Manages saving, loading, and deleting loops with persistence to JSON."""
    
    def __init__(self, json_path: Optional[Path] = None):
        """
        Initialize the loop storage manager.
        
        Args:
            json_path: Path to the JSON file for persistence.
                      If None, uses default location in user's data directory.
        """
        if json_path is None:
            data_dir = Path.home() / ".voice-to-midi" / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            json_path = data_dir / "saved_loops.json"
        
        self.json_path = json_path
        self.loops: dict[str, LoopData] = {}  # loop_id -> LoopData
        
        if self.json_path.exists():
            self._load_from_json()
        else:
            logger.info(f"Creating new loop storage at {self.json_path}")
    
    def save_loop(
        self,
        name: str,
        category: str,
        mode: str,
        events: dict,
        loop_metadata: dict,
    ) -> LoopData:
        """
        Save a new loop.
        
        Args:
            name: Name of the loop
            category: Category from loop_categories
            mode: "keyboard" or "drum"
            events: Loop events dict {step: [notes], ...}
            loop_metadata: Loop structure data {total_steps, steps_per_beat, ...}
        
        Returns:
            The saved LoopData object
        """
        loop = LoopData(
            name=name,
            category=category,
            mode=mode,
            events=events,
            loop_metadata=loop_metadata,
        )
        
        self.loops[loop.loop_id] = loop
        self._save_to_json()
        logger.info(f"Saved loop: {loop}")
        return loop
    
    def load_loop(self, loop_id: str) -> Optional[LoopData]:
        """
        Load a loop by ID.
        
        Args:
            loop_id: The loop ID
        
        Returns:
            LoopData if found, None otherwise
        """
        return self.loops.get(loop_id)
    
    def get_loop_by_name(self, name: str) -> Optional[LoopData]:
        """Get a loop by name (returns first match)."""
        for loop in self.loops.values():
            if loop.name == name:
                return loop
        return None
    
    def delete_loop(self, loop_id: str) -> bool:
        """
        Delete a loop by ID.
        
        Args:
            loop_id: The loop ID
        
        Returns:
            True if deleted, False if not found
        """
        if loop_id in self.loops:
            del self.loops[loop_id]
            self._save_to_json()
            logger.info(f"Deleted loop: {loop_id}")
            return True
        
        logger.warning(f"Loop not found: {loop_id}")
        return False
    
    def get_loops_by_category(self, category: str) -> list[LoopData]:
        """Get all loops in a category."""
        return [l for l in self.loops.values() if l.category == category]
    
    def get_loops_by_mode(self, mode: str) -> list[LoopData]:
        """Get all loops of a specific mode (keyboard or drum)."""
        return [l for l in self.loops.values() if l.mode == mode]
    
    def get_all_loops(self) -> list[LoopData]:
        """Get all saved loops."""
        return list(self.loops.values())
    
    def get_loop_count(self) -> int:
        """Get total number of saved loops."""
        return len(self.loops)
    
    def rename_loop(self, loop_id: str, new_name: str) -> bool:
        """
        Rename a loop.
        
        Args:
            loop_id: The loop ID
            new_name: New name for the loop
        
        Returns:
            True if renamed, False if not found
        """
        if loop_id in self.loops:
            self.loops[loop_id].name = new_name
            self._save_to_json()
            logger.info(f"Renamed loop {loop_id}: {new_name}")
            return True
        
        return False
    
    def reassign_category(self, loop_id: str, new_category: str) -> bool:
        """
        Change a loop's category.
        
        Args:
            loop_id: The loop ID
            new_category: New category for the loop
        
        Returns:
            True if changed, False if not found
        """
        if loop_id in self.loops:
            self.loops[loop_id].category = new_category
            self._save_to_json()
            logger.info(f"Reassigned loop {loop_id} to category: {new_category}")
            return True
        
        return False
    
    def _save_to_json(self) -> None:
        """Save all loops to JSON file."""
        data = {
            "version": "1.0",
            "loops": [loop.to_dict() for loop in self.loops.values()],
        }
        
        self.json_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        logger.debug(f"Saved {len(self.loops)} loops to {self.json_path}")
    
    def _load_from_json(self) -> None:
        """Load loops from JSON file."""
        try:
            with open(self.json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            loops_data = data.get("loops", [])
            self.loops = {}
            
            for loop_dict in loops_data:
                loop = LoopData.from_dict(loop_dict)
                self.loops[loop.loop_id] = loop
            
            logger.info(f"Loaded {len(self.loops)} loops from {self.json_path}")
        except Exception as e:
            logger.error(f"Failed to load loops from {self.json_path}: {e}")
            self.loops = {}
