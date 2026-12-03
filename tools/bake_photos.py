"""Pre-bake every photo box: crop to the exact box, resize to 300 dpi and paint the white fade into the pixels.
This keeps the PDF free of image patterns and transparency (Acrobat and KDP friendly).
Usage: python3 tools/bake_photos.py layout/.<OUT_NAME>.photos.json"""
import json, sys, pathlib
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent.parent
LAY = ROOT / "layout"; SRC = LAY / "images"; OUT = LAY / "baked"
OUT.mkdir(exist_ok=True)
mp_path = OUT / "map.json"
mp = json.loads(mp_path.read_text()) if mp_path.exists() else {}
boxes = json.loads(pathlib.Path(sys.argv[1]).read_text())
for b in boxes:
    if b["key"] in mp and (LAY / mp[b["key"]]).exists(): continue
    W, H = round(b["w"] / 96 * 300), round(b["h"] / 96 * 300)
    im = Image.open(SRC / f"{b['slug']}.jpg").convert("RGB")
    # object-fit: cover, centered
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((l, t, l + W, t + H))
    if b["fade"]:
        fh = round(b["fade"] * 300)
        white = Image.new("RGB", (W, fh), (255, 255, 255))
        mask = Image.linear_gradient("L").resize((W, fh))   # 0 at top -> 255 at bottom
        band = im.crop((0, H - fh, W, H))
        im.paste(Image.composite(white, band, mask), (0, H - fh))
    name = f"{b['kind']}-{b['slug']}-{W}x{H}.jpg"
    im.save(OUT / name, quality=92, dpi=(300, 300))
    mp[b["key"]] = f"baked/{name}"
mp_path.write_text(json.dumps(mp))
print(len(mp), "baked photos")
