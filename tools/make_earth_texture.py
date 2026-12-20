"""Draw static/img/earth.webp, the map that the footer globe turns.

Usage: python tools/make_earth_texture.py ne_50m_land.geojson
The land outlines come from Natural Earth (public domain): https://www.naturalearthdata.com/
The map is equirectangular from 90°N to 30°S; Geneva and north-western Iran are joined by a signal line.
"""
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
WIDTH, NORTH, SOUTH = 2048, 90, -30
HEIGHT = round(WIDTH * (NORTH - SOUTH) / 360)
GENEVA, HOME = (6.14, 46.2), (46.3, 38.1)  # longitude, latitude


def xy(lon, lat):
    return (lon + 180) / 360 * WIDTH, (NORTH - lat) / (NORTH - SOUTH) * HEIGHT


def noise(scale, seed):
    """Smooth noise that wraps around horizontally, so the turning map has no seam."""
    rng = random.Random(seed)
    w, h = max(2, WIDTH // scale), max(2, HEIGHT // scale)
    small = Image.new("L", (w, h))
    small.putdata([rng.randrange(256) for _ in range(w * h)])
    wide = Image.new("L", (w * 3, h))
    for i in range(3):
        wide.paste(small, (i * w, 0))
    wide = wide.resize((WIDTH * 3, HEIGHT), Image.BICUBIC).filter(ImageFilter.GaussianBlur(scale / 3))
    return wide.crop((WIDTH, 0, WIDTH * 2, HEIGHT))


def land_mask(path):
    mask = Image.new("L", (WIDTH, HEIGHT))
    pen = ImageDraw.Draw(mask)
    for feature in json.loads(Path(path).read_text())["features"]:
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        for polygon in polygons:
            for ring_index, ring in enumerate(polygon):
                pen.polygon([xy(lon, lat) for lon, lat in ring], fill=0 if ring_index else 255)
    return mask


def by_latitude(colours):
    """A vertical gradient through (latitude, rgb) stops."""
    column = Image.new("RGB", (1, HEIGHT))
    for y in range(HEIGHT):
        lat = NORTH - y / HEIGHT * (NORTH - SOUTH)
        for (lat_a, a), (lat_b, b) in zip(colours, colours[1:]):
            if lat_b <= lat <= lat_a:
                t = (lat_a - lat) / (lat_a - lat_b)
                column.putpixel((0, y), tuple(round(p + (q - p) * t) for p, q in zip(a, b)))
                break
    return column.resize((WIDTH, HEIGHT))


def region(boxes, blur):
    mask = Image.new("L", (WIDTH, HEIGHT))
    pen = ImageDraw.Draw(mask)
    for west, south, east, north in boxes:
        pen.rectangle([*xy(west, north), *xy(east, south)], fill=255)
    return mask.filter(ImageFilter.GaussianBlur(blur))


def main(path):
    land = land_mask(path)
    ocean = by_latitude([(90, (24, 58, 92)), (60, (12, 45, 86)), (0, (9, 52, 104)), (-30, (8, 42, 88))])
    shallow = land.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(10))
    ocean = Image.composite(Image.new("RGB", ocean.size, (28, 96, 140)), ocean, shallow.point(lambda v: v * .45))

    ground = by_latitude([(90, (236, 241, 245)), (72, (214, 222, 220)), (64, (88, 104, 82)), (50, (52, 92, 52)),
                          (35, (110, 118, 70)), (20, (156, 130, 86)), (8, (46, 104, 50)), (-30, (78, 110, 60))])
    deserts = region([(-17, 15, 35, 31), (35, 13, 60, 33), (44, 25, 70, 37), (75, 36, 120, 46), (-120, 26, -104, 38), (114, -30, 140, -18)], 22)
    ground = Image.composite(Image.new("RGB", ground.size, (190, 158, 104)), ground, deserts)
    ice = region([(-75, 58, -10, 90), (-180, 80, 180, 90)], 8)
    ground = Image.composite(Image.new("RGB", ground.size, (238, 243, 247)), ground, ice)
    grain = noise(24, 3).point(lambda v: 196 + v // 4)  # 196..259: up to a quarter darker
    ground = ImageChops.multiply(ground, Image.merge("RGB", [grain.point(lambda v: min(v, 255))] * 3))

    earth = Image.composite(ground, ocean, land.filter(ImageFilter.GaussianBlur(1)))
    clouds = noise(40, 11).filter(ImageFilter.GaussianBlur(9)).point(lambda v: max(0, v - 150) * 3)
    clouds = ImageChops.multiply(clouds, noise(10, 5).point(lambda v: 70 + v * 3 // 4)).filter(ImageFilter.GaussianBlur(2))
    earth = Image.composite(Image.new("RGB", earth.size, (245, 248, 250)), earth, clouds.point(lambda v: v * .38))

    # The signal: from the town in north-western Iran to Geneva, along a raised arc.
    glow = Image.new("L", earth.size)
    pen = ImageDraw.Draw(glow)
    (x1, y1), (x2, y2) = xy(*HOME), xy(*GENEVA)
    points = []
    for i in range(41):
        t = i / 40
        points.append((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t - math.sin(math.pi * t) * 26))
    pen.line(points, fill=255, width=3)
    for x, y in ((x1, y1), (x2, y2)):
        pen.ellipse([x - 5, y - 5, x + 5, y + 5], fill=255)
    halo = glow.filter(ImageFilter.GaussianBlur(5))
    earth = Image.composite(Image.new("RGB", earth.size, (255, 196, 40)), earth, ImageChops.lighter(glow, halo))

    target = ROOT / "static" / "img"
    target.mkdir(exist_ok=True)
    earth.save(target / "earth.webp", quality=78, method=6)
    earth.resize((WIDTH // 2, HEIGHT // 2), Image.LANCZOS).save(target / "earth-small.webp", quality=80, method=6)
    print("Geneva at", tuple(round(v, 4) for v in (xy(*GENEVA)[0] / WIDTH, xy(*GENEVA)[1] / HEIGHT)))


if __name__ == "__main__":
    main(sys.argv[1])
