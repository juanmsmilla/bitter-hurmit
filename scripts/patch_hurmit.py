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
from fontTools.pens.reverseContourPen import ReverseContourPen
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


# Cascadia Code [wght] from google/fonts, question at weights 400 and 700.
# Join the two parts of the hook along their shared edge before conversion.
QUESTION = {
    False: (
        "M460 456V552 Q460 651 501 726.5 Q542 802 624 854 "
        "Q705 904 745.5 963.5 Q786 1023 786 1092 Q786 1167 736 1208.5 "
        "Q686 1250 594 1250 Q500 1250 409 1203 Q318 1156 254 1078 "
        "L116 1221 Q186 1320 315.5 1380 Q445 1440 596 1440 "
        "Q791 1440 898.5 1351.5 Q1006 1263 1006 1102 Q1006 991 950.5 900 "
        "Q895 809 784 738 Q720 696 688 646.5 Q656 597 656 538 V456 Z "
        "M562 -20 Q501 -20 457.5 23.5 Q414 67 414 128 Q414 190 457.5 233 "
        "Q501 276 562 276 Q624 276 667 233 Q710 190 710 128 "
        "Q710 67 667 23.5 Q624 -20 562 -20 Z"
    ),
    True: (
        "M427 489V573 Q427 676 475.5 748.5 Q524 821 624 887 "
        "Q678 922 707 968.5 Q736 1015 736 1067 Q736 1125 695 1156.5 "
        "Q654 1188 577 1188 Q483 1188 392 1141 Q301 1094 237 1016 "
        "L91 1204 Q165 1311 301 1375.5 Q437 1440 596 1440 "
        "Q799 1440 911 1351.5 Q1023 1263 1023 1102 Q1023 981 963.5 881.5 "
        "Q904 782 784 705 Q735 673 712 630.5 Q689 588 689 526 V489 Z "
        "M562 -20 Q486 -20 433 33.5 Q380 87 380 162 Q380 238 433 291 "
        "Q486 344 562 344 Q638 344 691 291 Q744 238 744 162 "
        "Q744 87 691 33.5 Q638 -20 562 -20 Z"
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

    for name, path in (("Y", y), ("M", m), ("question", QUESTION[bold])):
        cell = dst["hmtx"][name][0]
        scale = 750 / 1420 if name == "question" else 1
        center = 562 if name == "question" else cell / 2
        # Match the offset of Hermit's italic stems at the baseline.
        dx = cell / 2 - center * scale - (44 if shear else 0)
        matrix = (scale, 0, shear * scale, scale, dx, 0)
        pen = T2CharStringPen(cell, None)
        outline = ReverseContourPen(pen) if name == "question" else pen
        parse_path(path, TransformPen(Qu2CuPen(outline, max_err=0.5, all_cubic=True), matrix))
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
