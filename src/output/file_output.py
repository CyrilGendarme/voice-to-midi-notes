from pathlib import Path
import mido
from loguru import logger
from .base_output import BaseOutput


class MidiFileOutput(BaseOutput):
    """
    Records MIDI events to a Standard MIDI File (.mid).

    Usage
    -----
    1. Create the output: ``out = MidiFileOutput("session.mid")``
    2. Feed it note on/off calls during a session.
    3. Call ``save()`` (or ``close()``) to write the file.
    """

    TICKS_PER_BEAT = 480
    DEFAULT_TEMPO = 500_000  # µs/beat = 120 BPM

    def __init__(self, file_path: str = "output.mid", tempo_bpm: float = 120.0):
        self.file_path = Path(file_path)
        self.tempo = int(60_000_000 / tempo_bpm)
        self._mid = mido.MidiFile(ticks_per_beat=self.TICKS_PER_BEAT)
        self._track = mido.MidiTrack()
        self._mid.tracks.append(self._track)
        self._track.append(mido.MetaMessage("set_tempo", tempo=self.tempo, time=0))
        self._last_tick: int = 0
        self._ticks_per_second = self.TICKS_PER_BEAT * (1_000_000 / self.tempo)
        import time
        self._session_start = time.perf_counter()

    # ------------------------------------------------------------------

    def _elapsed_ticks(self) -> int:
        import time
        elapsed_s = time.perf_counter() - self._session_start
        return int(elapsed_s * self._ticks_per_second)

    def _delta(self) -> int:
        now = self._elapsed_ticks()
        delta = max(0, now - self._last_tick)
        self._last_tick = now
        return delta

    # ------------------------------------------------------------------

    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        self._track.append(
            mido.Message("note_on", channel=channel - 1, note=int(note),
                         velocity=int(velocity), time=self._delta())
        )

    def send_note_off(self, note: int, channel: int = 1) -> None:
        self._track.append(
            mido.Message("note_off", channel=channel - 1, note=int(note),
                         velocity=0, time=self._delta())
        )

    def send_control_change(self, cc: int, value: int, channel: int = 1) -> None:
        self._track.append(
            mido.Message("control_change", channel=channel - 1,
                         control=int(cc), value=int(value), time=self._delta())
        )

    def save(self) -> Path:
        self._mid.save(str(self.file_path))
        logger.info(f"MIDI file saved: {self.file_path}")
        return self.file_path

    def close(self) -> None:
        self.save()
