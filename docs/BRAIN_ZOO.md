# Brain Zoo: is a human brain the best shape for investing?

**Status: open project. Three species tested: a worm, a fruit fly larva and a human.**

Every trading strategy in this repository was designed by a human brain. Humans are good at stories, analogies and long-range
planning, and are known to be bad at some things markets punish: loss aversion, overconfidence, seeing patterns in noise.
Other nervous systems solve different problems with different wiring. A worm finds food with 300 neurons. A fruit fly steers
through wind with about 140,000. Ant colonies and bee swarms make group decisions with no brain in charge.

So the question this project keeps open is: **does the shape of a brain matter for reading markets, and is ours the best
shape?** The test is the same for every organism: put its real wiring diagram (or a model of how it decides) in front of the
same market data, read a trade out of it, and compare it with fake brains of the same size. If wiring matters, real brains
should beat their fakes. If they don't, the lesson is about markets and models rather than about animals.

## Specimen 01: *C. elegans* (done)

![A worm's nervous system, 300 neurons at their real positions, lighting up as it trades Visa against Mastercard in early 2020](img/worm_brain.gif)

**Setup.** The adult hermaphrodite connectome (Cook et al. 2019; 300 neurons, 5,044 connections, synapse counts as weights,
GABAergic neurons inhibitory) is used as the recurrent weights of an echo-state reservoir. Each day its 111 sensory neurons
receive six standardized features of the V/MA spread (1-, 5- and 20-day spread return, 60-day z-score, S&P 500 return,
20-day spread volatility). A ridge regression on its 147 motor neurons predicts the spread's move from the next close to the
close after, refitted every 63 sessions on the prior 756 (walk-forward). The trade is long V / short MA or the reverse, by
the sign of the prediction. All settings were fixed before the first run and not tuned (`worm/reservoir.py`). Out-of-sample
test: 17 March 2014 to 8 December 2026, 3,203 sessions. Prices are Yahoo Finance adjusted closes, not the CRSP data used in
the main study, and are not committed.

**Fake brains.** 500 rewirings that keep every neuron's number of inputs and outputs; 500 random graphs with the same
neurons, connection count and weights; 200 copies of the real wiring with sensory and motor labels shuffled; and a "no brain"
ridge regression on the six features directly.

![The real worm against 1,200 null brains](img/worm_vs_nulls.png)

| | IC | net Sharpe (2 bp per leg) | real worm beats |
|---|---|---|---|
| real worm | 0.052 (t 2.9) | 0.35 | |
| rewired, same degrees (median of 500) | 0.061 | 0.32 | 0.4% on IC, 58% on Sharpe |
| random wiring (median of 500) | 0.056 | 0.31 | 18% on IC, 65% on Sharpe |
| real wiring, roles shuffled (median of 200) | 0.055 | 0.21 | 25% on IC, 82% on Sharpe |
| no brain | 0.043 | -0.30 | |

**What it shows.**
1. **Any brain beats no brain, and the worm's own wiring adds nothing.** Every reservoir, real or fake, has an IC near 0.05-0.06
   and a better net Sharpe than the plain regression, mostly because its predictions flip sign less often (on 24% of days
   against 37%). The worm's specific wiring does not help: on IC it is worse than 99.6% of its degree-matched rewirings.
2. **The edge, such as it is, lives in one period.** Real-worm net Sharpe is -0.01 in 2014-2017, 0.80 in 2018-2022 and 0.02
   in 2023-2026. A strategy that works only in the years containing March 2020 is not established.
3. **The older the worm, the worse its wiring trades.** The brain (nerve ring) connectomes of Witvliet et al. (2021) at eight
   ages, each against 100 rewirings of itself:

![The real brain's rank against its rewirings at eight ages](img/worm_growing_up.png)

| age | L1 0h | L1 5h | L1 8h | L1 16h | L2 23h | L3 27h | adult 50h | adult 50h |
|---|---|---|---|---|---|---|---|---|
| neurons | 161 | 162 | 162 | 168 | 174 | 175 | 180 | 180 |
| real brain beats ... of its rewirings (IC) | 42% | 58% | 52% | 11% | 6% | 1% | 1% | 0% |

A newborn's wiring is indistinguishable from random. As the brain matures it becomes worse than almost every rewiring of
itself, and the two adult animals agree. One reading: development builds structure for the worm's own jobs (smell, touch,
turning), and that structure is a worse general-purpose feature generator than random wiring. A quick check of the
dimensionality of the motor-neuron activity did not explain the pattern, so the mechanism is open. This trend was noticed
after the run, so treat it as a hypothesis to test on new data, not a finding.

**Limits.** One pair, one feature set, one set of reservoir settings; a 2 bp-per-leg cost with no market impact; the sign
convention for synapses (only GABA inhibitory) is a simplification; gap junctions are treated as positive directed links in
the null brains; percentiles are against 100-500 nulls, so the smallest are coarse.

## Specimens 02 and 03: fruit fly larva and human

Same market, same six inputs, same readout model, dates and costs. Each brain is tested only against fake versions of
itself (200 rewirings that keep every node's number of connections, and 200 random graphs), because raw scores are not
comparable across brains of different sizes. The question for each species is the same: does its real wiring beat its
fakes?

- **Fruit fly larva** (Winding et al. 2023): the first complete insect brain, 2,952 neurons and 110,140 connections.
  The market enters through its 430 sensory neurons and the trade is read from its 346 descending neurons, the brain's
  commands to the body. The data carry no transmitter signs, so every connection is excitatory.
- **Human** (Human Connectome Project, group average of 207 adults, via the ENIGMA Toolbox): no human brain has been mapped
  neuron by neuron, so this is the wiring between 414 brain regions measured by diffusion MRI (400 cortical regions in the
  Schaefer parcellation plus 14 subcortical), each region holding millions of neurons. The market enters through visual
  cortex (61 regions: reading the screen) and the trade is read from somatomotor cortex (77 regions: the hand that places
  it). Links are undirected and unsigned.

![Worm, fruit fly larva and human brains ranked against their own fake brains](img/worm_species.png)

| | nodes | IC | net Sharpe | real brain beats ... of its rewirings | ... of its random graphs |
|---|---|---|---|---|---|
| worm | 300 neurons | 0.052 | 0.35 | 0.5% | 12% |
| fruit fly larva | 2,952 neurons | 0.022 | -0.04 | 80% | 62% |
| human | 414 regions | 0.034 | 0.24 | 92% | 86% |

**What it shows.** The ranking runs in order of the animal's complexity: the worm's wiring is worse than almost all of its fakes,
the fly's is above the middle, and the human brain's beats 92% of its rewirings and
86% of its random graphs. That is the most suggestive result in Brain Zoo so far, and it is
still **not evidence**: none of the three clears the 95% bar, three species is a tiny sample, and the human brain is measured
at a completely different scale (regions, not neurons) with different input and output choices. Read it as a pattern worth
testing, not as "human brains are wired for markets".

**A human mind, no brain model.** Two rules a person would write, scored the same way: bet that the spread reverts (minus
its 60-day z-score) has IC 0.035 and net Sharpe -0.09; bet that it trends
(its 20-day move) has IC -0.039 and net Sharpe -0.44. The simple reversion
idea carries about as much information as the human connectome reservoir, but the reservoir turns it into a better trade
after costs (0.24 against -0.09).

## Next specimens (open)

| specimen | why it is interesting | data |
|---|---|---|
| adult fruit fly | about 140,000 neurons; dedicated circuits for motion, navigation, memory | FlyWire, Dorkenwald et al. 2024, *Nature* |
| sea squirt larva | 177 neurons; a chordate, our distant relative | Ryan et al. 2016, *eLife* |
| mouse visual cortex | a cubic millimetre of mammal cortex, closest to a human sample | MICrONS consortium 2025, *Nature* |
| human cortex, neuron level | a cubic millimetre of human temporal cortex, about 57,000 cells | Shapson-Coe et al. 2024, *Science* |

Not every way of thinking is a wiring diagram. These are models of how a group or an unusual body decides, and would be
tested the same way:

| organism | how it decides | as a trader |
|---|---|---|
| ant colony | pheromone trails that strengthen with use and evaporate | trend following with built-in forgetting |
| honeybee swarm | scouts recruit for options until one reaches a quorum | many weak signals vote; trade only at agreement |
| slime mould (*Physarum*) | tubes that carry flow thicken, idle tubes die | reinforce what paid, prune what did not |
| octopus | most neurons in the arms, which act semi-independently | an ensemble of small local models |
| human | stories, loss aversion, overconfidence | the rules in this repository, written by a person |

**What would count as an answer.** A real brain (or decision model) that beats its own null brains on a pre-registered test,
on data it has never seen, after costs, on more than one market. Until then the honest answer to "is our brain the best for
investing?" is: we don't know. One worm says wiring alone is not the edge; a fly and a human hint that more complex wiring
ranks higher against its fakes, short of the bar for evidence.

## Reproduce
```bash
pip install -r requirements-worm.txt
python worm/get_data.py          # connectomes from OpenWorm (pinned commits) and prices from Yahoo, into data/raw/worm/
python worm/run_worm.py          # about 10 minutes; writes docs/worm_results.json and results_worm/
python worm/make_worm_figures.py # docs/img/worm_*.png and worm_brain.gif
python -m pytest tests/test_worm.py
```

**Sources.** Cook et al. (2019), *Nature* 571:63-71 (whole-animal connectome); Witvliet et al. (2021), *Nature* 596:257-261
(eight developmental stages); OpenWorm `c302` and `CElegansNeuroML` (data files, neuron roles and soma positions); Winding et
al. (2023), *Science* 379:eadd9330 (fruit fly larva connectome, mirrored by `brain-networks/larval-drosophila-connectome`);
Human Connectome Project (Van Essen et al. 2013) structural connectivity as distributed with the ENIGMA Toolbox (Larivière
et al. 2021, *Nature Methods*), Schaefer et al. (2018) parcellation; Yahoo Finance (prices).
