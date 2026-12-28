"""Check a published archive, or just the requested figure dependencies."""

import argparse
import csv
import hashlib
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent
# One entry per panel, in panel letter order. A PNG names a schematic.
SOURCES = {
    "Fig1": ("Fig1a.png", "sample", "visits", "visits", "outcomes"),
    "Fig2": ("sample", "Fig2b.png", "outcomes", "outcomes"),
    "Fig3": ("outcomes",) * 4,
    "FigS1": ("diagnostics", "diagnostics", "resources", "resources"),
    "FigS2": ("policy",) * 6,
    "FigS3": ("return",) * 2,
}
FIGURES = {fig: "abcdef"[:len(inputs)] for fig, inputs in SOURCES.items()}
INDEX = "paper_figures/Panel_index.csv"


def panel_source(name):
    if name.endswith(".png"):
        return f"paper_figures/art/{name}"
    return f"data/figures/{name}.csv"


def plot_inputs(figures):
    """Files consumed by render.R. No documentation or archived exports."""
    figures = set(figures)
    if not figures or figures.difference(FIGURES):
        raise ValueError("Supply one or more known figure IDs")
    files = {"paper_figures/render.R", "paper_figures/lib/common.R",
             "paper_figures/lib/tables.R"}
    for fig in figures:
        files.add(f"paper_figures/by_figure/{fig}.R")
        files.update(panel_source(item) for item in SOURCES[fig])
    if figures == set(FIGURES):
        files.update(("paper_figures/analyse.R", "paper_figures/lib/estimates.R"))
    return files


def verify_manifest(root=ROOT, *, required=None):
    """Check all registered files by default, or a specific nonempty set."""
    root = Path(root).resolve()
    paths = set()
    with (root / "MANIFEST.csv").open(encoding="utf-8", newline="") as src:
        reader = csv.DictReader(src)
        if reader.fieldnames != ["path", "sha256"]:
            raise ValueError("Expected path and sha256 in MANIFEST.csv")
        for row in reader:
            name, digest = row["path"], row["sha256"]
            if required is not None and name not in required:
                continue
            if (not name or name in paths or name == "MANIFEST.csv"
                    or PurePosixPath(name).as_posix() != name or "\\" in name
                    or Path(name).is_absolute() or ".." in Path(name).parts):
                raise ValueError(f"Invalid or repeated manifest path: {name}")
            path = root / name
            if not path.is_file() or path.is_symlink() or path.resolve() != path:
                raise ValueError(f"Missing or non-regular file: {name}")
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"SHA-256 mismatch: {name}")
            paths.add(name)
    if required is not None and required - paths:
        raise ValueError(f"Missing manifest entries: {sorted(required - paths)}")
    if not paths:
        raise ValueError("Empty manifest")
    return paths


def verify_panels(paths, root=ROOT):
    expected = {fig + letter: source for fig, names in SOURCES.items()
                for letter, source in zip(FIGURES[fig], names, strict=True)}
    seen = set()
    if INDEX not in paths:
        raise ValueError("Missing panel index")
    with (Path(root) / INDEX).open(encoding="utf-8", newline="") as src:
        for row in csv.DictReader(src):
            panel = row["panel"]
            if panel in seen or panel not in expected or not (row["selection"] or "").strip():
                raise ValueError(f"Missing or invalid panel key: {panel}")
            fig = panel[:-1]
            for key, target in (
                ("script", f"paper_figures/by_figure/{fig}.R"),
                ("preview", f"figures/{fig}.png"),
                ("pdf", f"paper_figures/Figures/{fig}.pdf"),
                ("svg", f"paper_figures/Figures/{fig}.svg"),
            ):
                if row[key] != target or target not in paths:
                    raise ValueError(f"{panel}: inconsistent {key}")
            source = panel_source(expected[panel])
            kind = "illustration" if source.endswith(".png") else "estimate"
            if row["source"] != source or row["kind"] != kind or source not in paths:
                raise ValueError(f"{panel}: invalid source {row['source']}")
            seen.add(panel)
    if expected.keys() != seen:
        raise ValueError(f"Missing panels: {sorted(expected.keys() - seen)}")
    return len(seen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figures", nargs="+", choices=FIGURES,
                        help="Verify just the input files needed to render these figures")
    args = parser.parse_args()
    if args.figures:
        paths = verify_manifest(required=plot_inputs(args.figures))
        print(f"Verified {len(paths)} input files for {', '.join(args.figures)}.")
        return

    paths = verify_manifest()
    missing = plot_inputs(FIGURES) - paths
    if missing:
        raise ValueError(f"Missing plot dependencies in MANIFEST.csv: {sorted(missing)}")
    count = verify_panels(paths)
    from bci_learning.tables import summary

    estimates = summary()
    print(f"Verified {len(paths)} SHA-256 digests, {count} panels and {len(estimates)} estimates.")


if __name__ == "__main__":
    main()
