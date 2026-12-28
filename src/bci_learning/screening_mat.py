"""Export private D6 trial metadata from unpacked version 1 MATLAB files.

Supply the unmodified, separately obtained prfmodel helper documented in
docs/screening.md. Its digest is checked before the first input is opened.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import re
from types import ModuleType

import h5py
import numpy as np
import pandas as pd


READER_SHA256 = "517308ccdbec62201eb72ff49b0eb77e64502ae9d52c7b6602aabae1930133bd"
RUN_COUNTS = {"BCI2000Control": 384, "JointLearning": 528, "TactileControl": 324}
TRIAL_COLUMNS = ("target_label", "online_acc")


def _reader(path):
    """Load exactly the bytes that passed the digest check, ignoring .pyc files."""
    code = Path(path).read_bytes()
    if sha256(code).hexdigest() != READER_SHA256:
        raise ValueError("Wrong external MATLAB reader. See docs/screening.md")
    module = ModuleType("prfmodel_matlab")
    exec(compile(code, "prfmodel_matlab.py", "exec"), module.__dict__)
    return module


def _identity(member):
    match = re.fullmatch(r"([^/]+)/(S\d+)/\2_sess(\d+)_run(\d+(?:UD)?)\.mat", member)
    if not match or match[1] not in RUN_COUNTS:
        raise ValueError("Unrecognized D6 study run")
    group, person, session, run = match.groups()
    return group, group + ":" + person, int(session), run


def _read(dataset, limit, depth=0):
    """Read MATLAB references in source axis order, without loading signal fields."""
    if depth > 20:
        raise ValueError("Excessive MCOS reference depth")
    if isinstance(dataset, h5py.Group):
        return {"fields": list(dataset)}
    if dataset.size > limit:
        raise ValueError("Oversized metadata object")
    values = dataset[()].T
    if h5py.check_dtype(ref=dataset.dtype) is not None:
        items = np.empty(values.shape, dtype=object)
        for i, ref in enumerate(values.flat):
            items.flat[i] = _read(dataset.file[ref], limit, depth + 1) if ref else None
        return items.squeeze()
    if dataset.attrs.get("MATLAB_class") in ("char", b"char"):
        return "".join(chr(int(c)) for c in np.asarray(values).ravel() if c)
    return values.squeeze()


def _strings(value):
    """Decode the D6 uint64 envelope containing packed UTF-16LE strings."""
    a = np.asarray(value)
    if a.dtype.kind != "u" or a.dtype.itemsize != 8:
        return None
    a = a.astype("<u8", copy=False).ravel()
    if len(a) < 5 or a[0] != 1 or not 1 <= int(a[1]) <= 4:
        return None
    rank = int(a[1])
    shape = tuple(int(x) for x in a[2 : 2 + rank])
    if len(shape) != rank or any(not 1 <= x <= 4096 for x in shape):
        return None
    n = int(np.prod(shape))
    if n > 4096 or len(a) < 2 + rank + n:
        return None
    lengths = [int(x) * 2 for x in a[2 + rank : 2 + rank + n]]
    buf = a[2 + rank + n :].tobytes()
    end = sum(lengths)
    if not 0 <= len(buf) - end <= 6 or any(buf[end:]):
        return None
    offset = 0
    texts = []
    for length in lengths:
        try:
            text = buf[offset : offset + length].decode("utf-16-le")
        except UnicodeDecodeError:
            return None
        if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
            return None
        texts.append(text)
        offset += length
    return shape, texts


def _text(value, objects, strings):
    if isinstance(value, str):
        return value
    a = np.asarray(value).ravel()
    if (
        a.dtype.kind not in "ui"
        or a.size != 6
        or list(a[:4]) != [3707764736, 2, 1, 1]
        or int(a[5]) != 1
        or not 0 < int(a[4]) < len(objects)
    ):
        raise ValueError("Unrecognized D6 metadata handle")
    row = objects[int(a[4])]
    pos = int(row[3])
    if row[0] != 1 or any(row[4:]) or not 1 <= pos <= len(strings):
        raise ValueError("Unresolved D6 string object")
    shape, items = strings[pos - 1]
    if shape != (1, 1):
        raise ValueError("Expected a scalar D6 metadata string")
    return items[0]


def _trials(m, cells, names):
    """Select the unique original trialInfo table and two numeric columns."""
    tables = []
    for p in m._read_object_properties(cells).values():
        if not all(key in p for key in m._REQUIRED_PROPERTIES):
            continue
        cols = [
            str(m._to_scalar(k))
            for k in np.asarray(m._resolve(p["varnames"], cells, names)).ravel()
        ]
        if "trial_index" not in cols or "target_label" not in cols:
            continue
        values = np.asarray(m._resolve(p["data"], cells, names)).ravel()
        n = int(np.asarray(m._resolve(p["nrows"], cells, names)).item())
        if (
            len(cols) != len(values)
            or len(set(cols)) != len(cols)
            or not 1 <= n <= 100000
        ):
            raise ValueError("Invalid trialInfo dimensions")
        table = {}
        for key in TRIAL_COLUMNS:
            if key == "online_acc" and key not in cols:
                # The release omits accuracy in some runs. Preserve their trial
                # identities and let the matched-visit analysis omit unknowns.
                table[key] = np.full(n, np.nan)
                continue
            x = np.asarray(values[cols.index(key)]).ravel()
            if x.dtype.kind not in "biuf" or len(x) != n or np.isinf(x).any():
                raise ValueError("Invalid D6 trial field")
            table[key] = x
        tables.append(table)
    if len(tables) != 1:
        raise ValueError("Expected exactly one D6 trial table")
    return tables[0]


def _run(member, path, reader):
    group, person, session, run = _identity(member)
    with h5py.File(path, "r") as f:
        meta = {k: _read(f["runData/meta"][k], 4096) for k in ("group", "task_type")}
        cells = np.asarray(_read(f["#subsystem#/MCOS"], 1000000), dtype=object).ravel()
    raw = np.asarray(cells[0]).ravel().tobytes()
    header = np.frombuffer(raw[: reader._METADATA_STRING_START], dtype="<u4")
    names = reader._read_property_names(raw, int(header[2]), int(header[1]))
    objects = np.frombuffer(raw[int(header[4]) : int(header[5])], dtype="<u4").reshape(
        -1, 6
    )
    strings = [s for c in cells if (s := _strings(c)) is not None]
    positions = [int(row[3]) for row in objects[1:] if row[0] == 1 and not any(row[4:])]
    if sorted(positions) != list(range(1, len(strings) + 1)):
        raise ValueError("Ambiguous MCOS string layout")
    source = _text(meta["group"], objects, strings)
    task = _text(meta["task_type"], objects, strings)
    table = _trials(reader, cells, names)
    return [
        dict(
            participant=person,
            session=session,
            run=run,
            source_cohort=group,
            source_group=source,
            task_type=task,
            trial_ordinal0=i,
            online_acc=x,
            target_label=y,
        )
        for i, (x, y) in enumerate(zip(table["online_acc"], table["target_label"]))
    ]


def _save(rows, out):
    t = pd.DataFrame(rows)
    key = ["participant", "session", "run", "trial_ordinal0"]
    if (
        len(t) != 61778
        or t.duplicated(key).any()
        or not t.online_acc.dropna().between(0, 1).all()
    ):
        raise ValueError(
            "D6 trial coverage, identities or accuracy differ from the source contract"
        )
    counts = t.drop_duplicates(key[:-1]).source_cohort.value_counts().to_dict()
    if counts != RUN_COUNTS or t.participant.nunique() != 31:
        raise ValueError("Missing or duplicated D6 study runs")
    out = Path(out)
    out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8", newline="") as handle:
        t.sort_values(key).to_csv(handle, index=False)
    return len(t)


def run(raw, reader, out):
    """Export the three analysis cohorts only. Keep the resulting CSV private."""
    raw = Path(raw)
    m = _reader(reader)
    rows = []
    for group, n in RUN_COUNTS.items():
        files = sorted((raw / group).glob("S*/*_sess*_run*.mat"))
        if len(files) != n:
            raise ValueError(f"Expected {n} study runs in {group}")
        for file in files:
            rows.extend(_run(file.relative_to(raw).as_posix(), file, m))
    return _save(rows, out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw",
        required=True,
        type=Path,
        help="Parent of the three unpacked cohort directories",
    )
    parser.add_argument(
        "--reader", required=True, type=Path, help="Pinned upstream _matlab.py file"
    )
    parser.add_argument("--out", required=True, type=Path, help="New private CSV file")
    args = parser.parse_args()
    print(f"Exported {run(args.raw, args.reader, args.out)} trial rows")


if __name__ == "__main__":
    main()
