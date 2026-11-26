import hashlib
import json
import math
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from jsonschema import Draft202012Validator

SCHEMAS = Path(__file__).parent / "spec"
if not SCHEMAS.is_dir():
    SCHEMAS = Path(__file__).parents[2] / "spec"

ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,79}\Z")


def _unique(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise ValueError(f"Duplicate JSON key: {key}")
        values[key] = value
    return values


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Nonfinite JSON number: {value}")
    return number


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                      object_pairs_hook=_unique, parse_constant=_finite_float,
                      parse_float=_finite_float)


def write(path, value):
    path = Path(path)
    data = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data.encode("utf-8"))
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def valid_id(name):
    if not isinstance(name, str) or not ID.fullmatch(name) or name in {".", ".."} or name.endswith("."):
        raise ValueError(f"Invalid identifier: {name!r}")
    return name


def inside(root, relative):
    root = Path(root).resolve(strict=True)
    path = Path(relative)
    if path.is_absolute() or path.drive or ".." in path.parts or not path.parts:
        raise ValueError(f"Invalid relative path: {relative!r}")
    target = (root / path).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError(f"Expected a file inside {root}: {relative!r}")
    return target


def inventory(root, *, excluded=(), ignore_bytecode=False):
    root = Path(root)
    files = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 0x400:
            raise ValueError(f"Artifact is a link: {name}")
        if ignore_bytecode and ("__pycache__" in Path(name).parts or path.suffix in {".pyc", ".pyo"}):
            continue
        if path.is_file() and name not in excluded:
            files[name] = digest(path)
    return files


def adapter_inventory(root):
    return inventory(root, ignore_bytecode=True)


def validate(name, data):
    schema = read(SCHEMAS / f"{name}.schema.json")
    error = next(Draft202012Validator(schema).iter_errors(data), None)
    if error:
        location = ".".join(map(str, error.absolute_path)) or "<root>"
        raise ValueError(f"{name}.{location}: {error.message}")
    return data
