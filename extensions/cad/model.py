"""Editable build123d source for a rectangular cantilever in STEP millimetres."""

import argparse

from build123d import Align, Box, export_step


def beam(length_mm, width_mm, height_mm):
    solid = Box(length_mm, width_mm, height_mm, align=(Align.MIN,) * 3)
    solid.label = "Prismatic benchmark cantilever"
    return solid


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--length-mm", type=float, default=200)
    parser.add_argument("--width-mm", type=float, default=20)
    parser.add_argument("--height-mm", type=float, default=20)
    parser.add_argument("--output", default="model.step")
    args = parser.parse_args()
    solid = beam(args.length_mm, args.width_mm, args.height_mm)
    if not export_step(solid, args.output):
        raise SystemExit("STEP export failed")
