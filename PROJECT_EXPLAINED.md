# Q-Learning Based RACH Parameter Optimization for NB-IoT Non-Terrestrial Networks — Explained Simply

**Team:** Kashish Bhutia (2023KUEC2040), Ketan Arora (2023KUEC2054), Patel Purvil Pravinkumar (2023KUEC2055), Atharva Khokale (2023KUEC2053)
**Supervisor:** Dr. Parikshit Kishor Singh, Dept. of ECE, IIIT Kota

This note explains the whole project in plain language. Figure and table numbers match the conference paper (`conference_paper_final.pdf`). The code and result files are in `nbiot_ntn_qlearning/`.

---

## 1. Quick glossary

| Term | Meaning |
|---|---|
| **NB-IoT** | Narrowband IoT: a low-power cellular standard for small devices such as smart meters |
| **NTN** | Non-Terrestrial Network: the base station is on a satellite, not on a tower |
| **LEO** | Low Earth Orbit (here about 577 km); the satellite passes overhead in a few minutes |
| **RACH / NPRACH** | (Narrowband) Random-Access Channel: the first "knock on the door" a device sends to connect |
| **Preamble** | The short signal a device sends on one of the NPRACH subcarriers to ask for access |
| **Barring factor *p*** | Chance that a device is allowed to try now; otherwise it waits (crowd control) |
| **Backoff Indicator (BI)** | After a failed try, the device waits a random time up to BI before trying again |
| **Repetitions / CE level** | Weak devices repeat their preamble many times so the satellite can hear them. Three coverage-enhancement (CE) levels use 2–128 repetitions |
| **Msg3** | The third message of the access procedure; it is lost if the device's timing is wrong |
| **Stale GNSS** | A device whose GPS fix is old, so it pre-corrects its timing wrongly |
| **pp** | Percentage points (0.66 → 0.70 is +4 pp) |
| **P<sub>s</sub><sup>≤D</sup>** | Main metric: fraction of meters that connect within the deadline D = 10 s |

---

## 2. Problem statement

Smart meters in remote areas have no terrestrial coverage. Since 3GPP Release 17, an NB-IoT base station can sit on a LEO satellite and serve them. During a satellite pass, however, the link changes a lot:

- The **uplink SNR changes by about 15 dB** between the horizon and overhead.
- The **one-way delay** changes between 1.9 and 6.3 ms, and the **Doppler** reaches ±46 kHz.
- A pass lasts only **6–8 minutes**, and many meters (plus alarm bursts) want access in that window.

Even so, the access settings (**barring, backoff and repetitions**) are still fixed, as in a normal ground cell. A setting that works well overhead fails near the horizon, and the reverse is also true. The result is either too many collisions or wasted airtime and energy.

**Goal:** build a lightweight controller at the satellite base station that **retunes barring, backoff and repetitions every 320 ms** during the pass. It may use only what the base station can actually observe.

---

## 3. Research gaps

| Existing work | What it does | What is missing |
|---|---|---|
| Learning-based access barring and NPRACH tuning (terrestrial) [4]–[8] | RL sets barring or backoff | Assumes a **static channel**; no satellite motion |
| NB-IoT NTN link studies [9]–[12] | Careful delay, Doppler and detection models | Leaves access control at its **defaults** |
| RL for LEO IoT access [13]–[16] | Deep Dyna-Q, multi-agent, SCMA overload | Different problem; no joint control of **barring + backoff + repetitions** |
| Closest works [17], [18] | Analytic barring/RACH period from predicted SNR; adaptive barring and backoff | Do **not learn the repetition profile** together with barring and backoff |
| Collision detection at the satellite [19]–[21] | Detects preamble collisions | Ref. [21] names "collision-type estimation + RL" as an **open direction** |

**Our contribution:** a controller that
1. estimates *why* access attempts fail (collision, missed detection or timeout) from base-station counters only, and
2. uses that cause in a small Q-learning table that **jointly** sets barring, backoff and repetitions.

It is tested on real satellite passes with paired statistics, and the negative results are reported honestly.

---

## 4. Methodology

### 4.1 System model (Section II of the paper)

**Orbit.** Four real Sateliot satellites (TLE data) are propagated with SGP4 for 7 days over Ahmedabad, India. The test set is the 14 passes of one satellite (peak elevation 20°–86°, duration 364–490 s). The other three satellites give 40 passes used only for training.

**Link budget.** The 3GPP TR 38.821 "Set-4" budget gives the SNR of each meter at every elevation. Each meter also gets a random extra coupling loss L<sub>i</sub> ~ N(μ<sub>L</sub>, 4²) dB for building and installation losses.

**Detection.** The chance that the satellite detects a preamble is an S-shaped curve of SNR that passes through the 3GPP TS 36.104 test points. More repetitions move the curve to lower SNR.

**Four outcomes of every attempt:**
1. **Collision:** two or more meters pick the same subcarrier.
2. **Miss:** a lone preamble is not detected (SNR too low).
3. **Timeout:** a meter with a stale GNSS fix has a timing error larger than the cyclic prefix, so Msg3 is lost.
4. **Success.**

### Flowchart A — Random-access procedure of one meter (paper Fig. 2a)

```mermaid
flowchart LR
    A["RA start<br/>(periodic report or alarm)"] --> B{"Barring check<br/>pass with prob. p"}
    B -- barred --> W["Wait (0.7+0.6U)·4 s"] --> B
    B -- passed --> C["Choose CE level<br/>from measured SNR"]
    C --> D["Send preamble on a<br/>random subcarrier<br/>(with n repetitions)"]
    D --> E{"Outcome"}
    E -- success --> S["Connected ✔"]
    E -- "collision / miss / timeout" --> F["Backoff U(0, BI);<br/>CE level up after 4 failures;<br/>dropped after 10"]
    F --> B
```

**How to read it:** every meter follows this loop. The controller can change only three knobs in it: **p** (barring), **BI** (backoff) and the **repetition profile**.

### 4.2 The cause-aware Q-learning controller (Section III)

**Step 1 — Observe.** At each 320 ms epoch the base station counts, for each CE pool:
- successes,
- collided subcarriers (flagged by an early collision detector),
- Msg3 failures,
- idle-looking subcarriers.

**Step 2 — Estimate.** A grid maximum-likelihood fit (Poisson model) turns these counts into:
- the offered load λ̂,
- estimated collisions ĉ,
- estimated misses m̂,
- estimated timeouts t̂.

**Step 3 — State (108 states).** The state has four parts:
- load: 3 bins,
- elevation: 3 bins,
- pass phase: 3 bins,
- dominant failure cause: 4 values (low, collision, miss, timeout).

**Step 4 — Action (60 actions).** An action is a combination of:
- barring p ∈ {0.1, 0.3, 0.5, 0.7, 1},
- BI ∈ {256, 1024, 4096, 16384} ms,
- one of 3 repetition profiles.

**Step 5 — Reward (Eq. 2).** The reward adds successes and subtracts penalties:
- collisions, weighted 1,
- misses, weighted 0.5,
- timeouts, weighted 0.5,
- preamble airtime (an energy cost), weighted 0.1,
- a deferral cost (how long barring and backoff make a meter wait), weighted 0.5.

Different failure causes get **different weights**; this is the "cause-aware" part.

**Step 6 — Learn.** Standard Q-learning (α = 0.12, γ = 0.9) with ε-greedy exploration. The table is only 108 × 60 values (52 kB), small enough for an on-board computer.

**Two versions:**
- **Warm start:** the table is pre-trained on the 40 training passes (cycled 3 times, ε from 1 to 0.05). It keeps learning during each test pass (ε from 0.10 to 0.05).
- **Cold start:** learns from zero inside each pass.

### Flowchart B — Controller loop at the base station (paper Fig. 2b and Algorithm 1)

```mermaid
flowchart LR
    C["Counters:<br/>idle, detected,<br/>collided, Msg3 failures"] --> E["ML estimator:<br/>load λ̂ and<br/>failure cause"]
    E --> S["State (108):<br/>load, elevation,<br/>phase, cause"]
    S --> Q["Q-table<br/>108 × 60 (52 kB)"]
    Q --> A["Action:<br/>p, BI, repetitions"]
    A --> M["Meters + satellite link<br/>(next 320 ms epoch)"]
    M --> C
```

**How to read it:** the loop runs once every 320 ms. Only counters the receiver really has, plus the satellite ephemeris, enter the state; no ground truth is used. **Algorithm 1** in the paper writes this loop as pseudocode:
1. Smooth the counters and fit the estimator for each CE pool.
2. Build the state. The cause is "low" if failures are below 20 %; otherwise it is the largest of ĉ, m̂ and t̂.
3. Compute the reward and update Q(s, a).
4. Pick the next action ε-greedily and broadcast it.

### 4.3 Baselines (who we compare against)

| Name | What it is |
|---|---|
| **B1 Fixed terrestrial** | No barring, short backoff (256 ms), low repetitions: a typical ground-cell setting |
| **B2 Static NTN-aware** | A sensible fixed satellite setting (p = 0.7, BI = 1024 ms, mid profile) |
| **B3 Terrestrial-trained Q** | The same learner, trained on a fixed ground channel and then frozen |
| **B4 Heuristic** | Hand rule: repetitions from elevation, barring and backoff from the load estimate |
| **B5 Best fixed (genie)** | The best of all 60 fixed actions, found by exhaustive search *on the test passes*. This is an upper reference, not deployable |
| **Ablation: lumped reward** | One common failure weight instead of separate cause weights |
| **Ablation: no cause info** | Lumped reward **and** no cause in the state |

---

## 5. Simulation steps

### Flowchart C — Simulation and evaluation pipeline

```mermaid
flowchart TD
    A["1. Load config<br/>(config/default.yaml)"] --> B["2. Orbit: SGP4 on real TLEs<br/>→ 14 test + 40 training passes"]
    B --> C["3. Link budget per meter:<br/>elevation → SNR (TR 38.821 Set-4)<br/>+ coupling loss L_i"]
    C --> D["4. Traffic per pass: N meters<br/>70% periodic + 30% alarm burst (10 s)"]
    D --> E["5. Pre-train warm-start Q-table<br/>on 120 training passes"]
    E --> F["6. Run every scheme on the SAME<br/>traffic, losses and GNSS flags<br/>(14 passes × 10 seeds = 140 runs)"]
    F --> G["7. Each 320 ms epoch: barring → CE choice →<br/>preambles → collision/miss/timeout/success<br/>→ counters → controller acts"]
    G --> H["8. Metrics: P_s≤D, P_s, drops,<br/>delay, airtime per served meter"]
    H --> I["9. Statistics: Wilcoxon signed-rank +<br/>Holm correction, on runs AND on 14 pass averages"]
    I --> J["10. Sweeps: load N, coupling loss μL,<br/>stale-GNSS share, NPRACH period, altitude"]
    J --> K["11. Figures and tables"]
```

Main simulation parameters (paper **Table I**):

| Parameter | Value |
|---|---|
| Orbit | Sateliot TLEs, 577 km, 97.7°, SGP4 |
| Ground site | Ahmedabad, India, 10° elevation mask |
| Carrier, subcarrier spacing | 2 GHz, 3.75 kHz |
| NPRACH | format 1, 24/12/12 subcarriers for CE0/CE1/CE2 |
| Decision epoch | 320 ms |
| Meters per pass N | 1000 (sweep 200–5000) |
| Stale-GNSS share | 10 % |
| Deadline D | 10 s |
| Runs per scheme | 14 passes × 10 seeds |

**Why the comparison is fair:**
- Every scheme sees exactly the same meters, losses and GNSS errors, so each comparison is **paired**.
- The 10 seeds of one pass share its geometry, so the main claims are also tested on the **14 pass averages**. A difference is claimed only if it holds there too.

**How to reproduce:** `cd nbiot_ntn_qlearning && python main.py`. Use `python main.py --plots-only` to redraw the figures from the saved results.

---

## 6. Results (the important part)

### Fig. 1 — Geometry of the 14 test passes
`final_report/figs/fig1_geometry.png`

![Fig 1](final_report/figs/fig1_geometry.png)

**What it shows:** four panels against time since the satellite rises.
- **(a) Elevation:** passes peak between 20° and 86°; the highest pass is in blue, the other 13 in grey.
- **(b) One-way delay:** about 6.3 ms at the horizon, falling to about 1.9 ms overhead.
- **(c) Doppler at 2 GHz:** swings from about +46 kHz to −46 kHz.
- **(d) Outdoor uplink SNR:** goes from about −10 dB at the horizon to +5 dB overhead, a **15 dB swing**.

**Why it matters:** this is the motivation. The channel changes strongly within minutes, so one fixed setting cannot be right for the whole pass.

---

### Fig. 2 — Flowcharts
These are Flowchart A (procedure) and Flowchart B (controller loop) above. Fig. 2(a) defines the four outcomes the controller must tell apart; Fig. 2(b) shows that only real receiver counters enter the decision.

---

### Table II — Main results at nominal load (N = 1000 meters, μ<sub>L</sub> = 0 dB)

| Scheme | P<sub>s</sub><sup>≤D</sup> (10-s success) | P<sub>s</sub> (in pass) | Drop | Mean delay [s] | Airtime per served meter [ms] |
|---|---|---|---|---|---|
| **Proposed (warm)** | **0.668** | 0.756 | 0.223 | 4.06 | 2034 |
| Proposed (cold) | 0.607 | 0.794 | 0.164 | 7.37 | 1803 |
| Abl.: lumped reward | 0.652 | 0.737 | 0.231 | 3.97 | 2040 |
| Abl.: no cause info | 0.654 | 0.745 | 0.229 | 4.20 | 2254 |
| B1 Fixed terrestrial | 0.619 | 0.619 | 0.377 | 0.85 | 1687 |
| B2 Static NTN-aware | 0.663 | 0.722 | 0.262 | 3.49 | 2246 |
| B3 Terrestrial-trained Q | 0.681 | 0.755 | 0.217 | 3.84 | 1912 |
| B4 Heuristic | 0.730 | 0.773 | 0.204 | 2.71 | 3259 |
| B5 Best fixed (genie) | 0.745 | 0.775 | 0.208 | 2.14 | 3367 |

### Table III — Proposed minus each scheme (14 pass averages, Holm-corrected p)

| Compared with | Δ success [pp] | p | Δ airtime [ms] | Plain meaning |
|---|---|---|---|---|
| B1 | **+5.0** | 0.001 | +348 | Clearly better than the ground-cell setting |
| B2 | +0.5 | 0.084 | **−212** | **Same success, 9 % less airtime, 3.9 pp fewer drops** |
| B3 | −1.3 | 0.002 | +122 | The terrestrial-trained table is slightly better (negative result) |
| B4 | −6.1 | 0.001 | **−1224** | B4 serves more, but uses about 60 % more airtime |
| B5 | −7.7 | 0.001 | **−1332** | The genie serves more, but uses about 65 % more airtime |
| Lumped reward | **+1.6** | 0.010 | −6 | Separate cause weights help |
| No cause info | **+1.4** | 0.001 | −220 | Cause information helps |
| Cold start | **+6.1** | 0.001 | +232 | Pre-training (warm start) is essential |

**How to read the two tables:**
- **Against B2:** the controller has equal success (the 0.5 pp gap is *not* significant over the 14 passes, p = 0.084). It uses **9 % less airtime** (less energy for the meters) and **drops 3.9 pp fewer meters**; the cost is a 0.57 s longer mean delay.
- **No fixed setting beats it on both success and airtime.** Of all 60 fixed actions, none is better on both. The nearest one serves 0.35 pp more but needs 6.8 % more airtime.
- **B4 and B5 serve 6–8 pp more**, but they buy it with about **60 % more airtime** by using heavy repetition all the time (B5) or at low elevation (B4).
- **Cause information helps through the reward.** The lumped reward costs 1.6 pp. Removing the cause from the state as well changes almost nothing more (0.2 pp, not significant).
- **B3 (terrestrial-trained) is 1.3 pp better** at this load. So elevation and phase in the state did not help at nominal load. This is reported honestly as a negative result.
- **Warm start beats cold start by 6.1 pp:** one pass (1140–1530 decisions) is too short to learn from zero.

---

### Fig. 3 — Success vs. elevation and access-delay CDF
`final_report/figs/fig2_success_vs_elevation.png`, `final_report/figs/fig3_delay_cdf.png`

![Fig 3a](final_report/figs/fig2_success_vs_elevation.png)
![Fig 3b](final_report/figs/fig3_delay_cdf.png)

**(a) Per-attempt success rate vs. satellite elevation:**
- Low elevation means a weak signal and low success for everyone.
- **Below about 35°**, the controller and B3 trail B4 and B5, because those two use heavier repetitions there.
- **Above 40°**, all learned and heuristic schemes reach 0.7–0.9.
- The gap to B5 is larger on the seven lowest passes (9.2 pp) than on the seven highest (6.2 pp). **Low passes are where the controller loses.**

**(b) CDF of access delay (served meters only), with a dotted line at the 10 s deadline:**
- A curve further left means faster access.
- B1 looks fastest, but only among the **62 %** of meters it serves at all. Its fast-looking curve is misleading.

---

### Fig. 4 — What goes wrong, and how the controller reacts, over the pass
`final_report/figs/fig4_failure_breakdown.png`

![Fig 4](final_report/figs/fig4_failure_breakdown.png)

Three columns (Proposed, lumped-reward ablation, no-cause ablation) and three rows, all against pass progress (0 = rise, 1 = set):
- **Top row, failure causes (ground truth):**
  - **Collisions (red) dominate near both horizons.** There the alarm burst and backlogged meters crowd the small CE2 pool.
  - Misses (orange) are second.
  - Timeouts (blue) are rare: **2.3 %** of attempts, consistent with 10 % of meters having a stale GNSS fix.
- **Middle row, chosen barring factor p:** the controller **lowers p (more barring) in collision-heavy phases**. That is crowd control exactly when it is needed.
- **Bottom row, CE2 repetitions:** the controller keeps about 40–70 repetitions on average. The **no-cause ablation jumps to the high-repetition profile late in the pass** and uses **11 % more airtime**: without knowing the cause, it treats collisions as if they were weak-signal misses.

**Key message:** knowing *why* attempts fail lets the controller pick the right fix. It answers collisions with barring, not with more repetitions.

---

### Fig. 5 — Deadline success vs. number of meters per pass
`final_report/figs/load.png`

![Fig 5](final_report/figs/load.png)

**What it shows:** P<sub>s</sub><sup>≤D</sup> for N = 200, 1000 (nominal), 3000 and 5000 meters per pass, averaged over μ<sub>L</sub> = 0, 5, 10 dB. B5 keeps the action tuned at nominal load.

- **Light load (N ≤ 1000):** the controller is 8–10 pp below B5 and about 2 pp below B2.
- **Heavy load (N = 3000 and 5000):** the curves cross. The controller **leads**:
  - B5 by 8.1 and 4.6 pp,
  - B4 by 6.5 and 4.4 pp,
  - B3 by 3.8 and 5.6 pp.

  Against B2 the lead is clear only at N = 5000 (4.5 pp).
- **Why B5 collapses:** its heavy-repetition setting fills the CE2 pool. Median airtime per served outdoor meter grows to **8.0 s and 14.9 s**, which is 2.8× and 3.1× the controller's.
- **Honest caveat:** a fixed setting **re-tuned for that heavy load** still beats the controller by 3.8 and 9.4 pp. The controller is **robust to a wrong guess of the load**, but it does not reach a correctly tuned setting.

---

### Extra figures (in the final report, not in the 6-page paper)

**Convergence: warm vs. cold start within a pass** (`final_report/figs/fig5_convergence.png`)
![Convergence](final_report/figs/fig5_convergence.png)
- **Top, reward:** warm start (blue) is higher at every phase. Cold start (red dashed) improves over the first half but never catches up.
- **Bottom, per-attempt success:** cold start looks *higher* than warm, because it defers (bars) more and so makes fewer, safer attempts. It still serves **fewer meters by the deadline**. B5 (green) has the highest per-attempt success because of its heavy repetitions.
- **Message:** pre-train and transfer the table from pass to pass; do not learn from zero.

**Sensitivity heatmaps** (`final_report/figs/fig6_sensitivity.png`)
![Sensitivity](final_report/figs/fig6_sensitivity.png)
- Each cell is the controller's gain in 10-s success (pp) for one N (x-axis) and one coupling loss μ<sub>L</sub> (y-axis). **Blue = controller wins, red = controller loses.**
- **Left, vs. B2:** small losses at low load with indoor losses (−2.6 to −4.0 pp), and gains at N = 5000 (+1.8 to +6.9 pp).
- **Right, vs. B5:** clear losses at N ≤ 1000 (−5.8 to −12.3 pp) and clear gains at N ≥ 3000 (+2.2 to +10.9 pp).
- **Message:** the controller's advantage appears when the load is higher than what the fixed setting was tuned for.

**Other sweeps (text only):**

| Swept parameter | Proposed | B2 | Strongest reference |
|---|---|---|---|
| Stale-GNSS share 0–30 % | 0.69 → 0.65 | 0.68 → 0.65 | B5: 0.77 → 0.72 |
| NPRACH period 160–640 ms | 0.69 → 0.61 | 0.68 → 0.64 | B4: 0.74 → 0.72 |
| Altitude 500–800 km | 0.80 → 0.59 | 0.79 → 0.58 | B4: 0.84 → 0.66 |

- At a 640 ms NPRACH period the controller falls behind B2.
- **GNSS-free regime:** all schemes collapse, and the controller is the weakest (0.10 vs. 0.13–0.17) because it was never trained there.

---

## 7. Declared design iteration (honesty check)

- **Version 1** had no deferral cost in the reward and only 30 pre-training passes. It reached only 0.492 success with an 11 s mean delay, and its warm start was *worse* than its cold start (0.558).
- **Exactly two changes** were written down *before* version 2 was run: add the deferral term (w<sub>d</sub> = 0.5) and use the 120-pass pre-training schedule.
- The full campaign was re-run from the stored configuration and seeds, and every result file matched.

---

## 8. Final conclusion

1. **At nominal load**, the cause-aware Q-learning controller gives the **same access success as a good static NTN setting (B2)** with **9 % less airtime** and **3.9 pp fewer dropped meters**. **No fixed setting is better on both success and airtime.**
2. Schemes that serve 6–8 pp more (heuristic B4, genie B5) pay **about 60 % more airtime**, which means more battery drain for the meters.
3. **At 3–5× the nominal load**, the controller **leads** B4, B5 and B3 by 4.4–8.1 pp, because fixed heavy-repetition settings choke the CE2 pool.
4. **Knowing the failure cause helps** (about 1.5 pp), mainly through the cause-specific reward. **Warm start is essential** (+6.1 pp over cold start).
5. **The controller is an energy-saving and load-robust choice** when the load is not known in advance. It is **not a uniform improvement**: a correctly tuned fixed setting still wins at any single known load.

---

## 9. Limitations

- **Simulation only:** one ground site, one satellite in view at a time, no handover.
- **320 ms updates are optimistic.** Real NPRACH settings are broadcast in system information and change more slowly. At a 640 ms period the controller already falls behind B2.
- **Assumed models:** the detection-curve slope, the 10 % stale-GNSS share, the timing-error model and the 95 % collision-detector probability. No capture effect.
- **B5 is tuned on the test passes**, so it is an optimistic reference.
- **The load sweep uses 4 of the 14 passes** (4 seeds per cell).
- **Negative results:**
  - the terrestrial-trained table B3 is 1.3 pp better at nominal load;
  - a fixed setting re-tuned for heavy load beats the controller;
  - in the GNSS-free regime the controller is the weakest.

## 10. Future work

- Update the repetition profile at the system-information rate (slower, realistic updates).
- Refine the load state to close the gap to load-tuned settings.
- Add multi-satellite visibility and handover.
- Validate the estimator on a hardware testbed.
