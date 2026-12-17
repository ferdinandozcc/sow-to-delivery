"""Rebuild docs/header.gif, the walk through the page shown at the top of the README.

  python -m delivery build && python tools/header.py
Needs playwright with chromium, and Pillow. Neither is needed to run the rest.
"""

import asyncio
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from delivery.site import STEPS  # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
INK = (23, 63, 68)


async def capture():
    shots = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.getenv("CHROME") or None)
        page = await browser.new_page(viewport={"width": 1280, "height": 800})
        await page.goto((ROOT / "docs" / "index.html").as_uri())
        for i in range(len(STEPS)):
            await page.click(f".guide button >> nth={i}")
            await page.wait_for_timeout(1500)
            path = Path(f"/tmp/sow-header-{i}.png")
            await page.screenshot(path=str(path))
            shots.append(path)
        await browser.close()
    return shots


def main():
    font = ImageFont.truetype(FONT, 24)
    frames = []
    for i, path in enumerate(asyncio.run(capture())):
        image = Image.open(path).convert("RGB")
        width, height = image.size
        canvas = Image.new("RGB", (width, height + 60), INK)
        canvas.paste(image, (0, 0))
        ImageDraw.Draw(canvas).text((28, height + 16), f"{i + 1} · {STEPS[i][1]}", font=font, fill=(255, 255, 255))
        small = canvas.resize((960, int((height + 60) * 960 / width)), Image.LANCZOS)
        frames.append(small.convert("P", palette=Image.ADAPTIVE, colors=128))
    frames[0].save(ROOT / "docs" / "header.gif", save_all=True, append_images=frames[1:], duration=2800, loop=0, optimize=True)


if __name__ == "__main__":
    main()
