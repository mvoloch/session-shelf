"""Structural and Windows loader checks for the packaged application icon."""

import ctypes
import os
from pathlib import Path
import struct
import unittest


ICON_PATH = Path(__file__).with_name("shelf.ico")
EXPECTED_SIZES = {16, 24, 32, 48, 64, 128, 256}


def read_icon_directory(path):
    data = path.read_bytes()
    if len(data) < 6:
        raise AssertionError("ICO is shorter than its header")
    reserved, image_type, count = struct.unpack_from("<HHH", data)
    if (reserved, image_type) != (0, 1):
        raise AssertionError("invalid ICO header")
    if count == 0 or len(data) < 6 + count * 16:
        raise AssertionError("missing or truncated ICO directory")

    entries = []
    for index in range(count):
        width, height, colors, entry_reserved, planes, bpp, size, offset = struct.unpack_from(
            "<BBBBHHII", data, 6 + index * 16
        )
        width = width or 256
        height = height or 256
        if entry_reserved != 0:
            raise AssertionError(f"entry {index} has nonzero reserved byte")
        if size <= 0 or offset < 6 + count * 16 or offset + size > len(data):
            raise AssertionError(f"entry {index} has invalid image data bounds")
        if width != height:
            raise AssertionError(f"entry {index} is not square")
        if bpp != 32:
            raise AssertionError(f"entry {index} reports {bpp} bpp, expected alpha-capable 32 bpp")
        entries.append((width, height, planes, bpp, offset, size))
    return entries


class IconFileTests(unittest.TestCase):
    def test_multisize_directory_and_bounds(self):
        entries = read_icon_directory(ICON_PATH)
        dimensions = {(width, height) for width, height, *_ in entries}
        self.assertTrue(
            EXPECTED_SIZES.issubset({width for width, height in dimensions if width == height}),
            f"missing expected icon sizes; found {sorted(dimensions)}",
        )


@unittest.skipUnless(os.name == "nt", "Windows icon loader is only available on Windows")
class WindowsIconLoaderTests(unittest.TestCase):
    def test_loads_small_standard_and_large_icons(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        load_image = user32.LoadImageW
        load_image.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint,
                               ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        load_image.restype = ctypes.c_void_p
        destroy_icon = user32.DestroyIcon
        destroy_icon.argtypes = [ctypes.c_void_p]
        destroy_icon.restype = ctypes.c_int

        LR_LOADFROMFILE = 0x0010
        IMAGE_ICON = 1
        for size in (16, 32, 256):
            with self.subTest(size=size):
                handle = load_image(None, str(ICON_PATH), IMAGE_ICON, size, size, LR_LOADFROMFILE)
                self.assertTrue(handle, f"LoadImageW failed for {size}px icon: {ctypes.get_last_error()}")
                self.assertTrue(destroy_icon(handle), f"DestroyIcon failed for {size}px icon")


if __name__ == "__main__":
    unittest.main()
