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
import scipy.sparse.linalg as spla

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "worm")
# Witvliet et al. (2021) datasets 1-8, hours after hatching
STAGES = [("L1", 0), ("L1", 5), ("L1", 8), ("L1", 16), ("L2", 23), ("L3", 27), ("Adult", 50), ("Adult", 50)]


class Brain:
    """neurons: names; pre/post/w: edge list; sensory/motor: node indices that receive the market / are read out;
    inhib: boolean per node (presynaptic sign)."""

    def __init__(self, neurons, pre, post, w, sensory, motor, inhib, name):
        self.neurons = list(neurons)
        self.pre, self.post, self.w = np.asarray(pre), np.asarray(post), np.asarray(w, float)
        self.sensory, self.motor = np.asarray(sensory), np.asarray(motor)
        self.inhib = np.asarray(inhib, bool)
        self.name = name

    @classmethod
    def from_meta(cls, neurons, pre, post, w, meta, name):
        """Roles and transmitters from the OpenWorm neuron table (C. elegans)."""
        roles = [set(meta[n][1]) if n in meta else set() for n in neurons]
        sensory = [i for i, r in enumerate(roles) if "sensory" in r]
        motor = [i for i, r in enumerate(roles) if "motor" in r]
        inhib = [("GABA" in meta[n][3]) if n in meta else False for n in neurons]
        return cls(neurons, pre, post, w, sensory, motor, inhib, name)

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
        if self.n <= 600:
            r = np.max(np.abs(np.linalg.eigvals(W.toarray())))
        else:                                           # large brains: leading eigenvalue only
            r = np.max(np.abs(spla.eigs(W, k=1, which="LM", return_eigenvectors=False, maxiter=5000, tol=1e-6)))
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
    return Brain.from_meta(neurons, e.pre.map(idx), e.post.map(idx), e.synapses, meta, name)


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


def fly_larva():
    """Winding et al. (2023) whole-brain connectome of a first-instar Drosophila larva: 2,952 neurons, all synapse types
    summed (all-all matrix, rows presynaptic). Input: the 430 sensory neurons. Readout: the 346 descending neurons to the
    nerve cord and to the suboesophageal zone (DN-VNC, DN-SEZ), the brain's motor commands. The data carry no transmitter signs,
    so every connection is excitatory."""
    d = os.path.join(RAW, "fly_larva")
    m = pd.read_csv(os.path.join(d, "all-all_connectivity_matrix.csv"), index_col=0)
    ids = [int(c) for c in m.columns]
    a = pd.read_csv(os.path.join(d, "annotations.csv"))
    cell = {}
    for side in ("left_id", "right_id"):
        for i, t in zip(a[side], a.celltype):
            if str(i) != "no pair":
                cell[int(i)] = t
    A = m.to_numpy()
    pre, post = np.nonzero(A)
    sensory = [k for k, i in enumerate(ids) if cell.get(i) == "sensory"]
    motor = [k for k, i in enumerate(ids) if cell.get(i) in ("DN-VNC", "DN-SEZ")]
    keep = pre != post
    return Brain([str(i) for i in ids], pre[keep], post[keep], A[pre, post][keep], sensory, motor,
                 np.zeros(len(ids), bool), "fruit fly larva (Winding 2023)")


def human():
    """Group-average human structural connectome from the Human Connectome Project (diffusion MRI tractography, 207
    adults), as distributed with the ENIGMA Toolbox: 400 cortical regions (Schaefer parcellation) plus 14 subcortical
    regions. Nodes are brain regions of millions of neurons each, not neurons, and links are undirected fibre bundles.
    Input: visual cortex (the 61 Vis regions: reading the screen). Readout: somatomotor cortex (the 77 SomMot regions: the
    hand that places the trade). No signs; every link is excitatory."""
    d = os.path.join(RAW, "human")
    A = np.loadtxt(os.path.join(d, "strucMatrix_with_sctx_schaefer_400.csv"), delimiter=",")
    labels = open(os.path.join(d, "strucLabels_with_sctx_schaefer_400.csv")).read().strip().split(",")
    net = [x.split("_")[2] if x.startswith("7Networks") else "subcortex" for x in labels]
    pre, post = np.nonzero(np.triu(A, 1) + np.triu(A, 1).T)
    sensory = [i for i, n in enumerate(net) if n == "Vis"]
    motor = [i for i, n in enumerate(net) if n == "SomMot"]
    return Brain(labels, pre, post, A[pre, post], sensory, motor, np.zeros(len(labels), bool),
                 "human (HCP, 414 regions)")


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
