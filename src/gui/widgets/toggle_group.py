"""Exclusive group of checkable buttons where none may be checked (kit candidate)."""

from __future__ import annotations

from typing import Hashable

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QAbstractButton, QButtonGroup


class ExclusiveToggleGroup(QObject):
    """At most one checked button; clicking the checked one unchecks it.

    A plain exclusive QButtonGroup cannot return to "nothing checked", which
    mode toggles (draw / erase / displace) need. The kit styles the buttons'
    ``:checked`` state. Signal: ``current_changed(key or None)``.
    """

    current_changed = pyqtSignal(object)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._group = QButtonGroup(self)
        self._group.setExclusive(False)
        self._keys: dict[QAbstractButton, Hashable] = {}
        self._group.buttonToggled.connect(self._on_toggled)

    def add(self, key: Hashable, button: QAbstractButton) -> QAbstractButton:
        button.setCheckable(True)
        self._keys[button] = key
        self._group.addButton(button)
        return button

    def button(self, key: Hashable) -> QAbstractButton | None:
        return next((b for b, k in self._keys.items() if k == key), None)

    def current(self) -> Hashable | None:
        return next((k for b, k in self._keys.items() if b.isChecked()), None)

    def set_current(self, key: Hashable | None) -> None:
        """Check the button for `key` (None unchecks all); emits current_changed."""
        target = self.button(key) if key is not None else None
        if target is not None:
            target.setChecked(True)
        else:
            for b in self._keys:
                b.setChecked(False)

    def _on_toggled(self, button: QAbstractButton, checked: bool) -> None:
        if checked:
            for other in self._keys:
                if other is not button and other.isChecked():
                    other.blockSignals(True)
                    other.setChecked(False)
                    other.blockSignals(False)
            self.current_changed.emit(self._keys[button])
        elif self.current() is None:
            self.current_changed.emit(None)
