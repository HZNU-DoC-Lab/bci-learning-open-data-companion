import re
from collections import Counter

import numpy as np
from sklearn.model_selection import StratifiedShuffleSplit

from bci_learning.visits.eligibility import initial_split


def allocate(cohort):
    columns = {"participant", "source_group", "n_sessions"}
    if any(set(row) != columns for row in cohort):
        raise ValueError(
            "Initial stratification must exclude outcomes and neural features"
        )
    if len({row["participant"] for row in cohort}) != len(cohort):
        raise ValueError("Repeated source participant")
    for row in cohort:
        if (
            not re.fullmatch(r"S[1-9][0-9]*", row["participant"])
            or type(row["source_group"]) is not int
            or row["source_group"] not in (0, 1)
            or type(row["n_sessions"]) is not int
            or row["n_sessions"] < 1
        ):
            raise ValueError("Invalid original source group metadata")
    cohort = sorted(cohort, key=lambda row: int(row["participant"][1:]))
    if len(cohort) < 40:
        raise ValueError(
            "Insufficient metadata cohort for the original minimum test allocation"
        )
    n_test = max(15, len(cohort) // 3)
    strata = np.array([f"{row['source_group']}:{row['n_sessions']}" for row in cohort])
    if min(Counter(strata).values()) < 2:
        raise ValueError(
            "A source stratum cannot be represented in both roles; do not invent merged strata"
        )
    splitter = StratifiedShuffleSplit(
        n_splits=1, test_size=n_test, random_state=20261207
    )
    train, test = next(splitter.split(np.zeros((len(cohort), 1)), strata))
    roles = {
        row["participant"]: ("discovery" if index in set(train) else "lockbox")
        for index, row in enumerate(cohort)
    }
    assigned = initial_split(roles, cohort)
    selected = []
    for group in (0, 1):
        choices = [
            cohort[index]["participant"]
            for index in train
            if cohort[index]["source_group"] == group
        ]
        if not choices:
            raise ValueError("Pilot selection requires both documented source groups")
        selected.append(choices[0])
    return cohort, assigned, selected
