"""Rebuild Ryan's runtime atlas from the supplied 11 unmodified source tiles."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import numpy as np

ROOT = Path(__file__).resolve().parent
scene = json.loads((ROOT / "ryan.scene.json").read_text())
actor = scene["characters"][0]
source = Image.open(ROOT / "ryan-atlas.webp").convert("RGBA")
original = {}
for layer in actor["layers"]:
    r = layer["sourceRect"]
    box = (r["x"], r["y"], r["x"] + r["width"], r["y"] + r["height"])
    assert 0 <= box[0] < box[2] <= source.width and 0 <= box[1] < box[3] <= source.height
    original[layer["role"], layer["variant"]] = source.crop(box)
assert len(original) == 11
head = original["head", "neutral"].copy()
base = head.copy()
body = original["body", "neutral"]
# Preserve the original head scale. Blend the neck into the cloak rather
# than rendering the cut-off shoulders from the head tile above the cloak.
neck = Image.new("L", head.size)
ImageDraw.Draw(neck).polygon([(0,0),(253,0),(253,248),(174,252),(168,272),
                             (96,272),(88,251),(0,247)], fill=255)
base.putalpha(ImageChops.multiply(base.getchannel("A"), neck.filter(ImageFilter.GaussianBlur(2))))
tiles = []

def blank(box, polygon, cheek):
    tile = head.crop(box)
    mask = Image.new("L", tile.size)
    ImageDraw.Draw(mask).polygon(polygon, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.4))
    clean = Image.new("RGBA", tile.size)
    for x in range(tile.width):
        sx = min(max(box[0] + x, cheek[0]), cheek[1])
        color = head.getpixel((sx, cheek[2]))
        ImageDraw.Draw(clean).line((x,0,x,tile.height), fill=color)
    base.paste(clean, box[:2], mask)
    return tile, Image.composite(clean, tile, mask)

def ink(tile, neutral=False):
    rgb = np.array(tile)[:, :, :3].astype(float)
    # Use the darker authored strokes; teeth also have paper-white interior.
    mask = np.clip((132 - rgb.mean(axis=2)) * 5.5, 0, 255)
    if neutral:
        mask = np.maximum(mask, np.clip((rgb.min(axis=2)-190)*9, 0, 255))
    tile = tile.copy()
    tile.putalpha(Image.fromarray(np.uint8(mask)))
    return tile

mouth_box = (105, 197, 155, 219)
rest, clean = blank(mouth_box, [(5,5),(39,5),(45,10),(39,19),(10,19),(4,11)], (108,151,219))
tiles.append(("mouth", "closed", mouth_box, rest))
for variant in ("open", "round", "wide", "teeth"):
    patch = clean.copy()
    marks = ink(original["mouth", variant], variant=="teeth")
    bounds = marks.getbbox()
    if bounds:
        marks = marks.crop(bounds)
        if marks.width > 34:
            marks.thumbnail((34,13), Image.Resampling.LANCZOS)
        patch.alpha_composite(marks, ((patch.width-marks.width)//2,(patch.height-marks.height)//2-1))
    tiles.append(("mouth", variant, mouth_box, patch))

for side, box in [("left",(64,137,119,166)),("right",(135,136,188,166))]:
    role = f"eye_{side}"
    rest, clean = blank(box, [(3,8),(11,3),(36,3),(49,9),(49,19),(40,26),(11,26),(4,19)],
                        (box[0]+10,box[2]-9,box[3]+3))
    tiles.append((role,"neutral",box,rest))
    marks = ink(original[role,"closed"].crop((3, 7, 37, 18)))
    marks = marks.crop(marks.getbbox())
    clean.alpha_composite(marks, ((clean.width-marks.width)//2, 11))
    tiles.append((role,"closed",box,clean))

for side, box in [("left",(66,124,119,141)),("right",(136,123,188,141))]:
    # These neutral tiles preserve the supplied eyebrow lines and hair overlap.
    tiles.append((f"brow_{side}","neutral",box,head.crop(box)))

# Body is 345 x 837 pixels, with ~120 px of transparent space above the neck.
width, height = 345, 982
body_y, head_x = 145, 54
parts = [("body","neutral",(0,body_y,width,height),body),
         ("head","neutral",(head_x,0,head_x+base.width,base.height),base)]
parts.extend((role,variant,(x+head_x,y,right+head_x,bottom),tile)
             for role,variant,(x,y,right,bottom),tile in tiles)
atlas = Image.new("RGBA", (624, 842))
layers = []
sx, sy = 351, 2
for index,(role,variant,(x,y,right,bottom),tile) in enumerate(parts):
    if role == "body":
        ax, ay = 2, 2
    else:
        ax, ay = sx, sy
        sy += tile.height + 4
    assert ax + tile.width <= atlas.width and ay + tile.height <= atlas.height
    atlas.paste(tile,(ax,ay))
    w, h = right-x, bottom-y
    px, py = (head_x+131,258) if role=="head" else (x+w/2,y+h/2)
    layers.append(dict(role=role,variant=variant,view="front",assetId="ryan-face",z=index,
                       layout=dict(x=px/width,y=py/height,width=w/width,height=h/height,
                                   pivotX=(px-x)/w,pivotY=(py-y)/h),
                       sourceRect=dict(x=ax,y=ay,width=tile.width,height=tile.height)))

atlas.save(ROOT/"ryan-runtime-atlas.webp",lossless=True,method=6)
actor["layers"] = layers
actor["scale"] = .9
scene["assets"][0]["src"] = "ryan-runtime-atlas.webp"
scene["title"] = "ريان في المحرّك السينمائي"
scene["dialogue"][0]["text"] = "ماما، وين نمشيو اليوم؟ شوف، البحر يضوي. توّا نرجعوا مع بعضنا!"
scene["dialogue"][0]["motions"] = {"headRotation": 2}
scene["effects"] = {"enabled": False, "strength": 0}
scene["lighting"]["intensity"] = .25
scene["camera"] = {"mode": "manual", "shot": "wide", "timeOfDay": "day", "keyframes": [
    {"atMs": 0, "x": 0, "y": 0, "zoom": 1, "rotation": 0},
    {"atMs": 3000, "x": 16, "y": -12, "zoom": 1.09, "rotation": 0},
    {"atMs": 5500, "x": -12, "y": 0, "zoom": 1.03, "rotation": 0},
]}
(ROOT/"runtime.scene.json").write_text(json.dumps(scene,ensure_ascii=False,indent=2)+"\n")
