from abc import ABC, abstractmethod


class BaseOutput(ABC):
    """Abstract base class for all output backends."""

    @abstractmethod
    def send_note_on(self, note: int, velocity: int, channel: int = 1) -> None:
        """Send a MIDI Note On message."""
        ...

    @abstractmethod
    def send_note_off(self, note: int, channel: int = 1) -> None:
        """Send a MIDI Note Off message."""
        ...

    def send_control_change(self, cc: int, value: int, channel: int = 1) -> None:
        """Send a MIDI Control Change message (optional)."""

    def close(self) -> None:
        """Release any resources held by this output."""
