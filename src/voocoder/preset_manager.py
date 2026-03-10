"""
preset_manager.py — Save and load voocoder presets as XML files.

XML schema example
------------------
<?xml version='1.0' encoding='utf-8'?>
<voocoder_preset name="My Preset" version="1">
  <!-- Engine -->
  <carrier type="sawtooth" pitch_hz="130.0" />
  <bands count="16" />
  <formant shift="1.0" />
  <pitch_shift semitones="0.0" />
  <envelope smooth_hz="30.0" />
  <!-- Effects chain -->
  <reverb enabled="false" mix="0.3" decay="0.5" />
  <chorus enabled="false" depth_ms="5.0" rate_hz="1.0" />
  <distortion enabled="false" drive="0.5" />
  <gain db="0.0" />
</voocoder_preset>
"""

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

# Default preset directory (relative to CWD = project root)
PRESET_DIR = Path("config/presets/voocoder_presets")

_PRESET_VERSION = "1"

# ---------------------------------------------------------------------------
# Dataclass — mirrors VoocoderSettings + EffectsChain
# ---------------------------------------------------------------------------


@dataclass
class VoocoderPreset:
    # Identity
    name: str = "Unnamed"

    # ── Engine ───────────────────────────────────────────────────────
    enabled: bool = False
    carrier: str = "sawtooth"
    num_bands: int = 16
    carrier_pitch_hz: float = 130.0
    formant_shift: float = 1.0
    pitch_shift_semitones: float = 0.0
    envelope_smooth_hz: float = 30.0

    # ── Effects chain ─────────────────────────────────────────────────
    reverb_enabled: bool = False
    reverb_mix: float = 0.3
    reverb_decay: float = 0.5

    chorus_enabled: bool = False
    chorus_depth_ms: float = 5.0
    chorus_rate_hz: float = 1.0

    distortion_enabled: bool = False
    distortion_drive: float = 0.5

    gain_db: float = 0.0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _bs(val: bool) -> str:
    return "true" if val else "false"


def _pb(s: str) -> bool:
    return s.strip().lower() in ("true", "1", "yes")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def save_preset(preset: VoocoderPreset, path: Path) -> None:
    """Serialise *preset* to an XML file at *path*."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    root = ET.Element("voocoder_preset",
                      name=preset.name,
                      version=_PRESET_VERSION)

    ET.SubElement(root, "carrier",
                  type=preset.carrier,
                  pitch_hz=str(preset.carrier_pitch_hz))
    ET.SubElement(root, "bands",
                  count=str(preset.num_bands))
    ET.SubElement(root, "formant",
                  shift=str(preset.formant_shift))
    ET.SubElement(root, "pitch_shift",
                  semitones=str(preset.pitch_shift_semitones))
    ET.SubElement(root, "envelope",
                  smooth_hz=str(preset.envelope_smooth_hz))
    ET.SubElement(root, "reverb",
                  enabled=_bs(preset.reverb_enabled),
                  mix=str(preset.reverb_mix),
                  decay=str(preset.reverb_decay))
    ET.SubElement(root, "chorus",
                  enabled=_bs(preset.chorus_enabled),
                  depth_ms=str(preset.chorus_depth_ms),
                  rate_hz=str(preset.chorus_rate_hz))
    ET.SubElement(root, "distortion",
                  enabled=_bs(preset.distortion_enabled),
                  drive=str(preset.distortion_drive))
    ET.SubElement(root, "gain",
                  db=str(preset.gain_db))

    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(str(path), encoding="unicode", xml_declaration=True)


def load_preset(path: Path) -> VoocoderPreset:
    """Parse an XML file and return a :class:`VoocoderPreset`."""
    path = Path(path)
    tree = ET.parse(str(path))
    root = tree.getroot()

    p = VoocoderPreset()
    p.name = root.get("name", path.stem)

    def _get(tag: str, attr: str, default):
        elem = root.find(tag)
        if elem is None:
            return default
        raw = elem.get(attr, str(default))
        return type(default)(raw) if not isinstance(default, bool) else _pb(raw)

    p.carrier = root.find("carrier").get("type", "sawtooth") if root.find("carrier") is not None else "sawtooth"
    p.carrier_pitch_hz = _get("carrier", "pitch_hz", 130.0)
    p.num_bands         = _get("bands",   "count",    16)
    p.formant_shift     = _get("formant", "shift",    1.0)
    p.pitch_shift_semitones = _get("pitch_shift", "semitones", 0.0)
    p.envelope_smooth_hz    = _get("envelope",    "smooth_hz", 30.0)

    p.reverb_enabled = _get("reverb", "enabled", False)
    p.reverb_mix     = _get("reverb", "mix",     0.3)
    p.reverb_decay   = _get("reverb", "decay",   0.5)

    p.chorus_enabled   = _get("chorus", "enabled",  False)
    p.chorus_depth_ms  = _get("chorus", "depth_ms", 5.0)
    p.chorus_rate_hz   = _get("chorus", "rate_hz",  1.0)

    p.distortion_enabled = _get("distortion", "enabled", False)
    p.distortion_drive   = _get("distortion", "drive",   0.5)

    p.gain_db = _get("gain", "db", 0.0)

    return p


def list_presets(directory: Path = PRESET_DIR) -> list[Path]:
    """Return all ``*.xml`` preset files in *directory*, sorted alphabetically."""
    directory = Path(directory)
    if not directory.exists():
        return []
    return sorted(directory.glob("*.xml"))
