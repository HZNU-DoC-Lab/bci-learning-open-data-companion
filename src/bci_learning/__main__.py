"""Command-line front end. All study data and generated analyses stay local."""

import argparse
import os

for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[key] = "1"


def main():
    if not __debug__:
        raise SystemExit("Run without -O to retain validation checks")
    p = argparse.ArgumentParser(prog="python -m bci_learning", description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser(
        "summary",
        help="Check published estimates using only the Python standard library",
    )
    jobs = {
        "human": "Analyse the original MATLAB sessions",
        "exploratory": "Reproduce the separate exploratory forecasts in Table S5",
        "simulate": "Run the full matrix and GRU simulations on CPU",
    }
    for action, help_text in jobs.items():
        cmd = sub.add_parser(action, help=help_text)
        cmd.add_argument("--out", required=True, help="New directory for local results")
        if action == "human":
            cmd.add_argument(
                "--cache",
                help="Optional NEW private intermediate file outside this repo",
            )
        if action in ("human", "exploratory"):
            cmd.add_argument(
                "--raw", required=True, help="Root of the extracted session files"
            )
        else:
            cmd.add_argument(
                "--selection",
                action="store_true",
                help="Also reproduce the original discovery grid",
            )
    smoke = sub.add_parser("check", help="Exercise the analysis with synthetic inputs")
    smoke.add_argument(
        "--gru", action="store_true", help="Include the optional CPU GRU check"
    )
    cmd = sub.add_parser(
        "compare", help="Compare local reruns with the published tables"
    )
    cmd.add_argument("--human")
    cmd.add_argument("--simulation")
    cmd.add_argument("--exploratory", help="Table S5 result directory")
    cmd.add_argument("--reference", help="Independently frozen Table S5 CSV")
    cmd = sub.add_parser(
        "inventory", help="Validate v1 session names and optional SHA-256 receipts"
    )
    cmd.add_argument("--raw", required=True)
    cmd.add_argument("--checksums")
    cmd = sub.add_parser(
        "screening", help="Recalculate the Table S3 screening contrasts"
    )
    cmd.add_argument("--input", required=True)
    cmd.add_argument("--out", required=True)
    cmd.add_argument("--check", action="store_true")
    cmd = sub.add_parser(
        "recalculate", help="Refit development models from checked local rows"
    )
    cmd.add_argument("--input", required=True)
    cmd.add_argument("--sha256", required=True)
    cmd.add_argument("--out", required=True)
    args = p.parse_args()
    if args.mode == "recalculate":
        from .recalculation import run

        return run(args.input, args.out, args.sha256)
    if args.mode == "inventory":
        from .inventory import inventory

        return inventory(args.raw, args.checksums)
    if args.mode == "screening":
        from .screening import run

        return run(args.input, args.out, check=args.check)
    if args.mode == "summary":
        from .tables import summary

        estimates = summary()
        for label, value in estimates.items():
            print(f"{label:30} {value:.8g}")
        print(
            f"Verified {len(estimates)} estimates against data/figures/key-estimates.csv"
        )
    elif args.mode == "human":
        from .human import analyse

        analyse(args.raw, args.out, args.cache)
    elif args.mode == "exploratory":
        from .prediction.exploratory import run

        run(args.raw, args.out)
    elif args.mode == "simulate":
        from .simulate import run

        run(args.out, args.selection)
    elif args.mode == "check":
        from .verify import test

        test(args.gru)
    else:
        if not (args.human or args.simulation or args.exploratory):
            p.error("Provide at least one result directory")
        if args.reference and not args.exploratory:
            p.error("--reference is for --exploratory only")
        if args.exploratory:
            from .prediction.s5_check import compare as compare_s5

            compare_s5(args.exploratory, args.reference)
        if args.human or args.simulation:
            from .verify import compare

            compare(args.human, args.simulation)


if __name__ == "__main__":
    main()
