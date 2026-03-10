from PyQt6.QtCore import QObject, QTimer

class LoopPlaybackController(QObject):
    """
    Handles playback of captured loops, including timing, MIDI output, and step tracking.
    Decouples playback logic from the GUI.
    """
    def __init__(self, sequencer, midi_output, settings, on_step=None, parent=None):
        super().__init__(parent)
        self._sequencer = sequencer
        self._midi_output = midi_output
        self._settings = settings
        self._on_step = on_step  # Optional callback for UI updates
        self._timer = QTimer(self)
        self._timer.setInterval(50)  # ms
        self._timer.timeout.connect(self._tick)
        self._active = False
        self._step = 0
        self._total_steps = 16
        self._events = {}
        self._active_notes = {}
        self._tick_count = 0
        self._bpm = 120
        self._steps_per_beat = 4
        self._ms_per_step = 0
        self._ticks_per_step = 1
        self._last_step = -1

    def set_sequencer(self, sequencer):
        self._sequencer = sequencer

    def set_midi_output(self, midi_output):
        self._midi_output = midi_output

    def start(self):
        if not self._midi_output or not self._sequencer:
            return
        snapshot = self._sequencer.get_loop_snapshot()
        if not snapshot or not snapshot.get("events"):
            return
        self._active = True
        self._step = 0
        self._total_steps = snapshot.get("total_steps", 16)
        self._events = snapshot.get("events", {})
        self._active_notes = {}
        self._tick_count = 0
        self._bpm = self._settings.drum_sequencer.bpm
        self._steps_per_beat = self._settings.drum_sequencer.steps_per_beat
        self._ms_per_step = (60000 / self._bpm) / self._steps_per_beat
        self._ticks_per_step = self._ms_per_step / self._timer.interval()
        self._last_step = -1
        self._timer.start()

    def stop(self):
        self._timer.stop()
        self._active = False
        # Send note-offs for all active notes
        if self._midi_output:
            for channel, notes in self._active_notes.items():
                for note in notes:
                    self._midi_output.send_note_off(note, channel)
        self._active_notes = {}

    def _tick(self):
        if not self._active or not self._midi_output:
            self.stop()
            return
        self._tick_count += 1
        current_step = (
            int(self._tick_count / self._ticks_per_step)
            if self._ticks_per_step > 0 else 0
        )
        current_step = current_step % max(1, self._total_steps)
        if current_step == self._last_step:
            return
        self._last_step = current_step
        # Turn off notes from previous step
        for channel, notes in list(self._active_notes.items()):
            for note in list(notes):
                self._midi_output.send_note_off(note, channel)
                notes.discard(note)
        # Turn on notes for current step
        step_key = str(current_step)
        if step_key in self._events:
            for note in self._events[step_key]:
                channel = 1
                if self._settings.mode == "drum":
                    channel = 10
                self._midi_output.send_note_on(note, 100, channel)
                if channel not in self._active_notes:
                    self._active_notes[channel] = set()
                self._active_notes[channel].add(note)
        if self._on_step:
            self._on_step(current_step)

    def is_active(self):
        return self._active
