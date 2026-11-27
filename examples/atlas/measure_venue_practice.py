"""Rebuild the bundled venue observations from the named publisher PDFs."""

import argparse
from pathlib import Path

from rde.io import inside, read, write
from rde.venue_practice import compile_venue_practice, measure_venue_pdf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf_dir", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sample", type=Path, default=Path(__file__).with_name("venue-practice-sample.json"))
    args = parser.parse_args()
    records = [measure_venue_pdf(inside(args.pdf_dir, item["file"]), item["source"],
                                 pages=item["pages"], figure_regions=item.get("figures", ()))
               for item in read(args.sample)]
    catalog = compile_venue_practice(records)
    write(args.output, catalog)
    print(f"{catalog['papers']} source PDFs across {catalog['venues']} venues")


if __name__ == "__main__":
    main()
