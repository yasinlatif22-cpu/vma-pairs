"""Can a worm's nervous system trade Visa against Mastercard?

Runs the real C. elegans connectome as a reservoir on the V/MA spread, then the same pipeline on null brains:
  - 500 degree-matched rewirings (every neuron keeps its number of inputs and outputs, the wiring is shuffled)
  - 500 random graphs with the same neurons, edge count and synapse weights
  - 200 copies of the real wiring with the sensory and motor labels shuffled
  - a "no brain" ridge regression on the six raw features
  - the brain at eight ages, from a newborn L1 larva to an adult (Witvliet et al. 2021), each against 100 rewirings
  - two more species, each against 200 rewired and 200 random versions of itself: a fruit fly larva (2,952 neurons) and a
    human (414 brain regions from diffusion MRI), plus two trading rules a person would write
If the worm's wiring carries anything useful for this task, the real brain should sit in the upper tail of its nulls.

    python worm/get_data.py     # once
    python worm/run_worm.py     # writes docs/worm_results.json and results_worm/ (git-ignored)
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from worm import brain as B          # noqa: E402
from worm import reservoir as R      # noqa: E402

ROOT = B.ROOT
OUT = os.path.join(ROOT, "results_worm")
N_CONFIG, N_RANDOM, N_ROLES, N_STAGE = 500, 500, 200, 100
N_SPECIES = 200                      # rewired and random null brains each, for the fly larva and the human
CHUNK = 200
PERIODS = [("2014-2017", "2014-01-01", "2017-12-31"), ("2018-2022", "2018-01-01", "2022-12-31"),
           ("2023-2026", "2023-01-01", "2026-12-31")]
ACTIVITY = ("2020-02-03", 70)        # sessions of full-brain activity saved for the figure


def run_group(brain, specs, X, y, keep_full=None):
    """specs: list of (pre, post, w, sensory, motor). Returns predictions (T, len(specs))."""
    preds, full = [], None
    chunk = CHUNK if brain.n < 1000 else 40              # keep memory bounded for the 2,952-neuron fly
    for c in range(0, len(specs), chunk):
        part = specs[c:c + chunk]
        Ws = [brain.matrix(R.RHO, pre, post, w) for pre, post, w, _, _ in part]
        Wins = [R.input_weights(brain.n, s) for _, _, _, s, _ in part]
        reads = [m for *_, m in part]
        kf = keep_full if (keep_full and c == 0) else None
        S, f = R.simulate(Ws, Wins, reads, X, kf)
        if f is not None:
            full = f
        p, mask = R.walk_forward(S, y)
        preds.append(p)
        print(f"  {brain.name}: {min(c + chunk, len(specs))}/{len(specs)} brains", flush=True)
    return np.hstack(preds), mask, full


def summarize(sc, i=None):
    pick = (lambda v: float(v[i])) if i is not None else (lambda v: v)
    return {k: (pick(v) if k != "n" else v) for k, v in sc.items()}


def pct(real, null):
    return float((np.asarray(null) < real).mean() * 100)


def main():
    t0 = time.time()
    px = pd.read_csv(os.path.join(B.RAW, "prices.csv"), parse_dates=["date"], index_col="date")[["V", "MA", "SPY"]]
    X, y, dates = R.features(px)
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(2026)

    # ---- adult worm and its nulls
    worm = B.adult()
    real = [(worm.pre, worm.post, worm.w, worm.sensory, worm.motor)]
    config = [(*B.configuration(worm, rng), worm.sensory, worm.motor) for _ in range(N_CONFIG)]
    rand = [(*B.random_graph(worm, rng), worm.sensory, worm.motor) for _ in range(N_RANDOM)]
    roles = [(worm.pre, worm.post, worm.w, *B.shuffled_roles(worm, rng)) for _ in range(N_ROLES)]
    a0 = int(np.searchsorted(dates, pd.Timestamp(ACTIVITY[0])))
    pred, mask, full = run_group(worm, real + config + rand + roles, X, y, keep_full=(0, a0, a0 + ACTIVITY[1]))
    sc = R.score(pred, y, mask)
    groups = {"real": slice(0, 1), "configuration": slice(1, 1 + N_CONFIG),
              "random": slice(1 + N_CONFIG, 1 + N_CONFIG + N_RANDOM), "roles": slice(1 + N_CONFIG + N_RANDOM, None)}
    dist = {g: {k: sc[k][s] for k in ("ic", "sharpe_gross", "sharpe_net", "hit")} for g, s in groups.items()}

    # ---- no brain: ridge straight on the six features
    nb_pred, _ = R.walk_forward(X[:, None, :].astype(np.float32), y)
    nb = R.score(nb_pred, y, mask)

    # ---- by period, real worm vs configuration nulls
    by_period = {}
    for name, a, b in PERIODS:
        m = mask & (dates >= pd.Timestamp(a)) & (dates <= pd.Timestamp(b))
        s = R.score(pred[:, :1 + N_CONFIG], y, m)
        n = R.score(nb_pred, y, m)
        by_period[name] = {"n": s["n"], "real": {k: float(s[k][0]) for k in ("ic", "sharpe_gross", "sharpe_net")},
                           "config_median_sharpe_net": float(np.median(s["sharpe_net"][1:])),
                           "real_pctile_sharpe_net": pct(s["sharpe_net"][0], s["sharpe_net"][1:]),
                           "no_brain": {k: float(n[k][0]) for k in ("ic", "sharpe_gross", "sharpe_net")}}

    # ---- growing up
    stages = []
    for i in range(1, 9):
        st = B.stage(i)
        specs = [(st.pre, st.post, st.w, st.sensory, st.motor)]
        specs += [(*B.configuration(st, rng), st.sensory, st.motor) for _ in range(N_STAGE)]
        p, m, _ = run_group(st, specs, X, y)
        s = R.score(p, y, m)
        stages.append({"dataset": i, "stage": B.STAGES[i - 1][0], "hours": B.STAGES[i - 1][1], "neurons": st.n,
                       "synapse_edges": int(len(st.w)),
                       "real": {k: float(s[k][0]) for k in ("ic", "sharpe_gross", "sharpe_net", "hit")},
                       "null_sharpe_net": {q: float(np.percentile(s["sharpe_net"][1:], q)) for q in (5, 50, 95)},
                       "null_ic": {q: float(np.percentile(s["ic"][1:], q)) for q in (5, 50, 95)},
                       "real_pctile_sharpe_net": pct(s["sharpe_net"][0], s["sharpe_net"][1:]),
                       "real_pctile_ic": pct(s["ic"][0], s["ic"][1:])})

    # ---- other species: worm vs fruit fly larva vs human, each against its own null brains
    srng = np.random.default_rng(2027)
    species, sp_dist = [], {}
    for key, make in (("worm", B.adult), ("fly", B.fly_larva), ("human", B.human)):
        br = make()
        specs = [(br.pre, br.post, br.w, br.sensory, br.motor)]
        specs += [(*B.configuration(br, srng), br.sensory, br.motor) for _ in range(N_SPECIES)]
        specs += [(*B.random_graph(br, srng), br.sensory, br.motor) for _ in range(N_SPECIES)]
        p, m, _ = run_group(br, specs, X, y)
        s = R.score(p, y, m)
        cf, rd = slice(1, 1 + N_SPECIES), slice(1 + N_SPECIES, None)
        sp_dist[key] = {"ic": s["ic"], "sharpe_net": s["sharpe_net"]}
        species.append({"key": key, "name": br.name, "nodes": br.n, "links": int(len(br.w)),
                        "inputs": int(len(br.sensory)), "readouts": int(len(br.motor)),
                        "real": {k: float(s[k][0]) for k in ("ic", "sharpe_gross", "sharpe_net", "hit")},
                        "rewired": {"ic": {q: float(np.percentile(s["ic"][cf], q)) for q in (5, 50, 95)},
                                    "sharpe_net": {q: float(np.percentile(s["sharpe_net"][cf], q)) for q in (5, 50, 95)},
                                    "real_pctile_ic": pct(s["ic"][0], s["ic"][cf]),
                                    "real_pctile_sharpe_net": pct(s["sharpe_net"][0], s["sharpe_net"][cf])},
                        "random": {"ic": {q: float(np.percentile(s["ic"][rd], q)) for q in (5, 50, 95)},
                                   "sharpe_net": {q: float(np.percentile(s["sharpe_net"][rd], q)) for q in (5, 50, 95)},
                                   "real_pctile_ic": pct(s["ic"][0], s["ic"][rd]),
                                   "real_pctile_sharpe_net": pct(s["sharpe_net"][0], s["sharpe_net"][rd])}})
    rules = {k: {kk: float(vv[0]) for kk, vv in R.score(v[:, None], y, mask).items() if kk != "n"}
             for k, v in R.human_rules(px).items()}

    real_sc = {k: float(v[0]) for k, v in sc.items() if k != "n"}
    res = {
        "question": "Does the C. elegans wiring diagram, used as a reservoir, predict next-day V/MA spread returns better "
                    "than null brains?",
        "data": "Yahoo Finance daily adjusted closes for V, MA, SPY (not committed); OpenWorm connectomes (pinned commits)",
        "first_test_day": str(dates[mask][0].date()), "last_test_day": str(dates[mask][-1].date()),
        "test_sessions": int(mask.sum()),
        "settings": {"leak": R.LEAK, "spectral_radius": R.RHO, "input_scale": R.IN_SCALE, "ridge_alpha": R.ALPHA,
                     "train_sessions": R.TRAIN, "refit_every": R.STEP, "cost_bps_per_leg": R.COST_BPS,
                     "features": R.FEATURES, "seed": 2026},
        "worm": {"neurons": worm.n, "synapse_edges": int(len(worm.w)), "sensory_inputs": int(len(worm.sensory)),
                 "motor_readouts": int(len(worm.motor)), "inhibitory": int(worm.inhib.sum()), **real_sc,
                 "ic_t_stat": real_sc["ic"] * np.sqrt(sc["n"])},
        "no_brain": {k: float(v[0]) for k, v in nb.items() if k != "n"},
        "nulls": {g: {"count": int(len(d["ic"])),
                      "ic": {q: float(np.percentile(d["ic"], q)) for q in (5, 50, 95)},
                      "sharpe_net": {q: float(np.percentile(d["sharpe_net"], q)) for q in (5, 50, 95)},
                      "real_pctile_ic": pct(real_sc["ic"], d["ic"]),
                      "real_pctile_sharpe_net": pct(real_sc["sharpe_net"], d["sharpe_net"])}
                  for g, d in dist.items() if g != "real"},
        "by_period": by_period,
        "stages": stages,
        "species": species,
        "human_rules": rules,
    }
    with open(os.path.join(ROOT, "docs", "worm_results.json"), "w") as f:
        json.dump(res, f, indent=1)
    np.savez_compressed(os.path.join(OUT, "worm_run.npz"),
                        **{f"{g}_{k}": v for g, d in dist.items() for k, v in d.items()},
                        **{f"species_{k}_{m}": v[m] for k, v in sp_dist.items() for m in v},
                        activity=full, positions=B.positions(worm), sensory=worm.sensory, motor=worm.motor,
                        pre=worm.pre, post=worm.post, w=worm.w, inhib=worm.inhib,
                        activity_dates=np.array([str(d.date()) for d in dates[a0:a0 + ACTIVITY[1]]]),
                        position_sign=np.sign(pred[a0:a0 + ACTIVITY[1], 0]))
    print(json.dumps({"worm": res["worm"], "no_brain": res["no_brain"],
                      "nulls": {g: {k: v[k] for k in ("real_pctile_ic", "real_pctile_sharpe_net")}
                                for g, v in res["nulls"].items()}}, indent=1))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
