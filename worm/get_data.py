"""Download the inputs for the worm-brain experiment into data/raw/worm/ (git-ignored).

Connectome and neuron metadata come from OpenWorm, pinned to fixed commits so the wiring cannot change under the study:
- Cook et al. (2019) whole-animal hermaphrodite connectome, edge list (openworm/c302)
- Witvliet et al. (2021) brain connectomes at eight developmental stages, L1 to adult (openworm/c302)
- neuron roles (sensory / interneuron / motor) and neurotransmitters, exported from owmeta (openworm/c302)
- soma positions from the 3D cell models in openworm/CElegansNeuroML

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
    prices(a.prices)
    print("inputs ready in", OUT)


if __name__ == "__main__":
    main()
