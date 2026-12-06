import unittest

import numpy as np

from deskguard import drawing
from deskguard.tracker import Track


def noise(h=360, w=640):
    rng = np.random.default_rng(0)
    return rng.integers(0, 255, (h, w, 3), dtype=np.uint8)


class ResizeTests(unittest.TestCase):

    def test_resize_width(self):
        small, scale = drawing.resize_width(noise(1080, 1920), 960)
        self.assertEqual(small.shape[:2], (540, 960))
        self.assertEqual(scale, 0.5)
        self.assertEqual(drawing.scale_box((100, 50, 300, 250), 0.5), (50, 25, 150, 125))

    def test_small_image_copied(self):
        image = noise()
        small, scale = drawing.resize_width(image, 960)
        self.assertEqual(scale, 1.0)
        self.assertIsNot(small, image)


class BlurTests(unittest.TestCase):
    # F3 : 사람 상자 안만 흐리게

    def test_only_inside_box_changes(self):
        image = noise()
        out = drawing.blur_people(image, [(100, 100, 300, 300)])
        self.assertFalse(np.array_equal(out[100:300, 100:300], image[100:300, 100:300]))
        self.assertTrue(np.array_equal(out[:, 320:], image[:, 320:]))
        self.assertTrue(np.array_equal(image, noise()))        # 원본은 그대로

    def test_blur_reduces_detail(self):
        image = noise()
        out = drawing.blur_people(image, [(0, 0, 640, 360)])
        self.assertLess(out.astype(float).std(), image.astype(float).std() / 2)

    def test_box_outside_or_tiny_is_skipped(self):
        image = noise()
        out = drawing.blur_people(image, [(-50, -50, 1, 1), (700, 10, 900, 100)])
        self.assertTrue(np.array_equal(out, image))


class PictureTests(unittest.TestCase):

    def test_event_picture_draws_box_and_footer(self):
        image = np.zeros((360, 640, 3), np.uint8)
        out = drawing.event_picture(image, (100, 100, 200, 200), 'cup #1', drawing.GREEN, footer='cup #1 0399')
        self.assertTrue((out[150, 100] == drawing.GREEN).all())     # 상자 왼쪽 선
        self.assertTrue(out[345:, :].any())                         # 아래 글자 줄
        self.assertFalse(image.any())                               # 원본은 그대로

    def test_event_picture_without_footer(self):
        out = drawing.event_picture(np.zeros((100, 100, 3), np.uint8), (10, 10, 50, 50), 'x', drawing.RED)
        self.assertTrue((out[30, 10] == drawing.RED).all())

    def test_draw_tracks(self):
        image = np.zeros((360, 640, 3), np.uint8)
        seen = Track('cup', (10, 50, 100, 150), 0.9, 0, 1.0, number=1, present=True)
        hidden = Track('book', (200, 50, 300, 150), 0.9, 0, 1.0, number=2, present=True, misses=3)
        candidate = Track('bottle', (400, 50, 500, 150), 0.9, 0, 1.0)
        drawing.draw_tracks(image, [seen, hidden, candidate], now=1.5, disappear_seconds=2.0)
        self.assertTrue((image[100, 10] == drawing.GREEN).all())
        self.assertTrue((image[100, 200] == drawing.ORANGE).all())
        self.assertFalse(image[100, 400].any())                     # 후보는 안 그림


if __name__ == '__main__':
    unittest.main()
