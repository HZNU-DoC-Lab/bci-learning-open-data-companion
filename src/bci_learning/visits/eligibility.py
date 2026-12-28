from collections import Counter

DECODER_STATES = {"fixed_verified", "changed_verified", "unknown", "open_loop"}


def initial_split(assignments, qualified_metadata):
    keys = {r["participant"] for r in qualified_metadata}
    if set(assignments) != keys:
        raise ValueError("Assignment does not cover the exact metadata cohort")
    valid_roles = {"discovery", "lockbox"}
    if set(assignments.values()) - valid_roles:
        raise ValueError("Invalid D5 split role")
    counts = Counter(assignments.values())
    return {
        "stage": "initial_assignment_only",
        "seed": 20261207,
        "assignments": assignments,
        "role_counts": dict(counts),
        "minima_evaluable_only_after_qc": True,
    }
