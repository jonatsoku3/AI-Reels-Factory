"""Shape Thai marks with HarfBuzz and draw FreeType masks onto a Pillow image."""
from functools import lru_cache
import math

import freetype
import uharfbuzz as hb
from PIL import Image


class ThaiFont:
    def __init__(self, path, size, weight):
        self.size = size
        data = path.read_bytes()
        self.face = freetype.Face.from_bytes(data)
        variations = {"wdth": 100, "wght": weight}
        self.face.set_var_design_coords(tuple(
            variations.get(axis.tag, axis.default) for axis in self.face.get_variation_info().axes
        ))
        self.face.set_pixel_sizes(0, size)
        self.font = hb.Font(hb.Face(data))
        self.font.scale = (size * 64, size * 64)
        self.font.set_variations(variations)

    @lru_cache(maxsize=2048)
    def shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        if any("\u0e01" <= c <= "\u0e5b" for c in text):
            buf.script = "Thai"
            buf.language = "th"
        hb.shape(self.font, buf)
        return tuple(zip(buf.glyph_infos, buf.glyph_positions))

    def width(self, text):
        return sum(pos.x_advance for _, pos in self.shape(text)) / 64

    def draw(self, image, xy, text, fill):
        x, top = xy
        baseline = top + math.ceil(self.size * 0.99)
        pen = x * 64
        for info, pos in self.shape(text):
            self.face.load_glyph(info.codepoint, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
            slot = self.face.glyph
            bitmap = slot.bitmap
            if bitmap.width and bitmap.rows:
                mask = Image.frombytes("L", (bitmap.width, bitmap.rows), bytes(bitmap.buffer),
                                       "raw", "L", abs(bitmap.pitch), 1 if bitmap.pitch >= 0 else -1)
                gx = round((pen + pos.x_offset) / 64) + slot.bitmap_left
                gy = baseline - round(pos.y_offset / 64) - slot.bitmap_top
                image.paste(fill, (gx, gy, gx + bitmap.width, gy + bitmap.rows), mask)
            pen += pos.x_advance
