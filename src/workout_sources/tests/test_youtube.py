import json
import unittest
from datetime import timedelta
from unittest.mock import MagicMock, Mock, PropertyMock, patch

from googleapiclient.errors import HttpError
from httplib2 import Response
from structlog.tracebacks import ExceptionDictTransformer

from src.utils.test_base import TestBase, TestConsts
from src.workout_sources.youtube import HeatherRobertsonYoutube, Youtube


class TestYoutube(TestBase):
    def setUp(self):
        self.db = MagicMock()
        self.url = "www.youtu.be/test"
        self.data_return = {
            "snippet": {
                "channelTitle": "Heather Robertson",
                "title": "My workout title",
                "description": "My workout description",
            },
            "contentDetails": {"duration": "PT21M34S"},
        }
        self.vid = self._create_vid()
        Youtube.get_data = MagicMock(return_value=self.data_return)

    def _create_vid(self):
        return Youtube(self.db, self.url, self.data_return, self.logger)

    def test_load_source(self):
        self.assertTrue(
            isinstance(
                Youtube.load_source(self.db, self.url, self.logger),
                HeatherRobertsonYoutube,
            )
        )

        self.data_return["snippet"]["channelTitle"] = "something"
        self.assertTrue(
            isinstance(Youtube.load_source(self.db, self.url, self.logger), Youtube)
        )

    def test_normalise(self):
        self.assertEqual(
            Youtube.normalise_url("https://www.youtube.com/watch?v=something"),
            "https://www.youtu.be/something",
        )

    def test_tags_basic(self):

        # removes/replaces ignored words/dupes only if the whole string matches
        self.data_return["snippet"]["tags"] = [
            "#stayhome",
            "some other tag",
            "#stayhome and other things",
            "apartment friendly",
            "apartment friendly qq",
        ]
        self.assertEqual(
            self.vid.tags,
            {
                "some other tag",
                "#stayhome and other things",
                "no jumping",
                "apartment friendly qq",
                # this gets automatically added by VideoSource
                "20-30min",
            },
        )

        del self.vid.tags
        # progressively strips tags to prevent repeats
        self.data_return["snippet"]["tags"] = [
            "many words",
            "words",
            "a whole sentence of words",
            "sentence",
        ]
        self.assertEqual(
            self.vid.tags, {"words", "sentence", "many", "a whole of", "20-30min"}
        )

        del self.vid.tags
        # test progressive flow
        self.data_return["snippet"]["tags"] = [
            "apples",
            "apple and bananas",
            "bananas and apples, kiwi",
        ]
        self.assertEqual(self.vid.tags, {"apples", "kiwi", "bananas", "20-30min"})

    def test_tags_missing(self):
        # YouTube omits the "tags" key when a video has none
        self.assertNotIn("tags", self.data_return["snippet"])
        self.data_return["snippet"]["title"] = "20 Min Full Body HIIT Workout"
        self.data_return["snippet"]["description"] = "Strength and Cardio"
        self.assertEqual(
            self.vid.tags, {"20-30min", "full body", "hiit", "strength", "cardio"}
        )

    def test_exercises(self):
        self.data_return["snippet"]["description"] = (
            " something something\n"
            "more things\n"
            "0:00 Warmup\n"
            "0:10 Exercise 1\n"
            "some random string\n"
            "0:20 Exercise 2\n"
            "1:00:10 Exercise 3\n"
            "10: Testing\n"
            "More random stuff\n"
        )

        self.assertEqual(
            self.vid.exercises, {"warmup", "exercise 1", "exercise 2", "exercise 3"}
        )

    def test_clean_exercises(self):
        self.assertEqual(self.vid._clean_exercise("something (R)"), "something")
        self.assertEqual(
            self.vid._clean_exercise("something burn out"), "something burnout"
        )
        self.assertEqual(
            self.vid._clean_exercise("with a wordburnout"), "with a wordburnout"
        )

        self.assertEqual(self.vid._clean_exercise("- my workout"), "my workout")

    def test_vid_id(self):
        for u in TestConsts.YOUTUBE_URLS:
            self.assertEqual(Youtube.youtube_vid_id(u), TestConsts.YOUTUBE_ID)


class TestFetch(unittest.TestCase):
    KEY = "my-api-key"

    def _assert_key_not_logged(self, error, expected):
        def execute():
            # the libraries have the URL in their local variables
            uri = f"https://youtube.googleapis.com/?key={self.KEY}"
            raise error

        with (
            patch.object(Youtube, "api_key", return_value=self.KEY),
            patch("src.workout_sources.youtube.build") as build,
        ):
            build().videos().list().execute = execute
            try:
                Youtube._fetch("abc")
                self.fail("Expected an error")
            except Exception as e:
                self.assertIn(expected, str(e))
                # Skip the frame of this test, as it contains the key
                logged = ExceptionDictTransformer()(
                    (type(e), e, e.__traceback__.tb_next)
                )

        self.assertEqual(logged[0]["frames"][0]["name"], "_fetch")
        self.assertNotIn(self.KEY, str(logged))

    def test_http_error(self):
        error = HttpError(
            Response({"status": 403}),
            json.dumps({"error": {"message": "Quota exceeded"}}).encode(),
            uri=f"https://youtube.googleapis.com/?key={self.KEY}",
        )
        self.assertIn(self.KEY, str(error))
        self._assert_key_not_logged(error, "403 Quota exceeded")

    def test_connection_error(self):
        self._assert_key_not_logged(TimeoutError("timed out"), "TimeoutError timed out")


class TestHeatherRobertsonYoutube(TestYoutube):
    def _create_vid(self):
        return HeatherRobertsonYoutube(self.db, self.url, self.data_return, self.logger)

    def test_hiit_intervals(self):
        self.data_return["snippet"]["description"] = (
            "something something\n"
            "workout breakdown\n"
            "some sentence 30s work + 30s rest\n"
            "something else\n"
        )

        self.assertEqual(self.vid._hiit_intervals(), {"30s work + 30s rest"})

    def test_exercises(self):
        self.data_return["snippet"]["description"] = (
            " something something\n"
            "more things\n"
            "equipment needed something\n"
            "workout breakdown something\n"
            "Intro\n"
            "0:00 Warm up\n"
            "0:05 Circuit 1\n"
            "0:10 Exercise 1\n"
            "Exercise 2\n"
            "0:20 Exercise 3\n"
            "1:00:10 Exercise 4\n"
            "Cool Down\n"
            "10: Testing\n"
            "More random stuff\n"
        )

        self.assertEqual(
            self.vid.exercises, {"exercise 1", "exercise 2", "exercise 3", "exercise 4"}
        )

        self.data_return["snippet"]["description"] = (
            " something something\n"
            "more things\n"
            "equipment needed something\n"
            "0:00 Warm up\n"
            "0:05 Circuit 1\n"
            "0:10 Exercise 1\n"
            "Exercise 2\n"
            "0:20 Exercise 3\n"
            "1:00:10 Exercise 4\n"
            "Cool Down\n"
            "10: Testing\n"
            "More random stuff\n"
        )
        del self.vid.exercises

        self.assertEqual(
            self.vid.exercises, {"exercise 1", "exercise 2", "exercise 3", "exercise 4"}
        )

        self.data_return["snippet"]["description"] = (
            " something something\n"
            "more things\n"
            "equipment needed something\n"
            "0:05 Circuit 1\n"
            "0:10 Exercise 1\n"
            "Exercise 2\n"
            "0:20 Exercise 3\n"
            "1:00:10 Exercise 4\n"
            "Cool Down\n"
            "10: Testing\n"
            "More random stuff\n"
        )
        del self.vid.exercises

        self.assertEqual(self.vid.exercises, set())

        self.data_return["snippet"]["description"] = (
            " something something\n"
            "more things\n"
            "equipment needed something\n"
            "0:00 Warm up\n"
            "0:05 Circuit 1\n"
            "0:10 Exercise 1\n"
            "Exercise 2\n"
            "0:20 Exercise 3\n"
            "1:00:10 Exercise 4\n"
            "equipment needed\n"
            "10: Testing\n"
            "More random stuff\n"
        )
        del self.vid.exercises

        self.assertEqual(
            self.vid.exercises, {"exercise 1", "exercise 2", "exercise 3", "exercise 4"}
        )

        self.data_return["snippet"]["description"] = (
            " something something\n"
            "more things\n"
            "equipment needed something\n"
            "0:00 Warm up\n"
            "0:05 Circuit 1\n"
            "0:10 Exercise 1\n"
            "Exercise 2\n"
            "0:20 Exercise 3\n"
            "1:00:10 Exercise 4\n"
            "10: Testing in a really really long string with lots of things in it\n"
            "More random stuff\n"
        )
        del self.vid.exercises

        self.assertEqual(
            self.vid.exercises, {"exercise 1", "exercise 2", "exercise 3", "exercise 4"}
        )
