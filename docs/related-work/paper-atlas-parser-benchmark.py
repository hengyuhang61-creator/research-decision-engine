#!/usr/bin/env python3
"""Measure same-edition scholarly PDF extraction against publisher JATS labels.

Inputs must be the unmodified source files listed in paper-atlas.md. No document
text or artwork is written into the output. Formula labels differ from recovery
of an editable equation. Asset counts are backend-specific observations.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
from statistics import median
from time import perf_counter
from xml.etree import ElementTree


SAMPLES = {
    "groundwater-design": "10.1371/journal.pone.0254620",
    "groundwater-mekong": "10.1371/journal.pone.0292991",
    "sci-computing": "10.1371/journal.pbio.1001745",
    "transformer": "arXiv:1706.03762",
}
LABEL = re.compile(r"^\s*(fig(?:ure)?\.?|table)\s+(\d+[a-z]?)\s*([.:])", re.I | re.M)
EQUATION = re.compile(r"\((\d+)\)[ \t]*$", re.M)
WORD = re.compile(r"\b[^\W\d_][\w'-]*\b", re.UNICODE)


def local_name(tag: str) -> str:
    return tag.rpartition("}")[2]


def labels(text: str) -> set[str]:
    return {
        f"{'fig' if family.lower().startswith('fig') else 'table'} {number.lower()}"
        for family, number, _ in LABEL.findall(text)
    }


def jats_profile(path: Path) -> dict:
    root = ElementTree.parse(path).getroot()
    expect = set()
    equations = set()
    math = Counter()
    sections = 0
    for item in root.iter():
        name = local_name(item.tag)
        label = next((child.text for child in item if local_name(child.tag) == "label"), None)
        if name in {"fig", "table-wrap"} and label:
            expect.update(labels(label.rstrip(".") + "."))
        elif name in {"disp-formula", "inline-formula"}:
            math[name] += 1
            if any(local_name(child.tag) == "math" for child in item.iter()):
                math[f"{name}_mathml"] += 1
            if name == "disp-formula" and label:
                equations.update(EQUATION.findall(label))
        elif name == "sec":
            sections += 1
    return {"labels": sorted(expect), "numbered_display_equations": sorted(equations, key=int),
            "formula_nodes": dict(math), "sections": sections}


def extract_pypdf(path: Path) -> tuple[list[str], dict]:
    from pypdf import PdfReader

    reader = PdfReader(path)
    return [page.extract_text() for page in reader.pages], {}


def extract_pdfplumber(path: Path) -> tuple[list[str], dict]:
    import pdfplumber

    with pdfplumber.open(path) as document:
        return [page.extract_text() or "" for page in document.pages], {}


def extract_pymupdf(path: Path) -> tuple[list[str], dict]:
    import pymupdf

    with pymupdf.open(path) as document:
        pages = [page.get_text(sort=True) for page in document]
        return pages, {
            "pages_with_images": sum(bool(page.get_images()) for page in document),
            "pages_with_vector_paths": sum(bool(page.get_drawings()) for page in document),
        }


def make_docling_extractor():
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        LayoutObjectDetectionOptions,
        PdfPipelineOptions,
        TableFormerMode,
        TableStructureOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(
        accelerator_options=AcceleratorOptions(device=AcceleratorDevice.CPU, num_threads=4),
        do_ocr=False,
        do_formula_enrichment=False,
        do_table_structure=True,
        layout_options=LayoutObjectDetectionOptions.from_preset("layout_heron_default"),
        table_structure_options=TableStructureOptions(mode=TableFormerMode.FAST),
    )
    converter = DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=options)
    })

    def extract(path: Path) -> tuple[list[str], dict]:
        result = converter.convert(path)
        document = result.document
        pages = [[] for _ in document.pages]
        roles = Counter()
        for item, _ in document.iterate_items():
            roles[item.label.value] += 1
            text = getattr(item, "text", "")
            provenance = getattr(item, "prov", ())
            if provenance and text:
                pages[provenance[0].page_no - 1].append(text)
        return ["\n".join(parts) for parts in pages], {
            "item_labels": dict(roles), "status": result.status.value,
        }

    return extract


def compare_labels(found: set[str], reference: set[str]) -> dict:
    return {"matched": len(found & reference), "reference": len(reference),
            "missed": sorted(reference - found), "unmatched": sorted(found - reference)}


def content_nodes(contents):
    for item in contents:
        if isinstance(item, dict):
            yield item
            nested = item.get("content")
            if isinstance(nested, list):
                yield from content_nodes(nested)


def content_text(item):
    text = item.get("content", "")
    if isinstance(text, list):
        return "".join(content_text(child) for child in text if isinstance(child, dict))
    return text if isinstance(text, str) else ""


def add_mineru_results(run: dict, root: Path) -> None:
    times = json.loads((root / "timing.json").read_text(encoding="utf-8-sig"))
    by_sample = {row["sample"]: row for row in times}
    for name, sample in run["samples"].items():
        execution = by_sample[name]
        if execution["rc"] != 0:
            raise ValueError(f"MinerU returned exit {execution['rc']} for {name}")
        path = root / f"{name}.json"
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if data["schema"] != "docvortex.middle" or not data["is_full_document"]:
            raise ValueError(f"Expected full MinerU DocVortex structured output: {path}")
        blocks = [block for page in data["pages"] for block in page["blocks"]]
        captions = [node for node in content_nodes(blocks)
                    if node.get("type") in {"image_caption", "table_caption"}]
        text = "\n".join(content_text(block) for block in blocks)
        observed = labels(text + "\n" + "\n".join(content_text(caption) for caption in captions))
        eq = set(EQUATION.findall(text))
        result = {
            "wall_seconds": [execution["wall_seconds"]],
            "includes_process_start": True,
            "pages": len(data["pages"]),
            "schema_version": data["schema_version"],
            "block_types": dict(Counter(block["type"] for block in blocks)),
            "caption_types": dict(Counter(caption["type"] for caption in captions)),
            "caption_labels": len(observed),
            "equation_label_candidates": len(eq),
        }
        gold = sample["reference_jats"]
        if gold:
            result["caption_agreement"] = compare_labels(observed, set(gold["labels"]))
            result["equation_label_agreement"] = compare_labels(eq, set(gold["numbered_display_equations"]))
        sample["results"]["mineru_flash"] = result
    run["versions"]["mineru_flash"] = "4.2.3"


def benchmark(root: Path, include_docling: bool, repetitions: int) -> dict:
    engines = {"pypdf": extract_pypdf, "pdfplumber": extract_pdfplumber, "pymupdf": extract_pymupdf}
    if include_docling:
        engines["docling"] = make_docling_extractor()
    run = {"versions": {name: version(name) for name in engines}, "samples": {}}
    for index, (sample, identity) in enumerate(SAMPLES.items()):
        pdf = root / f"{sample}.pdf"
        xml = root / f"{sample}.xml"
        gold = jats_profile(xml) if xml.is_file() else None
        sample_result = {
            "source_id": identity, "reference_jats": gold,
            "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
            "jats_sha256": hashlib.sha256(xml.read_bytes()).hexdigest() if gold else None,
            "results": {},
        }
        for name, extract in engines.items():
            elapsed = []
            pages, extra = [], {}
            for _ in range(1 if name == "docling" else repetitions):
                started = perf_counter()
                pages, extra = extract(pdf)
                elapsed.append(round(perf_counter() - started, 5))
            text = "\n".join(pages)
            observed = labels(text)
            eq = set(EQUATION.findall(text))
            result = {
                "wall_seconds": elapsed, "median_wall_seconds": median(elapsed),
                "pages": len(pages), "pages_with_text": sum(bool(page.strip()) for page in pages),
                "words": len(WORD.findall(text)), "replacement_characters": text.count("\ufffd"),
                "caption_labels": len(observed), "equation_label_candidates": len(eq), **extra,
            }
            if gold:
                result["caption_agreement"] = compare_labels(observed, set(gold["labels"]))
                result["equation_label_agreement"] = compare_labels(eq, set(gold["numbered_display_equations"]))
            if name == "docling":
                result["includes_initial_model_load"] = index == 0
            sample_result["results"][name] = result
        run["samples"][sample] = sample_result
        print(f"processed {sample}", flush=True)
    return run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--docling", action="store_true")
    parser.add_argument("--mineru-output", type=Path,
                        help="Directory with MinerU Flash middle JSON and timing.json")
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions must be positive")
    result = benchmark(args.sources, args.docling, args.repetitions)
    if args.mineru_output:
        add_mineru_results(result, args.mineru_output)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
