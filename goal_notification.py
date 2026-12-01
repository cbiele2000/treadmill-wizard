"""One daily celebration, triggered by new progress rather than loading history."""
class DailyGoalNotification:
    def __init__(self, settings, play):
        self.settings = settings
        self.play = play
        self.previous = None

    def observe(self, day, steps, goal):
        current = (day, steps, goal)
        previous = self.previous
        self.previous = current
        if previous is None or previous[2] != goal:
            return
        before = previous[1] if previous[0] == day else 0
        if before < goal <= steps and self.settings.value('daily_goal_sound_date', '') != day:
            self.settings.setValue('daily_goal_sound_date', day)
            self.settings.sync()
            self.play()
