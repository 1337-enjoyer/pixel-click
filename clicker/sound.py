# -*- coding: utf-8 -*-
"""Звуковые уведомления программы."""

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:  # pragma: no cover
    HAS_WINSOUND = False


def play_alert():
    """Звуковое уведомление."""
    if not HAS_WINSOUND:
        return
    try:
        winsound.Beep(1000, 120)
        winsound.Beep(1400, 120)
    except Exception:
        try:
            winsound.MessageBeep()
        except Exception:
            pass


class SoundPlayer:
    """Обёртка над звуком с общим выключателем «звуки программы»."""

    def __init__(self, enabled=True):
        self.enabled = bool(enabled)

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)

    def alert(self):
        """Проигрывает звук, если звуки программы включены."""
        if self.enabled:
            play_alert()
