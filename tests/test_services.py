import unittest

import pygame

from party.core.images import LoadedImages
from party.core.services import Audio, Images, NullAudio, NullImages, ServiceLocator, Sound, Spark, services
from tests.doubles import RecordingAudio


def _images() -> LoadedImages:
    """An images provider with plain surfaces: no window, so nothing converted."""
    avatars = pygame.Surface((1, 1)), pygame.Surface((1, 1))
    return LoadedImages(pygame.Surface((1, 1)), avatars, {spark: (pygame.Surface((1, 1)),) for spark in Spark})


class ServiceLocatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.locator: ServiceLocator = ServiceLocator()  # its own, so the game's is never touched

    def test_starts_with_the_null_service(self) -> None:
        self.assertIsInstance(self.locator.get_audio(), NullAudio)

    def test_hands_out_the_provider_it_was_given(self) -> None:
        audio = RecordingAudio()
        self.locator.provide_audio(audio)
        self.locator.get_audio().play(Sound.GOAL)
        self.assertIs(self.locator.get_audio(), audio)
        self.assertEqual(audio.played, [Sound.GOAL])

    def test_a_new_provider_replaces_the_last_one(self) -> None:
        first, second = RecordingAudio(), RecordingAudio()
        self.locator.provide_audio(first)
        self.locator.provide_audio(second)
        self.locator.get_audio().play(Sound.MATCH_OVER)
        self.assertEqual(first.played, [])
        self.assertEqual(second.played, [Sound.MATCH_OVER])

    def test_none_puts_the_null_service_back(self) -> None:
        self.locator.provide_audio(RecordingAudio())
        self.locator.provide_audio(None)
        self.assertIsInstance(self.locator.get_audio(), NullAudio)

    def test_two_locators_are_apart(self) -> None:
        audio = RecordingAudio()
        self.locator.provide_audio(audio)
        other = ServiceLocator()  # not a Singleton: a second one is a new object, with its own provider
        self.assertIsNot(other, self.locator)
        self.assertIs(self.locator.get_audio(), audio)  # making the second did not reset the first
        self.assertIsInstance(other.get_audio(), NullAudio)


class ImagesLocatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.locator: ServiceLocator = ServiceLocator()

    def test_starts_with_the_null_service(self) -> None:
        self.assertIsInstance(self.locator.get_images(), NullImages)

    def test_hands_out_the_provider_it_was_given(self) -> None:
        images = _images()
        self.locator.provide_images(images)
        self.assertIs(self.locator.get_images(), images)

    def test_none_puts_the_null_service_back(self) -> None:
        self.locator.provide_images(_images())
        self.locator.provide_images(None)
        self.assertIsInstance(self.locator.get_images(), NullImages)

    def test_the_images_and_the_audio_are_apart(self) -> None:
        audio = RecordingAudio()
        self.locator.provide_audio(audio)
        self.locator.provide_images(_images())
        self.locator.provide_images(None)
        self.assertIs(self.locator.get_audio(), audio)


class NullImagesTest(unittest.TestCase):
    def test_has_no_picture(self) -> None:
        null = NullImages()
        self.assertIsNone(null.menu_background())
        for seat in (0, 1):
            with self.subTest(seat=seat):
                self.assertIsNone(null.avatar(seat))
        for spark in Spark:
            with self.subTest(spark.name):
                self.assertEqual(null.spark_frames(spark), ())


class ImagesTest(unittest.TestCase):
    def test_is_an_interface_that_has_no_pictures_by_itself(self) -> None:
        with self.assertRaises(TypeError):
            Images()  # type: ignore[abstract]


class NullAudioTest(unittest.TestCase):
    def test_takes_every_sound_and_plays_none(self) -> None:
        null = NullAudio()
        for sound in Sound:
            with self.subTest(sound.name):
                self.assertIsNone(null.play(sound))


class AudioTest(unittest.TestCase):
    def test_is_an_interface_that_cannot_play_by_itself(self) -> None:
        with self.assertRaises(TypeError):
            Audio()  # type: ignore[abstract]


class GameLocatorTest(unittest.TestCase):
    def test_the_tests_run_with_the_null_service(self) -> None:
        # The tests that provide the game's locator put the null service back on their way out. This
        # catches one that forgot, if it runs before this file, as test_app does; one in a file that
        # runs later would go unseen: the locator is global state, the cost P9 p.5 warns of.
        self.assertIsInstance(services.get_audio(), NullAudio)

    def test_the_tests_run_with_the_null_images(self) -> None:
        self.assertIsInstance(services.get_images(), NullImages)  # the same check, for the images


if __name__ == "__main__":
    unittest.main()
