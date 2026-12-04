"""카드뉴스 HTML 을 Edge 로 찍어 장마다 PNG 로 자른다.

    python render.py          cards.html  → ../card_N.png (1080×1350, 5장)
    python render.py square   square.html → ../square/card_N.png (1080×1080)
"""
import pathlib
import sys
import subprocess
import tempfile

from PIL import Image

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
HERE = pathlib.Path(__file__).resolve().parent
SQUARE = sys.argv[1:] == ["square"]
W, H, N = (1080, 1080, 7) if SQUARE else (1080, 1350, 5)
SRC = HERE / ("square.html" if SQUARE else "cards.html")
OUT = HERE.parent / "square" if SQUARE else HERE.parent
OUT.mkdir(exist_ok=True)

with tempfile.TemporaryDirectory() as tmp:
    full = pathlib.Path(tmp) / "full.png"
    subprocess.run(
        [EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp}/prof",
         f"--window-size={W},{H * N}", "--virtual-time-budget=10000", f"--screenshot={full}",
         SRC.as_uri()],
        check=True, capture_output=True,
    )
    im = Image.open(full)
    for i in range(N):
        im.crop((0, i * H, W, (i + 1) * H)).save(OUT / f"card_{i + 1}.png")
print("ok")
