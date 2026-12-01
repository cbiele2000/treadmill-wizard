from unittest.mock import Mock
from goal_notification import DailyGoalNotification


class Settings:
    def __init__(self): self.values = {}
    def value(self, key, default): return self.values.get(key, default)
    def setValue(self, key, value): self.values[key] = value
    def sync(self): pass


def test_crossing_once_and_restart():
    settings, play = Settings(), Mock()
    notice = DailyGoalNotification(settings, play)
    for steps in (1900, 1999, 2001, 2010, 0, 2100):
        notice.observe('2026-10-17', steps, 2000)
    play.assert_called_once()
    restarted = DailyGoalNotification(settings, play)
    restarted.observe('2026-10-17', 2200, 2000)
    play.assert_called_once()
    restarted.observe('2026-10-18', 0, 2000)
    restarted.observe('2026-10-18', 2000, 2000)
    assert play.call_count == 2


def test_loaded_history_and_goal_changes_are_silent():
    play = Mock()
    notice = DailyGoalNotification(Settings(), play)
    notice.observe('2026-10-17', 3000, 2000)
    notice.observe('2026-10-17', 3100, 2000)
    notice.observe('2026-10-17', 3100, 1000)
    play.assert_not_called()
