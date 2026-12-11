"""C. elegans wiring diagrams as reservoir weight matrices, plus the null brains they are tested against.

A brain is a list of neurons, a directed weighted edge list (pre -> post, synapse count) and each neuron's role. Conventions:
- chemical synapses are directed; their sign comes from the presynaptic neuron (GABAergic = inhibitory, everything else
  excitatory; a simplification, since glutamate and acetylcholine can also inhibit through some receptors)
- gap junctions (electrical) are entered in both directions with positive sign
- the weight matrix is W[post, pre], rescaled to a fixed spectral radius so every brain, real or null, runs at the same gain
"""
import json
import os

import numpy as np
import pandas as pd
import scipy.sparse as sp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "worm")
# Witvliet et al. (2021) datasets 1-8, hours after hatching
STAGES = [("L1", 0), ("L1", 5), ("L1", 8), ("L1", 16), ("L2", 23), ("L3", 27), ("Adult", 50), ("Adult", 50)]


class Brain:
    def __init__(self, neurons, pre, post, w, meta, name):
        self.neurons = list(neurons)
        self.idx = {n: i for i, n in enumerate(self.neurons)}
        self.pre, self.post, self.w = np.asarray(pre), np.asarray(post), np.asarray(w, float)
        self.name = name
        roles = [set(meta[n][1]) if n in meta else set() for n in self.neurons]
        self.sensory = np.array([i for i, r in enumerate(roles) if "sensory" in r])
        self.motor = np.array([i for i, r in enumerate(roles) if "motor" in r])
        self.inhib = np.array([("GABA" in meta[n][3]) if n in meta else False for n in self.neurons])

    @property
    def n(self):
        return len(self.neurons)

    def matrix(self, rho=0.9, pre=None, post=None, w=None, inhib=None):
        pre = self.pre if pre is None else pre
        post = self.post if post is None else post
        w = self.w if w is None else w
        inhib = self.inhib if inhib is None else inhib
        sign = np.where(inhib[pre], -1.0, 1.0)
        W = sp.coo_matrix((w * sign, (post, pre)), shape=(self.n, self.n)).tocsr()
        W.sum_duplicates()
        r = np.max(np.abs(np.linalg.eigvals(W.toarray())))
        return (W * (rho / r)).tocsr()


def _meta():
    return json.load(open(os.path.join(RAW, "owmeta_cache.json")))["neuron_info"]


def _from_edges(df, name):
    """df columns pre, post, type ('chemical' or 'electrical'), synapses."""
    meta = _meta()
    for c in ("pre", "post"):                           # the edge list writes VA01 where owmeta writes VA1
        df[c] = df[c].str.replace(r"^([A-Z]+)0(\d)$", r"\1\2", regex=True)
    df = df[df.pre.isin(meta) & df.post.isin(meta) & (df.pre != df.post)].copy()
    chem = df[df.type == "chemical"][["pre", "post", "synapses"]]
    gap = df[df.type == "electrical"][["pre", "post", "synapses"]]
    gap = pd.concat([gap, gap.rename(columns={"pre": "post", "post": "pre"})])
    gap = gap.groupby(["pre", "post"], as_index=False).synapses.max()
    e = pd.concat([chem, gap]).groupby(["pre", "post"], as_index=False).synapses.sum()
    neurons = sorted(set(e.pre) | set(e.post))
    idx = {n: i for i, n in enumerate(neurons)}
    return Brain(neurons, e.pre.map(idx), e.post.map(idx), e.synapses, meta, name)


def adult():
    """Cook et al. (2019) whole-animal hermaphrodite connectome."""
    e = pd.read_csv(os.path.join(RAW, "herm_full_edgelist.csv"), skipinitialspace=True)
    e.columns = [c.strip() for c in e.columns]
    df = pd.DataFrame({"pre": e.Source.str.strip(), "post": e.Target.str.strip(),
                       "type": e.Type.str.strip(), "synapses": e.Weight})
    return _from_edges(df, "adult (Cook 2019)")


def stage(i):
    """Witvliet et al. (2021) brain (nerve ring) connectome, dataset i = 1..8."""
    df = pd.read_excel(os.path.join(RAW, f"witvliet_2020_{i}.xlsx"))
    df = df.rename(columns=str.strip)
    df["pre"], df["post"], df["type"] = df.pre.str.strip(), df.post.str.strip(), df.type.str.strip()
    lab, h = STAGES[i - 1]
    return _from_edges(df, f"{lab} {h}h")


def positions(brain):
    p = pd.read_csv(os.path.join(RAW, "soma_positions.csv")).set_index("neuron")
    return p.loc[brain.neurons, ["x", "y", "z"]].to_numpy()


# ---------------------------------------------------------------- null brains
def configuration(brain, rng):
    """Same out-degree and in-degree for every neuron (presynaptic ends kept, postsynaptic ends shuffled), same weights.
    Self-loops are resampled; the few duplicate edges that remain are summed."""
    pre, post = brain.pre, rng.permutation(brain.post)
    for i in np.flatnonzero(post == pre):                # swap each self-loop's target with a random edge's
        while post[i] == pre[i]:
            j = rng.integers(len(post))
            if post[i] != pre[j] and post[j] != pre[i]:
                post[i], post[j] = post[j], post[i]
    return pre, post, brain.w


def random_graph(brain, rng):
    """Same number of neurons, edges and synapse weights; wiring uniformly random (Erdos-Renyi style)."""
    n, m = brain.n, len(brain.w)
    flat = rng.choice(n * n, m, replace=False)
    pre, post = flat // n, flat % n
    keep = pre != post
    while not keep.all():
        flat[~keep] = rng.choice(n * n, (~keep).sum())
        pre, post = flat // n, flat % n
        keep = pre != post
    return pre, post, rng.permutation(brain.w)


def shuffled_roles(brain, rng):
    """Real wiring, but which neurons receive the market and which are read out is relabelled at random (same counts and
    the same overlap between the two sets)."""
    perm = rng.permutation(brain.n)
    return perm[brain.sensory], perm[brain.motor]
