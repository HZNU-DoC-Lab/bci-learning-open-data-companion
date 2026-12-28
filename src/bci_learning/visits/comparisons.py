import numpy as np
import pandas as pd


def calc(v):
    v = np.asarray(v, float) * 100
    assert len(v) > 1 and np.isfinite(v).all()
    b = v[np.random.default_rng(20261209).integers(len(v), size=(2000, len(v)))].mean(1)
    m = v.mean()
    return dict(
        n=len(v),
        mean=m,
        lo=np.quantile(b, 0.025),
        hi=np.quantile(b, 0.975),
        positive=int((v > 1e-12).sum()),
        negative=int((v < -1e-12).sum()),
        p=(1 + int((abs(b - m) >= abs(m)).sum())) / 2001,
    )


def adjust(r, keys):
    ps = np.array([r[k]["p"] for k in keys])
    ix = ps.argsort()
    ordered = ps[ix] * len(ps) / np.arange(1, len(ps) + 1)
    for j, q in zip(ix, np.minimum.accumulate(ordered[::-1])[::-1]):
        r[keys[j]]["q"] = min(1.0, float(q))


def analyses(v, off):
    v = v.sort_values(["participant", "session"])
    assert not v.duplicated(["participant", "session"]).any()
    g = v.groupby("participant")
    ds = g.success.last() - g.success.first()
    assert g.size().min() >= 2 and (g.session.min() == 1).all()
    out = {
        "people": len(g),
        "visits": len(v),
        "trials": int(v.n.sum()),
        "unknown": int(v.unknown.sum()),
        "hits": int(v.k.sum()),
        "change": calc(ds),
    }
    out["attend"] = [
        dict(visit=int(j), n=len(u), mean=100 * u.success.mean())
        for j, u in v.groupby("session")
    ]
    tab = []
    for p, u in g:
        y = u.iloc[1:]
        x = u.iloc[:-1]
        assert np.all(y.session.values == x.session.values + 1)
        tab.append(
            pd.DataFrame(
                dict(
                    id=p,
                    x=x.session.values,
                    opening=y.success_first.values - x.success_first.values,
                    close=y.success_first.values - x.success_last.values,
                )
            )
        )
    tab = pd.concat(tab).dropna()
    for tag, h in [("all", tab), ("train", tab[tab.x > 1])]:
        group = h.groupby("id")
        out[tag + "_pairs"] = len(h)
        for k in ["opening", "close"]:
            out[tag + "_" + k] = calc(group[k].mean())
        slopes = []
        cnt = 0
        for p, u in group:
            if len(u) < 2:
                continue
            x = u.x.to_numpy() - u.x.mean()
            cnt += len(u)
            slopes.append(x @ u.close.values / (x @ x))
            assert np.isclose(slopes[-1], np.polyfit(u.x, u.close, 1)[0])
        out[tag + "_slope"] = calc(slopes)
        out[tag + "_slope_pairs"] = cnt
    assert (
        set(off.participant) <= set(v.participant)
        and not off.duplicated(["participant", "session"]).any()
    )
    out["matched"] = len(off)
    a = off.groupby("participant")[["first", "recent", "same"]].mean()
    for k in a:
        out[k] = calc(a[k])
    for k in ["first", "recent"]:
        out["vs_" + k] = calc(a.same - a[k])
    for family in [
        ["all_opening", "all_close"],
        ["vs_first", "vs_recent"],
        ["train_opening", "train_close", "train_slope", "all_slope"],
    ]:
        adjust(out, family)
    return out
