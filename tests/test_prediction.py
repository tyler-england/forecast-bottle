import unittest
from datetime import datetime
from unittest.mock import patch

from forecast_bottle.Modules import prediction


class FeedTimeTests(unittest.TestCase):
    def setUp(self):
        # Keep yearless entries in the parser's 30-day window.
        clock = patch.object(prediction, "datetime", wraps=datetime)
        clock.start().today.return_value = datetime(2021, 2, 18, 22, 45)
        self.addCleanup(clock.stop)
        guidelines = patch.object(prediction, "load_age_guidelines", return_value=None)
        guidelines.start()
        self.addCleanup(guidelines.stop)

    def test_feed_log_with_redundant_pm(self):
        lines = [
            f"Feb 18 - 22:{minute} pm, 30 mL"
            for minute in (15, 20, 25, 30)
        ]
        feeds = prediction.parse_feed_log(lines)
        self.assertEqual(feeds["Time"].tolist(), [
            "22:15:00", "22:20:00", "22:25:00", "22:30:00",
        ])
        self.assertEqual(feeds["mLs"].tolist(), [30] * 4)
        with self.assertRaisesRegex(ValueError, "previous day"):
            prediction.get_time_qty_summary(lines)

    def test_equivalent_clocks_produce_the_same_prediction(self):
        history = [
            "Feb 17 - 10:30 pm, 30 mL",
            "Feb 17 - 11:45 pm, 30 mL",
        ]
        expected = prediction.get_time_qty_summary(history + ["Feb 18 - 10:30 pm, 30 mL"])
        for time in ("22:30", "22:30 pm"):
            with self.subTest(time=time):
                actual = prediction.get_time_qty_summary(history + [f"Feb 18 - {time}, 30 mL"])
                self.assertEqual(actual, expected)

    def test_mixed_clock_formats(self):
        feeds = prediction.parse_feed_log([
            f"Feb 18 - {time}, 30 mL"
            for time in ("12:15 am", "00:20AM", "12:00pm", "3:05 PM", "21:30", "23:59PM")
        ])
        self.assertEqual(feeds["Time"].tolist(), [
            "00:15:00", "00:20:00", "12:00:00", "15:05:00", "21:30:00", "23:59:00",
        ])

    def test_invalid_times_do_not_produce_a_prediction(self):
        lines = [
            f"Feb 18 - {time}, 30 mL"
            for time in ("22:15 am", "00:30 pm", "24:00", "23:60 pm")
        ]
        self.assertTrue(prediction.parse_feed_log(lines).empty)
        with self.assertRaisesRegex(ValueError, "No valid feed entries"):
            prediction.get_time_qty_summary(lines)
