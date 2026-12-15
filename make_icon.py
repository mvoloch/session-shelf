"""Compile the app's own vector mark into a Windows icon. Development only."""
import base64
from pathlib import Path
import struct
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def build():
    html = (ROOT / 'shelf.html').read_text(encoding='utf8')
    svg = html.split('class="brand">', 1)[1].split('</svg>', 1)[0].strip() + '</svg>'
    assert svg.startswith('<svg') and 'shelfTile' in svg
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page()
        images = page.evaluate("""async ([svg, sizes]) => {
            const image = new Image();
            image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
            await image.decode();
            return sizes.map(size => {
                const canvas = document.createElement('canvas');
                canvas.width = canvas.height = size;
                canvas.getContext('2d').drawImage(image, 0, 0, size, size);
                return canvas.toDataURL('image/png').split(',')[1];
            });
        }""", [svg, SIZES])
        browser.close()
    header = struct.pack('<HHH', 0, 1, len(SIZES))
    payload = bytearray()
    for size, png in zip(SIZES, images, strict=True):
        data = base64.b64decode(png)
        offset = 6 + 16 * len(SIZES) + len(payload)
        header += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        payload.extend(data)
    (ROOT / 'shelf.ico').write_bytes(header + payload)


if __name__ == '__main__':
    build()
