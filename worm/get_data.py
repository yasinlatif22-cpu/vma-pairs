"""Download the inputs for the worm-brain experiment into data/raw/worm/ (git-ignored).

Connectome and neuron metadata come from OpenWorm, pinned to fixed commits so the wiring cannot change under the study:
- Cook et al. (2019) whole-animal hermaphrodite connectome, edge list (openworm/c302)
- Witvliet et al. (2021) brain connectomes at eight developmental stages, L1 to adult (openworm/c302)
- neuron roles (sensory / interneuron / motor) and neurotransmitters, exported from owmeta (openworm/c302)
- soma positions from the 3D cell models in openworm/CElegansNeuroML
- Winding et al. (2023) fruit fly larva connectome (Science supplementary data, mirrored by brain-networks)
- the Human Connectome Project group-average structural connectome distributed with the ENIGMA Toolbox (MICA-MNI)

Prices are daily adjusted closes for V, MA and SPY from Yahoo Finance via yfinance. They stay in data/raw/worm/ and are never
committed. Pass --prices FILE to use your own CSV with columns date,V,MA,SPY instead.

    python worm/get_data.py
"""
import argparse
import json
import os
import re
import shutil
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "worm")
C302 = "https://raw.githubusercontent.com/openworm/c302/d542a44bf2662f79e0ad23342a959a181a920877/c302/data/"
NML = ("https://raw.githubusercontent.com/openworm/CElegansNeuroML/b36380a36d2a6dda0f03c946c433524b25ea2268/"
       "CElegans/generatedNeuroML2/")
FILES = ["herm_full_edgelist.csv", "owmeta_cache.json"] + [f"witvliet_2020_{i}.xlsx" for i in range(1, 9)]
FLY = ("https://raw.githubusercontent.com/brain-networks/larval-drosophila-connectome/"
       "15e065f5c29f08c96ccd64ea8fe0f51510629009/Supplementary-Data-S1.zip")
HUMAN = ("https://raw.githubusercontent.com/MICA-MNI/ENIGMA/b08974b55243060cbc1fad12c87048037446e8f7/"
         "enigmatoolbox/datasets/matrices/hcp_connectivity/")
HUMAN_FILES = ["strucMatrix_with_sctx_schaefer_400.csv", "strucLabels_with_sctx_schaefer_400.csv"]


def fetch(url, path):
    if not os.path.exists(path):
        with urllib.request.urlopen(url, timeout=60) as r, open(path, "wb") as f:
            shutil.copyfileobj(r, f)


def positions():
    """Soma centre of every neuron, from the first segment of its NeuroML cell model (micrometres)."""
    path = os.path.join(OUT, "soma_positions.csv")
    if os.path.exists(path):
        return
    neurons = sorted(json.load(open(os.path.join(OUT, "owmeta_cache.json")))["neuron_info"])
    rows = []
    for n in neurons:
        with urllib.request.urlopen(NML + f"{n}.cell.nml", timeout=60) as r:
            txt = r.read().decode()
        m = re.search(r'<segment id="0".*?<proximal x="([-\d.eE]+)" y="([-\d.eE]+)" z="([-\d.eE]+)"', txt, re.S)
        rows.append(f"{n},{m.group(1)},{m.group(2)},{m.group(3)}")
    with open(path, "w") as f:
        f.write("neuron,x,y,z\n" + "\n".join(rows) + "\n")


def fly_larva():
    """Winding et al. (2023) Supplementary Data S1, as mirrored by brain-networks/larval-drosophila-connectome."""
    import zipfile
    d = os.path.join(OUT, "fly_larva")
    os.makedirs(d, exist_ok=True)
    z = os.path.join(d, "Supplementary-Data-S1.zip")
    fetch(FLY, z)
    with zipfile.ZipFile(z) as f:
        for name in ("all-all_connectivity_matrix.csv", "annotations.csv"):
            with f.open(f"Supplementary-Data-S1/{name}") as src, open(os.path.join(d, name), "wb") as dst:
                shutil.copyfileobj(src, dst)


def human():
    """HCP group-average structural connectivity from the ENIGMA Toolbox."""
    d = os.path.join(OUT, "human")
    os.makedirs(d, exist_ok=True)
    for f in HUMAN_FILES:
        fetch(HUMAN + f, os.path.join(d, f))


def prices(src):
    path = os.path.join(OUT, "prices.csv")
    if src:
        shutil.copyfile(src, path)
        return
    if os.path.exists(path):
        return
    import yfinance as yf
    px = yf.download(["V", "MA", "SPY"], start="2010-01-01", auto_adjust=True, progress=False)["Close"]
    px = px[["V", "MA", "SPY"]].dropna()
    px.index.name = "date"
    px.to_csv(path, float_format="%.6f")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", help="CSV with columns date,V,MA,SPY (adjusted closes) to use instead of yfinance")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    for f in FILES:
        fetch(C302 + f, os.path.join(OUT, f))
    positions()
    fly_larva()
    human()
    prices(a.prices)
    print("inputs ready in", OUT)


if __name__ == "__main__":
    main()
