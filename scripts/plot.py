"""Draw selected manuscript figures, independently of release-wide verification."""

import argparse
import os
import subprocess
from pathlib import Path

from verify import FIGURES, ROOT, plot_inputs, verify_manifest


def output_directory(out, root=ROOT):
    root = Path(root).resolve()
    out = Path(out).resolve()
    if out.is_relative_to(root) and not out.is_relative_to(root / "build"):
        raise ValueError("Choose build/ or a directory outside the repository")
    for subdir in ("figures", "results", "checks"):
        child = out / subdir
        if child.resolve() != child or child.is_symlink():
            raise ValueError(f"Refusing linked output directory: {child}")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figures", metavar="FIGURE", nargs="*", help=", ".join(FIGURES))
    parser.add_argument("--out", type=Path, default=os.environ.get("BCI_OUTPUT_DIR", ROOT / "build"))
    parser.add_argument("--rscript", default="Rscript", help="Path to Rscript")
    args = parser.parse_args()
    targets = list(dict.fromkeys(args.figures or FIGURES))
    unknown = set(targets).difference(FIGURES)
    if unknown:
        parser.error(f"Unknown figure IDs: {sorted(unknown)}")
    try:
        out = output_directory(args.out)
        verify_manifest(required=plot_inputs(targets))
    except (OSError, ValueError) as err:
        parser.error(str(err))
    env = {**os.environ, "BCI_OUTPUT_DIR": str(out)}
    subprocess.run([args.rscript, "--vanilla", "paper_figures/render.R", *targets],
                   cwd=ROOT, env=env, check=True)
    print(f"Figures saved in {out / 'figures'}")


if __name__ == "__main__":
    main()
