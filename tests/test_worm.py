"""Worm-brain experiment: null brains keep what they claim to keep, and no prediction can see its own target."""
import numpy as np
import pandas as pd

from worm import brain as B
from worm import reservoir as R


def toy_brain(n=40, m=200, seed=0):
    rng = np.random.default_rng(seed)
    names = [f"N{i}" for i in range(n)]
    meta = {nm: [None, ["sensory"] if i < 10 else (["motor"] if i >= 30 else ["interneuron"]), [],
                 ["GABA"] if i % 7 == 0 else ["Acetylcholine"]] for i, nm in enumerate(names)}
    flat = rng.choice([i for i in range(n * n) if i // n != i % n], m, replace=False)
    return B.Brain.from_meta(names, flat // n, flat % n, rng.integers(1, 10, m), meta, "toy")


def toy_prices(T=1400, seed=1):
    rng = np.random.default_rng(seed)
    r = rng.normal(0, 0.01, (T, 3))
    px = pd.DataFrame(100 * np.exp(r.cumsum(0)), columns=["V", "MA", "SPY"],
                      index=pd.bdate_range("2015-01-01", periods=T))
    return px


def test_configuration_keeps_every_degree():
    b = toy_brain()
    pre, post, w = B.configuration(b, np.random.default_rng(3))
    assert (pre != post).all()
    assert (np.bincount(pre, minlength=b.n) == np.bincount(b.pre, minlength=b.n)).all()
    assert (np.bincount(post, minlength=b.n) == np.bincount(b.post, minlength=b.n)).all()
    assert sorted(w) == sorted(b.w)


def test_random_graph_keeps_size_and_weights():
    b = toy_brain()
    pre, post, w = B.random_graph(b, np.random.default_rng(4))
    assert len(pre) == len(b.pre) and (pre != post).all()
    assert len(set(zip(pre, post))) == len(pre)
    assert sorted(w) == sorted(b.w)


def test_shuffled_roles_keep_counts_and_overlap():
    b = toy_brain()
    s, m = B.shuffled_roles(b, np.random.default_rng(5))
    assert len(s) == len(b.sensory) and len(m) == len(b.motor)
    assert len(set(s) & set(m)) == len(set(b.sensory) & set(b.motor))


def test_spectral_radius_is_fixed():
    b = toy_brain()
    W = b.matrix(0.9).toarray()
    assert abs(np.max(np.abs(np.linalg.eigvals(W))) - 0.9) < 1e-9


def test_features_use_only_the_past():
    px = toy_prices()
    X, y, _ = R.features(px)
    cut = 900
    px2 = px.copy()
    px2.iloc[cut + 1:] *= np.exp(np.random.default_rng(9).normal(0, 0.05, (len(px) - cut - 1, 3))).cumprod(0)
    X2, y2, _ = R.features(px2)
    assert np.allclose(X[:cut + 1], X2[:cut + 1])
    assert np.allclose(y[:cut - 1], y2[:cut - 1])        # y[t] is the move from close t+1 to close t+2


def test_predictions_cannot_see_their_targets():
    """Scrambling every target from session k onward must leave the prediction made at k unchanged."""
    px = toy_prices()
    X, y, _ = R.features(px)
    b = toy_brain()
    S, _ = R.simulate([b.matrix(R.RHO)], [R.input_weights(b.n, b.sensory)], [b.motor], X)
    p1, _ = R.walk_forward(S, y)
    k = R.START + R.TRAIN + R.STEP                       # first session of the second test block
    y2 = y.copy()
    y2[k - 2:] = np.random.default_rng(7).normal(0, 1, len(y) - k + 2)
    p2, _ = R.walk_forward(S, y2)
    assert np.allclose(p1[:k + R.STEP, 0], p2[:k + R.STEP, 0], equal_nan=True)
