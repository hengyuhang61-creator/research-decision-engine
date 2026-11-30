"""Build an Academic Task Protocol request from user wording and nearby materials."""
from pathlib import Path

from .io import valid_id

INPUT_KINDS = {
    ".csv": "dataset", ".tsv": "dataset", ".xlsx": "dataset", ".dat": "dataset",
    ".pdf": "paper", ".py": "software", ".m": "software", ".r": "software",
    ".md": "brief", ".txt": "brief", ".docx": "brief", ".qmd": "brief",
}


def academic_request(request, *, identifier="academic-request", materials=None):
    """List candidate files from an explicit folder. Evidence still requires inspection."""
    task = {"schema_version": 1, "id": valid_id(identifier), "request": request}
    if materials is not None:
        folder = Path(materials).resolve(strict=True)
        if not folder.is_dir():
            raise ValueError("Materials must be a directory")
        files = []
        for candidate in sorted(folder.iterdir(), key=lambda path: path.name.casefold()):
            if (candidate.suffix.lower() in INPUT_KINDS and not candidate.is_symlink()
                    and candidate.resolve().parent == folder and candidate.is_file()):
                files.append(candidate)
        if len(files) > 100:
            raise ValueError("Choose a research materials folder with at most 100 candidate files")
        task["available_inputs"] = [
            {"id": f"material-{index}", "kind": INPUT_KINDS[path.suffix.lower()],
             "description": path.name}
            for index, path in enumerate(files, 1)]
    return task
