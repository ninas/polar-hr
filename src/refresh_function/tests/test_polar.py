import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

from src.refresh_function.polar import ProcessData

START = datetime(2026, 12, 1, 10, tzinfo=timezone.utc)
DAY = 24 * 60


class TestMapData(unittest.TestCase):
    """All times are in minutes after START"""

    def _map(self, workouts, sources, last_saved=-1):
        """
        workouts: {name: (start, end)}
        sources: {name: created}
        Returns {workout name: source name}
        """
        process = ProcessData(MagicMock())
        process.get_last_saved_workout_date = MagicMock(
            return_value=self._time(last_saved)
        )

        source_models = []
        for name, created in sources.items():
            source = MagicMock(created=self._time(created))
            source.name = name
            source_models.append(source)
        process.get_sources = MagicMock(return_value=source_models)

        data = []
        for name, (start, end) in workouts.items():
            workout = MagicMock(start_time=self._time(start), end_time=self._time(end))
            workout.name = name
            data.append(workout)

        result = {}
        for workout in process.map_data(data):
            workout.add_source.assert_called_once()
            result[workout.name] = workout.add_source.call_args.args[0].name
        return result

    def _time(self, minutes):
        return START + timedelta(minutes=minutes)

    def _daily_workouts(self, days):
        return {f"w{d}": (d * DAY, d * DAY + 30) for d in days}

    def _daily_sources(self, days):
        return {f"s{d}": d * DAY + 31 for d in days}

    def test_matches_every_workout(self):
        self.assertEqual(
            self._map(self._daily_workouts(range(5)), self._daily_sources(range(5))),
            {"w0": "s0", "w1": "s1", "w2": "s2", "w3": "s3", "w4": "s4"},
        )

    def test_skips_saved_workouts(self):
        self.assertEqual(
            self._map(
                self._daily_workouts(range(4)),
                self._daily_sources(range(4)),
                last_saved=DAY,
            ),
            {"w2": "s2", "w3": "s3"},
        )

    def test_skips_workouts_without_a_source(self):
        self.assertEqual(
            self._map(self._daily_workouts(range(5)), self._daily_sources([0, 2, 4])),
            {"w0": "s0", "w2": "s2", "w4": "s4"},
        )

    def test_skips_sources_without_a_workout(self):
        self.assertEqual(
            self._map(self._daily_workouts([1, 3, 4]), self._daily_sources(range(5))),
            {"w1": "s1", "w3": "s3", "w4": "s4"},
        )

    def test_uses_latest_source(self):
        self.assertEqual(
            self._map(
                self._daily_workouts([0, 1]),
                {"first": 31, "second": 32, "latest": 34, "s1": DAY + 31},
            ),
            {"w0": "latest", "w1": "s1"},
        )

    def test_ignores_sources_over_five_minutes_away(self):
        self.assertEqual(
            self._map(self._daily_workouts([0]), {"in time": 31, "too late": 36}),
            {"w0": "in time"},
        )

    def test_ignores_sources_from_the_next_workout(self):
        # "s1" is also within five minutes of the end of w0
        self.assertEqual(
            self._map({"w0": (0, 30), "w1": (32, 33)}, {"s0": 31, "s1": 34}),
            {"w0": "s0", "w1": "s1"},
        )


if __name__ == "__main__":
    unittest.main()
