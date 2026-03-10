from pydantic import BaseModel, Field
from typing import Literal
from pathlib import Path


class AudioSettings(BaseModel):
    sample_rate: int = 44100
    buffer_size: int = 512
    channels: int = 1


class MidiSettings(BaseModel):
    channel: int = 1
    velocity_default: int = 100
    pitch_bend_range: int = 2  # semitones


class DrumMappingSettings(BaseModel):
    """MIDI note numbers for General MIDI drum map."""
    kick: int = 36
    snare: int = 38
    hihat_closed: int = 42
    crash: int = 49
    hihat_open: int = 46

    # Frequency thresholds (Hz) — overridden by voice calibration profiles
    kick_max_freq: float = 200.0
    snare_min_freq: float = 200.0
    snare_max_freq: float = 800.0
    hihat_min_freq: float = 800.0
    short_sound_max_ms: float = 150.0  # below = hihat, above = crash


class DrumSequencerSettings(BaseModel):
    """Quantization grid, loop structure, and metronome settings for drum mode."""
    bpm: float = 120.0
    steps_per_beat: int = Field(default=4, ge=1, le=64)  # subdivision per beat
    beats_per_measure: int = 4         # e.g. 4 for 4/4 time
    measures_per_loop: int = 2
    metronome_enabled: bool = False
    metronome_volume: float = 0.5      # 0.0 – 1.0 linear amplitude scale
    metronome_beats_only: bool = True  # True = click on beats; False = every step


class VoocoderSettings(BaseModel):
    # ── Engine ────────────────────────────────────────────────────────
    enabled: bool = False
    carrier: Literal["sawtooth", "square", "noise", "sine"] = "sawtooth"
    num_bands: int = 16
    carrier_pitch_hz: float = 130.0
    formant_shift: float = 1.0
    pitch_shift_semitones: float = 0.0
    envelope_smooth_hz: float = 30.0    # envelope follower LPF cutoff

    # ── Effects chain ─────────────────────────────────────────────────
    reverb_enabled: bool = False
    reverb_mix: float = 0.3          # 0–1 dry/wet
    reverb_decay: float = 0.5        # seconds

    chorus_enabled: bool = False
    chorus_depth_ms: float = 5.0
    chorus_rate_hz: float = 1.0

    distortion_enabled: bool = False
    distortion_drive: float = 0.5    # 0–1

    gain_db: float = 0.0


class KeyboardSettings(BaseModel):
    """Keyboard mode specific settings."""

    capture_mode: Literal["multi_notes", "single_note", "chord"] = "single_note"
    chord_voicing: Literal["triad", "power", "seventh"] = "triad"  # chord type
    tonality: Literal["major", "minor", "pentatonic"] = "major"  # scale type


class AppSettings(BaseModel):
    audio: AudioSettings = AudioSettings()
    midi: MidiSettings = MidiSettings()
    drum_mapping: DrumMappingSettings = DrumMappingSettings()
    drum_sequencer: DrumSequencerSettings = DrumSequencerSettings()
    voocoder: VoocoderSettings = VoocoderSettings()
    keyboard: KeyboardSettings = KeyboardSettings()
    mode: Literal["keyboard", "drum"] = "keyboard"
    input_type: Literal["mic", "file", "software"] = "mic"
    output_type: Literal["midi_live", "midi_file", "audio", "speakers_only"] = (
        "midi_live"
    )
    profiles_dir: Path = Path("config/presets/drum_profiles")
