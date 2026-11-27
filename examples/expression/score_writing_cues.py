"""Score the checked-in writing study against the same local JATS source files."""

from argparse import ArgumentParser
from pathlib import Path

from rde.io import read, write
from rde.writing_benchmark import benchmark_writing


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("source", nargs="+", help="One id=path pair for each benchmark paper")
    args = parser.parse_args()
    sources = {}
    for item in args.source:
        name, delimiter, path = item.partition("=")
        if not name or not delimiter or not path or name in sources:
            parser.error("Provide one id=path pair per named paper")
        sources[name] = Path(path)
    manifest = read(Path(__file__).with_name("writing-annotations.json"))
    result = benchmark_writing(manifest, sources)
    write(args.output, result)
    print(result["micro"])
