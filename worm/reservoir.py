"""Market features in, worm brain in the middle, linear readout out.

Every day t the sensory neurons receive six standardized features of the V/MA spread. The brain's state evolves as a leaky
tanh network (an echo-state reservoir) whose recurrent weights are the wiring diagram. A ridge regression on the motor
neurons' states predicts the spread return from close t+1 to close t+2: the decision is made at close t and the position is
entered at the next close, so nothing in a prediction can see its own target. The readout is refitted every 63 sessions on
the previous 756 sessions only (walk-forward).
"""
import numpy as np
import pandas as pd
import scipy.sparse as sp

# Fixed before any result was seen; none of these were tuned.
LEAK, RHO, IN_SCALE, ALPHA = 0.5, 0.9, 1.0, 100.0
TRAIN, STEP, START = 756, 63, 300          # sessions
COST_BPS = 2.0                             # per leg, per unit of position change
FEATURES = ["spread_1d", "spread_5d", "spread_20d", "spread_z60", "spy_1d", "spread_vol20"]


def features(px):
    """px: DataFrame indexed by date with adjusted closes V, MA, SPY. Returns standardized features X (T x 6), the target
    y (T,), dates. Every feature at t uses data up to close t; standardization uses the trailing 252 sessions only."""
    lv, lm, ls = np.log(px.V), np.log(px.MA), np.log(px.SPY)
    r = lv.diff() - lm.diff()                           # dollar-neutral spread return: long $1 V, short $1 MA
    spread = lv - lm
    f = pd.DataFrame({
        "spread_1d": r,
        "spread_5d": r.rolling(5).sum(),
        "spread_20d": r.rolling(20).sum(),
        "spread_z60": (spread - spread.rolling(60).mean()) / spread.rolling(60).std(),
        "spy_1d": ls.diff(),
        "spread_vol20": r.rolling(20).std(),
    })
    z = (f - f.rolling(252).mean()) / f.rolling(252).std()
    z = z.clip(-4, 4).fillna(0.0)
    y = r.shift(-2)                                     # close t+1 -> close t+2
    return z.to_numpy(float), y.to_numpy(float), px.index


def input_weights(n, sensory, seed=0):
    """Each sensory neuron gets a fixed random mix of the six features; other neurons get no direct input."""
    rng = np.random.default_rng(seed)
    Win = np.zeros((n, len(FEATURES)))
    Win[sensory] = rng.normal(0, IN_SCALE / np.sqrt(len(FEATURES)), (len(sensory), len(FEATURES)))
    return Win


def simulate(Ws, Wins, readouts, X, keep_full=None):
    """Run R brains of equal size side by side (block-diagonal). Returns readout states (T, R, M) as float32, and if
    keep_full=(i, t0, t1) the full state of brain i over sessions t0..t1."""
    R, n = len(Ws), Ws[0].shape[0]
    Wbd = sp.block_diag(Ws, format="csr")
    Win = np.vstack(Wins)                               # (R*n, F)
    ridx = np.concatenate([r * n + np.asarray(ro) for r, ro in enumerate(readouts)])
    M = len(readouts[0])
    T = X.shape[0]
    out = np.empty((T, R * M), np.float32)
    full = []
    x = np.zeros(R * n)
    for t in range(T):
        x = (1 - LEAK) * x + LEAK * np.tanh(Wbd @ x + Win @ X[t])
        out[t] = x[ridx]
        if keep_full and keep_full[1] <= t < keep_full[2]:
            full.append(x[keep_full[0] * n:(keep_full[0] + 1) * n].copy())
    return out.reshape(T, R, M), (np.array(full) if keep_full else None)


def walk_forward(S, y):
    """S: (T, R, M) states, y: (T,). Ridge readouts refitted every STEP sessions on the prior TRAIN sessions whose targets
    were already known. Returns out-of-sample predictions (T, R) (NaN before the first test block) and the test mask."""
    T, R, M = S.shape
    SR = np.ascontiguousarray(S.transpose(1, 0, 2), dtype=np.float64)   # (R, T, M)
    pred = np.full((T, R), np.nan)
    first = START + TRAIN
    for k in range(first, T, STEP):
        tr = np.arange(k - TRAIN, k - 2)                  # target of row t is known at close t+2 <= k
        te = np.arange(k, min(k + STEP, T))
        tr = tr[~np.isnan(y[tr])]
        Xtr = SR[:, tr]                                   # (R, n, M)
        mu, sd = Xtr.mean(1, keepdims=True), Xtr.std(1, keepdims=True) + 1e-8
        Xtr = (Xtr - mu) / sd
        yc = y[tr] - y[tr].mean()
        A = Xtr.transpose(0, 2, 1) @ Xtr + ALPHA * np.eye(M)
        b = Xtr.transpose(0, 2, 1) @ yc                   # (R, M)
        beta = np.linalg.solve(A, b[..., None])[..., 0]
        Xte = (SR[:, te] - mu) / sd                       # (R, m, M)
        pred[te] = (Xte @ beta[..., None])[..., 0].T + y[tr].mean()
    mask = ~np.isnan(pred[:, 0]) & ~np.isnan(y)
    return pred, mask


def score(pred, y, mask):
    """Out-of-sample statistics for each of R prediction columns: information coefficient (Pearson correlation of
    prediction with realized spread return), hit rate, and annualized Sharpe of trading sign(prediction), gross and net of
    COST_BPS per leg per unit of position change."""
    p, yy = pred[mask], y[mask][:, None]
    pc, yc = p - p.mean(0), yy - yy.mean()
    ic = (pc * yc).sum(0) / np.sqrt((pc ** 2).sum(0) * (yc ** 2).sum())
    pos = np.sign(p)
    hit = (pos == np.sign(yy)).mean(0)
    g = pos * yy
    turn = np.abs(np.diff(pos, axis=0, prepend=0))
    net = g - turn * 2 * COST_BPS / 1e4
    sh = lambda a: a.mean(0) / a.std(0) * np.sqrt(252)
    return {"ic": ic, "hit": hit, "sharpe_gross": sh(g), "sharpe_net": sh(net), "turnover": turn.mean(0),
            "n": int(mask.sum())}


def human_rules(px):
    """Two rules a person would write, scored exactly like the brains: bet that the spread reverts (sign of minus its
    60-day z-score) or that it trends (sign of its 20-day return). Each uses closes up to t only."""
    lv, lm = np.log(px.V), np.log(px.MA)
    spread = lv - lm
    z = (spread - spread.rolling(60).mean()) / spread.rolling(60).std()
    mom = (lv.diff() - lm.diff()).rolling(20).sum()
    return {"reversion": (-z).fillna(0).to_numpy(), "momentum": mom.fillna(0).to_numpy()}
