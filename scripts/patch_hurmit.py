"""Customize Hurmit Nerd Font with l, Y, M and question mark outlines.

Reads the Arch-packaged originals (otf-hermit-nerd, ttf-liberation) and writes
a custom family ("Hurmit Nerd Font Custom") so the packaged font is untouched.
"""
import argparse
import math
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.qu2cuPen import Qu2CuPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

SRC_DIR = Path("/usr/share/fonts/OTF")
LIB_DIR = Path("/usr/share/fonts/liberation")
REPO_DIR = Path(__file__).resolve().parent.parent

FAMILY_OLD = "Hurmit Nerd Font"
FAMILY_NEW = "Hurmit Nerd Font Custom"
PS_OLD = "HurmitNF"
PS_NEW = "HurmitNFCustom"

# style -> (hurmit file, liberation file, italic angle in degrees)
STYLES = {
    "Regular": ("HurmitNerdFont-Regular.otf", "LiberationMono-Regular.ttf", 0.0),
    "Bold": ("HurmitNerdFont-Bold.otf", "LiberationMono-Bold.ttf", 0.0),
    "Italic": ("HurmitNerdFont-Italic.otf", "LiberationMono-Regular.ttf", 10.0),
    "BoldItalic": ("HurmitNerdFont-BoldItalic.otf", "LiberationMono-Bold.ttf", 10.0),
}


# Round question mark hooks in Hermit's 618-unit cell.
QUESTION_HOOK = {
    False: (
        "M254 190H364V244C364 348 575 358 575 548"
        "C575 684 471 765 311 765C156 765 49 676 44 546"
        "H158C165 621 224 664 310 664C401 664 459 620 459 548"
        "C459 419 254 408 254 251Z"
    ),
    True: (
        "M234 200H384V244C384 332 591 347 591 548"
        "C591 684 484 765 310 765C148 765 34 680 27 546"
        "H180C185 603 233 637 310 637C387 637 438 605 438 548"
        "C438 438 234 418 234 251Z"
    ),
}

def patch_shapes(dst, bold, shear):
    top = dst["CFF "].cff.topDictIndex[0]
    # Expand the preview strokes to closed outlines on Hermit's 750-unit caps.
    # The Y arms meet 480 units down, the M diagonals 530 units down.
    if bold:
        y = "M244 0 H374 V255 L611 750 H467 L309 420 L151 750 H7 L244 255 Z"
        m = "M14 0 H144 V453 L250 195 H368 L474 453 V0 H604 V750 H459 L309 380 L159 750 H14 Z"
    else:
        y = "M264 0 H354 V260 L589 750 H489 L309 374 L129 750 H29 L264 260 Z"
        m = "M34 0 H124 V538 L268 202 H350 L494 538 V0 H584 V750 H470 L309 324 L148 750 H34 Z"

    # Match the offset of Hermit's italic stems at the baseline.
    matrix = (1, 0, shear, 1, -44 if shear else 0, 0)
    exclam = SVGPathPen(None)
    dst.getGlyphSet()["exclam"].draw(exclam)
    # The final contour is the native dot, already placed for this style.
    dot = "M" + exclam.getCommands().rsplit("M", 1)[-1]

    for name, path in (("Y", y), ("M", m), ("question", QUESTION_HOOK[bold])):
        cell = dst["hmtx"][name][0]
        pen = T2CharStringPen(cell, None)
        parse_path(path, TransformPen(pen, matrix))
        if name == "question":
            parse_path(dot, pen)
        char = pen.getCharString(private=top.Private)
        top.CharStrings[name] = char
        dst["hmtx"][name] = (cell, round(char.calcBounds(None)[0]))


def transformed_bounds(glyph, glyphset, matrix):
    bp = BoundsPen(glyphset)
    glyph.draw(TransformPen(bp, matrix))
    return bp.bounds


def patch(style, hurmit_file, lib_file, italic_angle, out_dir):
    dst = TTFont(SRC_DIR / hurmit_file)
    src = TTFont(LIB_DIR / lib_file)
    src_gs = src.getGlyphSet()
    src_glyph = src_gs["l"]

    dst_top = dst["CFF "].cff.topDictIndex[0]
    cell = dst["hmtx"]["l"][0]

    # Ascender height from the destination 'h' so the new 'l' matches it.
    bp = BoundsPen(dst.getGlyphSet())
    dst.getGlyphSet()["h"].draw(bp)
    target_top = bp.bounds[3]

    src_bp = BoundsPen(src_gs)
    src_glyph.draw(src_bp)
    _, src_bottom, _, src_top = src_bp.bounds

    s = target_top / (src_top - src_bottom)
    shear = math.tan(math.radians(italic_angle))

    # Shear around the baseline: x' = x + y*tan(angle), then center in the cell.
    sheared = (s, 0, shear * s, s, 0, 0)
    b = transformed_bounds(src_glyph, src_gs, sheared)
    dx = (cell - (b[2] - b[0])) / 2.0 - b[0]
    matrix = (s, 0, shear * s, s, dx, 0)

    pen = T2CharStringPen(cell, None)
    src_glyph.draw(TransformPen(Qu2CuPen(pen, max_err=0.5, all_cubic=True), matrix))
    dst_top.CharStrings["l"] = pen.getCharString(private=dst_top.Private)

    patch_shapes(dst, style.startswith("Bold"), shear)

    # Rename the family so it does not collide with the packaged font.
    full_new = (
        FAMILY_NEW
        if style == "Regular"
        else f"{FAMILY_NEW} {style.replace('BoldItalic', 'Bold Italic')}"
    )
    ps_new = PS_NEW if style == "Regular" else f"{PS_NEW}-{style}"
    for rec in list(dst["name"].names):
        try:
            old = rec.toUnicode()
        except Exception:
            continue
        new = old.replace(FAMILY_OLD, FAMILY_NEW).replace(PS_OLD, PS_NEW)
        if new != old:
            dst["name"].setName(new, rec.nameID, rec.platformID, rec.platEncID, rec.langID)

    dst_top.FamilyName = FAMILY_NEW
    dst_top.FullName = full_new
    dst["CFF "].cff.fontNames[0] = ps_new

    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{PS_NEW}-{style}.otf"
    dst.save(out)
    print(f"wrote {out}")
    dst.close()
    src.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_DIR / "fonts",
        help="output directory (default: ./fonts)",
    )
    args = parser.parse_args()

    for style, (hurmit, liberation, angle) in STYLES.items():
        patch(style, hurmit, liberation, angle, args.out)


if __name__ == "__main__":
    main()
