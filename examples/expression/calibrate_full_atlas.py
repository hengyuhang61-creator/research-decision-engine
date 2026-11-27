"""Rebuild the writing calibration using existing local Paper Atlas corpus roots."""

from argparse import ArgumentParser
from pathlib import Path

from rde.writing_calibration import calibrate_writing_corpora


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("corpora", type=Path, nargs="+")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    result = calibrate_writing_corpora(args.corpora, args.output, workers=args.workers)
    print({key: result["coverage"][key] for key in ("works", "jats_works", "pdf_works", "partition_counts", "descriptive_metric_cells")})


if __name__ == "__main__":
    main()
