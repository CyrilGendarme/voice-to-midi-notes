import json
import numpy as np
from pathlib import Path
from loguru import logger
from dataclasses import dataclass, asdict, field


@dataclass
class DrumVoiceProfile:
    """Stores frequency ranges calibrated from a specific user's voice."""
    name: str
    kick_freq_range: tuple[float, float] = (60.0, 220.0)
    snare_freq_range: tuple[float, float] = (220.0, 800.0)
    hihat_freq_min: float = 800.0
    short_sound_max_ms: float = 150.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["kick_freq_range"] = list(d["kick_freq_range"])
        d["snare_freq_range"] = list(d["snare_freq_range"])
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "DrumVoiceProfile":
        data["kick_freq_range"] = tuple(data["kick_freq_range"])
        data["snare_freq_range"] = tuple(data["snare_freq_range"])
        return cls(**data)


class VoiceCalibrator:
    """
    Guides the user through a voice-test session to build a DrumVoiceProfile.

    Usage flow:
    1. Ask the user to pronounce each drum sound (kick, snare, hihat, crash).
    2. Call ``add_sample(element, frequency)`` for each detected frequency.
    3. Call ``compute_profile(name)`` when enough samples are collected.
    4. Optionally ``save_profile(profile)`` to persist it.
    """

    DRUM_ELEMENTS = ["kick", "snare", "hihat", "crash"]
    MIN_SAMPLES = 3

    def __init__(self, profiles_dir: Path):
        self.profiles_dir = Path(profiles_dir)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self._samples: dict[str, list[float]] = {e: [] for e in self.DRUM_ELEMENTS}

    # ------------------------------------------------------------------
    # Sample collection
    # ------------------------------------------------------------------

    def add_sample(self, element: str, frequency: float) -> None:
        """Record a detected frequency for *element* during calibration."""
        if element not in self._samples:
            raise ValueError(f"Unknown element '{element}'. Must be one of {self.DRUM_ELEMENTS}.")
        self._samples[element].append(frequency)
        logger.debug(f"Calibration sample [{element}]: {frequency:.1f} Hz  (n={len(self._samples[element])})")

    def sample_count(self, element: str) -> int:
        return len(self._samples.get(element, []))

    def is_ready(self) -> bool:
        """Return True when all elements have at least MIN_SAMPLES samples."""
        return all(len(self._samples[e]) >= self.MIN_SAMPLES for e in self.DRUM_ELEMENTS)

    def reset(self) -> None:
        self._samples = {e: [] for e in self.DRUM_ELEMENTS}
        logger.info("Calibration session reset.")

    # ------------------------------------------------------------------
    # Profile computation
    # ------------------------------------------------------------------

    def compute_profile(self, profile_name: str) -> DrumVoiceProfile:
        """Derive a DrumVoiceProfile from the collected samples."""

        def stats(element: str) -> tuple[float, float]:
            samples = self._samples.get(element, [])
            if not samples:
                return 0.0, 0.0
            arr = np.array(samples)
            return float(np.mean(arr)), float(np.std(arr))

        kick_mean, kick_std = stats("kick")
        snare_mean, snare_std = stats("snare")
        hihat_mean, _ = stats("hihat")

        margin = 1.5  # generous band = mean ± 1.5×std (min 50 Hz half-width)

        def build_range(mean: float, std: float) -> tuple[float, float]:
            half = max(std * margin, 50.0)
            return (max(20.0, mean - half), mean + half)

        profile = DrumVoiceProfile(
            name=profile_name,
            kick_freq_range=build_range(kick_mean, kick_std),
            snare_freq_range=build_range(snare_mean, snare_std),
            hihat_freq_min=max(20.0, hihat_mean * 0.7),
            short_sound_max_ms=150.0,
        )
        logger.info(f"Profile computed: {profile}")
        return profile

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save_profile(self, profile: DrumVoiceProfile) -> Path:
        path = self.profiles_dir / f"{profile.name}.json"
        with open(path, "w") as f:
            json.dump(profile.to_dict(), f, indent=2)
        logger.info(f"Profile saved: {path}")
        return path

    def load_profile(self, name: str) -> DrumVoiceProfile:
        path = self.profiles_dir / f"{name}.json"
        if not path.exists():
            logger.warning(f"Profile '{name}' not found; using defaults.")
            return DrumVoiceProfile(name=name)
        with open(path) as f:
            return DrumVoiceProfile.from_dict(json.load(f))

    def list_profiles(self) -> list[str]:
        return [p.stem for p in sorted(self.profiles_dir.glob("*.json"))]
