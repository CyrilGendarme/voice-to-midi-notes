"""
drum_sequencer.py — Real-time step-quantizer + metronome for drum mode.

Overview
--------
                   ┌──────────────────────────────────────────────────┐
  audio thread     │ DrumMode.process()                               │
  detects hit  ──► │  sequencer.register_hit(note, vel, ch)           │
                   │   → quantizes to nearest grid step               │
                   │   → stores in _pending dict keyed by abs_step #  │
                   └──────────────────────────────────────────────────┘
                   ┌──────────────────────────────────────────────────┐
  clock thread     │ _clock_loop()                                    │
  (daemon)         │  • advances step_index at precisely BPM rate     │
                   │  • pops and fires pending MIDI hits for each step │
                   │  • fires metronome audio click on beats/steps     │
                   └──────────────────────────────────────────────────┘

Quantization
------------
  beat_dur  = 60.0 / bpm                       (seconds)
  step_dur  = beat_dur / steps_per_beat
  loop_dur  = step_dur * steps_per_beat * beats_per_measure * measures_per_loop

  On incoming hit at wall-clock time ``now``:
    elapsed      = now − loop_start
    abs_step_now = elapsed / step_dur          (float)
    nearest      = round(abs_step_now)
    if nearest ≤ current_abs_step:             # guard: step already past
        nearest = current_abs_step + 1
    _pending[nearest].append(hit)

  The clock fires every step; _pending[step_index] gets popped & sent.

Thread safety
-------------
  ``_pending`` is protected by ``_lock``.
  ``current_abs_step`` and position properties are plain int attributes —
  CPython's GIL makes single-attribute integer reads/writes effectively atomic.
"""

from __future__ import annotations

import time
import threading
import numpy as np
from typing import Callable, TYPE_CHECKING
from loguru import logger

if TYPE_CHECKING:
    from config.settings import DrumSequencerSettings
    from src.output.base_output import BaseOutput


# ---------------------------------------------------------------------------
# DrumSequencer
# ---------------------------------------------------------------------------

class DrumSequencer:
    """
    Quantizing step-sequencer + metronome.

    Parameters
    ----------
    settings : DrumSequencerSettings
        Live reference — the clock thread re-reads ``settings.bpm`` etc. each
        iteration so GUI spin-box changes take effect immediately.
    sample_rate : int
        Audio sample rate used only for metronome click generation.
    on_step : Callable[[int, int, int, int], None] | None
        Optional callback called *from the clock thread* on every step with:
        ``(step_in_loop, beat_in_measure, measure_in_loop, total_steps)``.
        Keep it minimal; use a flag + Qt timer for GUI updates instead.
    """

    def __init__(
        self,
        settings: "DrumSequencerSettings",
        sample_rate: int = 44100,
        on_step: Callable[[int, int, int, int], None] | None = None,
    ) -> None:
        self._settings = settings
        self._sample_rate = sample_rate
        self.on_step = on_step

        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

        # Pending hits: abs_step_index → [(note, velocity, channel), ...]
        self._pending: dict[int, list[tuple[int, int, int]]] = {}
        # Captured loop events: step_in_loop → [midi_note, ...]
        self._captured_loop: dict[int, list[int]] = {}

        self._midi_output: "BaseOutput | None" = None
        self._audio_write: Callable[[np.ndarray], None] | None = None

        # BPM-change reset flag
        self._reset_requested = False

        # Public readonly state (safe in CPython due to GIL)
        self.current_abs_step: int = 0
        self.current_step_in_loop: int = 0
        self.current_beat_in_measure: int = 0
        self.current_measure_in_loop: int = 0

        # Tap-tempo state
        self._tap_times: list[float] = []

        # Wall-clock reference for quantization (set on start)
        self._loop_start: float = 0.0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(
        self,
        midi_output: "BaseOutput",
        audio_write: Callable[[np.ndarray], None] | None = None,
    ) -> None:
        """Start the clock thread.

        Parameters
        ----------
        midi_output :
            MIDI backend used to send quantized drum hits.
        audio_write :
            Function that accepts a ``float32`` numpy array and plays it back
            (e.g. ``AudioOutput.write``).  Used by the metronome click.
        """
        if self._running:
            return
        self._midi_output = midi_output
        self._audio_write = audio_write
        self._running = True
        self._thread = threading.Thread(
            target=self._clock_loop, daemon=True, name="DrumSequencer-clock"
        )
        self._thread.start()
        logger.info("DrumSequencer started.")

    def stop(self) -> None:
        """Stop the clock thread and discard pending hits.

        Captured loop notes are preserved so they can be restored after restart.
        """
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        with self._lock:
            self._pending.clear()
        self.current_abs_step = 0
        self.current_step_in_loop = 0
        self.current_beat_in_measure = 0
        self.current_measure_in_loop = 0
        logger.info("DrumSequencer stopped.")

    def register_hit(self, midi_note: int, velocity: int, channel: int) -> None:
        """Quantize a drum hit to the nearest grid step and schedule it.

        Called from the *audio processing thread* the moment an onset is
        detected and classified.
        """
        s = self._settings
        step_dur = 60.0 / (s.bpm * s.steps_per_beat)
        now = time.perf_counter()
        elapsed = now - self._loop_start
        nearest = int(elapsed / step_dur + 0.5)  # round to nearest

        # Never schedule to a step already executed or the clock is on
        if nearest <= self.current_abs_step:
            nearest = self.current_abs_step + 1

        total_steps = s.steps_per_beat * s.beats_per_measure * s.measures_per_loop
        step_in_loop = nearest % max(1, total_steps)

        with self._lock:
            self._pending.setdefault(nearest, []).append(
                (midi_note, velocity, channel)
            )
            notes = self._captured_loop.setdefault(step_in_loop, [])
            if midi_note not in notes:
                notes.append(midi_note)
        logger.debug(
            f"[DrumSeq] hit MIDI {midi_note} queued at abs_step={nearest} "
            f"(current={self.current_abs_step}, "
            f"raw_pos={elapsed/step_dur:.3f})"
        )

    def get_loop_snapshot(self) -> dict:
        """Return a thread-safe snapshot of captured events over one loop."""
        s = self._settings
        total_steps = max(
            1, s.steps_per_beat * s.beats_per_measure * s.measures_per_loop
        )
        with self._lock:
            events = {
                int(step): tuple(notes)
                for step, notes in self._captured_loop.items()
                if 0 <= step < total_steps
            }

        return {
            "total_steps": total_steps,
            "steps_per_beat": s.steps_per_beat,
            "beats_per_measure": s.beats_per_measure,
            "measures_per_loop": s.measures_per_loop,
            "current_step": self.current_step_in_loop,
            "events": events,
        }

    def get_captured_notes(self) -> list[tuple[int, int]]:
        """Return all captured notes as (step, note) tuples (thread-safe)."""
        with self._lock:
            result = []
            for step, notes in self._captured_loop.items():
                for note in notes:
                    result.append((step, note))
            return result

    def transpose_captured_loop(self, transposed_notes: list[tuple[int, int]]) -> None:
        """Replace captured loop with transposed notes (thread-safe)."""
        with self._lock:
            self._captured_loop.clear()
            for step, note in transposed_notes:
                self._captured_loop.setdefault(step, []).append(note)

    def request_reset(self) -> None:
        """Re-start the loop from beat 1 (safe to call from any thread)."""
        self._reset_requested = True

    def tap_tempo(self) -> float | None:
        """Record a tap and return the computed BPM if >= 2 taps, else None.

        After 4 taps the oldest is discarded (rolling 4-tap window).
        Auto-clears if the gap between taps exceeds 3 seconds.
        """
        now = time.perf_counter()
        if self._tap_times and (now - self._tap_times[-1]) > 3.0:
            self._tap_times.clear()
        self._tap_times.append(now)
        if len(self._tap_times) > 4:
            self._tap_times = self._tap_times[-4:]
        if len(self._tap_times) < 2:
            return None
        intervals = [
            self._tap_times[i + 1] - self._tap_times[i]
            for i in range(len(self._tap_times) - 1)
        ]
        bpm = 60.0 / (sum(intervals) / len(intervals))
        self._settings.bpm = round(bpm, 1)
        self._reset_requested = True
        return self._settings.bpm

    # ------------------------------------------------------------------
    # Clock loop (daemon thread)
    # ------------------------------------------------------------------

    def _clock_loop(self) -> None:
        self._loop_start = time.perf_counter()
        step_index = 0

        # Pre-snapshot settings (re-read on reset or every step for hot BPM)
        s = self._settings
        step_dur = 60.0 / (s.bpm * s.steps_per_beat)
        total_steps = s.steps_per_beat * s.beats_per_measure * s.measures_per_loop
        next_step_time = self._loop_start

        def _apply_reset() -> None:
            """Restart the transport from step 0 using current settings."""
            nonlocal step_index, next_step_time
            self._reset_requested = False
            with self._lock:
                self._pending.clear()
                self._captured_loop.clear()
            step_index = 0
            self._loop_start = time.perf_counter()
            next_step_time = self._loop_start

        while self._running:
            # ── BPM / structure change? ─────────────────────────────
            if self._reset_requested:
                _apply_reset()

            # Re-read hot settings every step (cheap; pydantic attr reads fine)
            step_dur = 60.0 / (s.bpm * s.steps_per_beat)
            total_steps = s.steps_per_beat * s.beats_per_measure * s.measures_per_loop

            # ── Precision sleep ────────────────────────────────────
            sleep = next_step_time - time.perf_counter()
            if sleep > 0.002:
                time.sleep(sleep * 0.9)
            while time.perf_counter() < next_step_time:
                if self._reset_requested:
                    break
                pass  # busy-spin the last fraction of a ms

            # A reset can arrive while waiting. Apply it before emitting
            # any stale step/metronome tick to avoid click doublets.
            if self._reset_requested:
                _apply_reset()
                continue

            # ── Compute position ───────────────────────────────────
            step_in_loop = step_index % total_steps
            beat_in_measure = (step_in_loop // s.steps_per_beat) % s.beats_per_measure
            measure_in_loop = (
                step_in_loop // (s.steps_per_beat * s.beats_per_measure)
            ) % s.measures_per_loop
            is_beat = (step_in_loop % s.steps_per_beat) == 0

            # Update public state
            self.current_abs_step = step_index
            self.current_step_in_loop = step_in_loop
            self.current_beat_in_measure = beat_in_measure
            self.current_measure_in_loop = measure_in_loop

            # ── Fire pending MIDI hits ─────────────────────────────
            with self._lock:
                hits = self._pending.pop(step_index, [])
            for note, vel, ch in hits:
                if self._midi_output:
                    try:
                        self._midi_output.send_note_on(note, vel, ch)
                        self._midi_output.send_note_off(note, ch)
                    except Exception:
                        pass

            # ── Metronome click ────────────────────────────────────
            if s.metronome_enabled and self._audio_write:
                should_click = is_beat or (not s.metronome_beats_only)
                if should_click:
                    is_downbeat = is_beat and beat_in_measure == 0
                    click = _make_click(
                        self._sample_rate,
                        is_downbeat,
                        s.metronome_volume,
                    )
                    try:
                        self._audio_write(click)
                    except Exception:
                        pass

            # ── User callback ──────────────────────────────────────
            if self.on_step:
                try:
                    self.on_step(
                        step_in_loop,
                        beat_in_measure,
                        measure_in_loop,
                        total_steps,
                    )
                except Exception:
                    pass

            # ── Advance ────────────────────────────────────────────
            step_index += 1
            next_step_time = self._loop_start + step_index * step_dur


# ---------------------------------------------------------------------------
# Metronome click generator
# ---------------------------------------------------------------------------

def _make_click(
    sample_rate: int,
    accent: bool,
    volume: float,
    duration_ms: float = 18.0,
) -> np.ndarray:
    """Generate a short sine-decayed metronome click.

    Downbeat (accent=True): 1200 Hz; normal beat: 900 Hz; sub-step: 600 Hz.
    """
    freq = 1200.0 if accent else 900.0
    n = int(sample_rate * duration_ms / 1000.0)
    t = np.arange(n, dtype=np.float32) / sample_rate
    click = np.sin(2.0 * np.pi * freq * t)
    # Fast exponential decay — sounds like a "click"
    click *= np.exp(-t * 350.0)
    click *= float(volume)
    return click.astype(np.float32)
