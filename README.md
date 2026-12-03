# Memory Model Inference

[Results](#results-at-a-glance) · [Demo](#demo-python-3-only-a-few-seconds) · [Hardware](#running-the-tests-on-hardware) · [Plan vs done](#what-was-planned-and-what-was-done) · [Challenges](#challenges) · [Layout](#repository-layout) · [AI use](#ai-use)

CS 554 final project by Vaishnavi Jadhav. The question: is the Apple M4 in Arm mode, and the Samsung
S25 Ultra as a second Arm implementation, as weak as the Arm memory model allows? The answer comes from
black-box litmus testing and from eliminating candidate models that contradict what the hardware does.

**Full report:** [docs/report/report.pdf](docs/report/report.pdf)

## Results at a glance

Candidate names list four flags in the order W->W, W->R, R->R, R->W; a 1 means program order is kept
for that pair of accesses (to different locations). So 0001 (`cand_WW0_WR0_RR0_RW1`) keeps only R->W
order, and 1001 (`cand_WW1_WR0_RR0_RW1`) keeps W->W and R->W.

| Question | Answer | Evidence | Data |
|---|---|---|---|
| Which candidate fits the M4 best? | 0001: only R->W order kept | LB never seen (0 of 50M runs); SB, 2+2W and IRIW were seen, which rules out keeping W->R, W->W and R->R. 2 of 16 candidates survive; the best has 1 mismatch (IRIW+addrs) | [obs_m4_arm.csv](results/obs_m4_arm.csv), [obs_m4_arm_inference.csv](results/obs_m4_arm_inference.csv) |
| Which candidate fits the S25 best? | 1001: W->W and R->W kept | LB, 2+2W and S never seen (0 of 20M runs each). 4 of 16 candidates survive; the best has 1 mismatch (IRIW+addrs) | [obs_s25.csv](results/obs_s25.csv), [obs_s25_inference.csv](results/obs_s25_inference.csv) |
| Did either chip show an outcome Arm forbids? | No | 0 on both chips, across the 6 plain tests and 13 release/acquire tests that `aarch64.cat` forbids | [predictions.csv](results/predictions.csv), [predictions_ra.csv](results/predictions_ra.csv) |
| Do the release/acquire tests match `aarch64.cat`? | Yes, 14 of 14 on both chips | Only SB+rel+acqpc (LDAPR) was seen: 4,655 of 50M runs on the M4, 51 of 20M on the S25. SB+rel+acq (LDAR) never | [obs_m4_ra.csv](results/obs_m4_ra.csv), [obs_s25_ra.csv](results/obs_s25_ra.csv) |
| How does Arm compare with theoretical RA? | Arm forbids every outcome RA forbids, plus 5 more | SB+rel+acq, both 2+2W variants and both IRIW variants are allowed by RA and forbidden by Arm | [predictions_ra.csv](results/predictions_ra.csv) |
| Does the method recover known models (Phase 1)? | Yes, SC and TSO exactly | Each is the unique best candidate with 0 mismatches; 15 of 15 automatic checks pass | [results/phase1/](results/phase1/), [check_predictions.py](scripts/check_predictions.py) |
| Does the operational model match herd7? | Yes | 208 of 208 candidate-test pairs give identical final states (1,556 states) | [opmodel_check.csv](results/opmodel_check.csv) |
| Does Arm's Flat model match `aarch64.cat`? | Yes, on the 5 tests run | LB, MP and IRIW allowed; LB+datas and IRIW+addrs forbidden (RMEM web interface) | [flat_comparison.md](docs/flat_comparison.md), [screenshots](docs/figures/rmem/) |

## Demo (Python 3 only, a few seconds)

```
python3 demo.py
```

It reads only committed files and needs no herd7 and no hardware. It ends with this summary:

```
Summary
   LB (needs R->W reordering): 0 in 50M runs on the M4, 0 in 20M on the S25
   M4 best fit:  cand_WW0_WR0_RR0_RW1 (1 mismatch: IRIW+addrs)
   S25 best fit: cand_WW1_WR0_RR0_RW1 (1 mismatch: IRIW+addrs)
   Outcomes aarch64.cat forbids, seen on hardware: 0 on the M4, 0 on the S25
   Release/acquire tests matching aarch64.cat: 14/14 on the M4, 14/14 on the S25
   Prediction and Phase 1 checks: 15/15 pass
   Operational model vs herd7: 208/208 pairs identical
   Flat (RMEM) vs aarch64.cat: 5/5 tests agree
   Full write-up: docs/report/report.pdf
```

<details>
<summary>Full demo output</summary>

```
Memory-model inference on the Apple M4 and the Samsung S25 Ultra

1. The question
   SB (store buffering): each thread stores 1 to its own location, then loads the other thread's location; the exists line names the weak outcome.

    P0          | P1          ;
    MOV W0,#1   | MOV W0,#1   ;
    STR W0,[X1] | STR W0,[X1] ;
    LDR W3,[X2] | LDR W3,[X2] ;
   exists (0:X3=0 /\ 1:X3=0)

   Can both loads read 0?

2. What each model allows
   A = the model allows the weak outcome, F = it forbids it. The candidate names list four flags (W->W, W->R, R->R, R->W): 0001 keeps only R->W order, 1001 keeps W->W and R->W.

   model                 SB  MP  LB  2+2W  S  WRC  IRIW
   sc                    F   F   F   F     F  F    F
   tso                   A   F   F   F     F  F    F
   aarch64               A   A   A   A     A  A    A
   cand_WW0_WR0_RR0_RW1  A   A   F   A     A  A    A
   cand_WW1_WR0_RR0_RW1  A   A   F   F     F  A    A

3. What the Apple M4 did
   Each of the 13 tests ran 20M to 50M times on the M4 (litmus7); 'weak' counts the runs that ended in the weak outcome.

   test        weak    runs
   SB          2,255   50M
   MP          456     50M
   LB          0       50M
   2+2W        126     50M
   S           29      50M
   WRC         106     30M
   IRIW        31,177  20M
   LB+datas    0       50M
   IRIW+addrs  0       20M
   CoRR        0       50M
   CoRW        0       50M
   CoWR        0       50M
   CoWW        0       30M

4. Which candidates survive on the M4
   A candidate is eliminated if it forbids an outcome the chip showed; survivors are ranked by mismatches (allowed outcomes the chip never showed).

   results/obs_m4_arm.csv: 2 of 16 candidates survive
     cand_WW0_WR0_RR0_RW1  mismatches=1  IRIW+addrs
     cand_WW0_WR0_RR0_RW0  mismatches=3  IRIW+addrs LB LB+datas

5. The same for the Samsung S25 Ultra
   The same tests ran 20M times each on the S25 (Termux), followed by the same elimination.

   test        weak    runs
   SB          35      20M
   MP          6       20M
   LB          0       20M
   2+2W        0       20M
   S           0       20M
   WRC         2,228   20M
   IRIW        88,090  20M
   LB+datas    0       20M
   IRIW+addrs  0       20M
   CoRR        0       20M
   CoRW        0       20M
   CoWR        0       20M
   CoWW        0       20M

   results/obs_s25.csv: 4 of 16 candidates survive
     cand_WW1_WR0_RR0_RW1  mismatches=1  IRIW+addrs
     cand_WW0_WR0_RR0_RW1  mismatches=3  2+2W IRIW+addrs S
     cand_WW1_WR0_RR0_RW0  mismatches=4  IRIW+addrs LB LB+datas S
     cand_WW0_WR0_RR0_RW0  mismatches=5  2+2W IRIW+addrs LB LB+datas S

6. Release/acquire
   Every store is STLR; every load is LDAR (+acq) or LDAPR (+acqpc). A test matches aarch64.cat when its weak outcome was seen exactly when aarch64.cat allows it.

   test            aarch64  ra  M4 weak/runs  S25 weak/runs
   2+2W+rel+acq    F        A   0 / 50M       0 / 20M
   2+2W+rel+acqpc  F        A   0 / 50M       0 / 20M
   IRIW+rel+acq    F        A   0 / 20M       0 / 20M
   IRIW+rel+acqpc  F        A   0 / 20M       0 / 20M
   LB+rel+acq      F        F   0 / 50M       0 / 20M
   LB+rel+acqpc    F        F   0 / 50M       0 / 20M
   MP+rel+acq      F        F   0 / 50M       0 / 20M
   MP+rel+acqpc    F        F   0 / 50M       0 / 20M
   S+rel+acq       F        F   0 / 50M       0 / 20M
   S+rel+acqpc     F        F   0 / 50M       0 / 20M
   SB+rel+acq      F        A   0 / 50M       0 / 20M
   SB+rel+acqpc    A        A   4,655 / 50M   51 / 20M
   WRC+rel+acq     F        F   0 / 30M       0 / 20M
   WRC+rel+acqpc   F        F   0 / 30M       0 / 20M

   M4: 14 of 14 tests match aarch64.cat
   S25: 14 of 14 tests match aarch64.cat

7. The method on known models
   Checks that the candidates behave as designed and that inference recovers known models from simulated observations (Phase 1).

   PASS  16 candidates
   PASS  cand_WW1_WR1_RR1_RW1 matches sc
   PASS  cand_WW1_WR0_RR1_RW1 matches tso
   PASS  coherence tests F for every candidate
   PASS  no ties between candidates
   PASS  SB is F exactly when W->R is preserved
   PASS  2+2W is F exactly when W->W is preserved
   PASS  LB is F exactly when R->W is preserved
   PASS  IRIW is F exactly when R->R is preserved
   PASS  LB+datas = LB and IRIW+addrs = IRIW for every candidate
   PASS  Phase 1 sc: unique best cand_WW1_WR1_RR1_RW1, mismatches []
   PASS  Phase 1 tso: unique best cand_WW1_WR0_RR1_RW1, mismatches []
   PASS  Phase 1 aarch64: unique best cand_WW0_WR0_RR0_RW0, mismatches ['IRIW+addrs', 'LB+datas']
   PASS  Phase 1 ra: unique best cand_WW0_WR0_RR0_RW1, mismatches ['MP', 'S', 'WRC']
   PASS  Phase 1 sra: unique best cand_WW1_WR0_RR0_RW1, mismatches ['MP', 'WRC']

8. Operational model
   A step-by-step machine with the same four flags, compared with herd7's full list of final states for every candidate on every test.

   208/208 candidate-test pairs match herd7 (saved run; --full reruns it)

Summary
   LB (needs R->W reordering): 0 in 50M runs on the M4, 0 in 20M on the S25
   M4 best fit:  cand_WW0_WR0_RR0_RW1 (1 mismatch: IRIW+addrs)
   S25 best fit: cand_WW1_WR0_RR0_RW1 (1 mismatch: IRIW+addrs)
   Outcomes aarch64.cat forbids, seen on hardware: 0 on the M4, 0 on the S25
   Release/acquire tests matching aarch64.cat: 14/14 on the M4, 14/14 on the S25
   Prediction and Phase 1 checks: 15/15 pass
   Operational model vs herd7: 208/208 pairs identical
   Flat (RMEM) vs aarch64.cat: 5/5 tests agree
   Full write-up: docs/report/report.pdf
```

</details>

`python3 demo.py --full` additionally reruns the herd7 predictions and the operational model (about
4 seconds) and reports whether the results differ from the committed files. It needs herd7
(`opam install herdtools7`, then `eval $(opam env)`).

## Running the tests on hardware

### Apple M4 (macOS, litmus7)

The 13 tests, as run on 2026-11-11 (from `notes.md`). The two exports work around the Xcode license
and SDK mismatch described under Challenges.

```
eval $(opam env)
export DEVELOPER_DIR=/Library/Developer/CommandLineTools
export SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk
litmus7 -mach M1 -a 10 -s 100k -r 10 -o build/m4_arm tests/*.litmus
cd build/m4_arm && make -j 8
sh run.sh > ../../results/hw/m4_arm/small.log          # small run: 2M-5M executions per test, 3.8 s
sh run.sh -r 100 > ../../results/hw/m4_arm/run.log     # real run: 20M-50M executions per test, 16 s
cd ../..
python3 scripts/hw_obs.py results/hw/m4_arm/run.log results/obs_m4_arm.csv
python3 scripts/infer.py results/obs_m4_arm.csv
```

The 14 release/acquire tests, as run on 2026-11-22:

```
export DEVELOPER_DIR=/Library/Developer/CommandLineTools
export SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk
litmus7 -mach M1 -a 10 -s 100k -r 10 -o build/m4_ra tests/ra/*.litmus
cd build/m4_ra && make -j 8
sh run.sh > ../../results/hw/m4_ra/small.log           # 4.4 s
sh run.sh -r 100 > ../../results/hw/m4_ra/run.log      # 20M-50M per test, 18 s
cd ../.. && python3 scripts/hw_obs.py results/hw/m4_ra/run.log results/obs_m4_ra.csv tests/ra
```

### Android phone (Termux package, no root)

Build the package (writes `build/android_tests.zip`):

```
eval $(opam env)
python3 scripts/make_android_package.py
```

On the phone, follow `android/README_RUN.txt`:

```
1. Install Termux from F-Droid: https://f-droid.org/packages/com.termux/
   (not the Play Store version, which is out of date).

2. Open Termux and type:
     pkg install clang make unzip
   Answer Y to any question.

3. Copy android_tests.zip to the phone's Downloads folder. Then type in Termux:
     termux-setup-storage
   Tap Allow, then type:
     unzip ~/storage/downloads/android_tests.zip -d ~
     cd ~/android_tests

4. Type:
     termux-wake-lock
   Keep the phone plugged in, with the screen on and Termux open, until step 5 finishes.

5. Type:
     sh build_and_run.sh
   It builds the tests, then runs them one by one and shows its progress.

6. When it prints "Done", send back the file results_<phone>_<date>.txt.
   A copy is in your Downloads folder.
```

Process a results file and combine runs (from `notes.md`):

```
python3 scripts/hw_obs.py RESULTS.txt OUT.csv
python3 scripts/hw_obs.py RESULTS.txt OUT_ra.csv tests/ra
python3 scripts/combine_obs.py results/obs_s25.csv results/hw/s25/obs_1803.csv results/hw/s25/obs_1806.csv
python3 scripts/infer.py results/obs_s25.csv
```

## What was planned and what was done

| Planned item | Status |
|---|---|
| Candidate space: 32 candidates (four ordering flags plus a multi-copy atomicity flag) | Changed (16 candidates; multi-copy atomicity flag dropped, the fallback named in the proposal's risk section) |
| Phase 1: validate the method on simulated ground truth | Completed |
| Phase 2: Apple M4, Arm mode | Completed |
| Hypothesis: the M4 preserves R->W order | Supported |
| Phase 3: Apple M4, TSO mode | Not completed; replaced by the release/acquire extension and the operational model |
| Second Arm implementation: Samsung S25 Ultra | Completed |
| Release/acquire tests and comparison with theoretical RA | Completed |
| Operational model and comparison with the axiomatic candidates | Completed |
| Comparison with Arm's Flat operational model | Partially completed (5 tests, RMEM web interface) |
| Paper proof that four tests each determine one ordering flag | Not completed (verified empirically) |
| LB stress test | Not completed (absence of LB reported with a statistical bound) |

Details and reasons: report Section 9, [docs/report/report.pdf](docs/report/report.pdf).

The proposal's "Expected final result" table ([docs/proposal.pdf](docs/proposal.pdf)), filled in by
measurement:

| Order preserved? | Arm spec | x86-TSO | M4 Arm mode | S25 | M4 TSO mode |
|---|---|---|---|---|---|
| W->W | no | yes | no | yes<sup>a</sup> | not run |
| W->R | no | no | no | no | not run |
| R->R | no | yes | no<sup>b</sup> | no | not run |
| R->W | no | yes | yes<sup>a</sup> | yes<sup>a</sup> | not run |
| Other-multi-copy atomic | yes | yes | not tested | not tested | not run |

<sup>a</sup> Never observed. Never seeing an outcome does not prove it is impossible: 0 in N runs gives a
95% upper bound of about 3/N on the rate per run, about 6×10⁻⁸ for the M4 and 1.5×10⁻⁷ for the S25.

<sup>b</sup> Relies on IRIW and on the candidates' assumption of multi-copy atomicity.

## Challenges

- diyone7 wrote wrong final conditions for the single-location tests CoWR, CoRW and CoWW; only their `exists` lines were corrected (original kept in a `Fix=` header line) and checked with `none.cat`.
- herd7 reports success even when a model fails to load; the scripts stop when its result line is missing and always pass full model paths, since herd7 otherwise loads its own `sc.cat` and `tso.cat`.
- On macOS the Xcode license was never accepted and the newest SDK was too new for the linker; the build uses the Command Line Tools with a matching SDK, without changing system settings.
- macOS cannot pin threads to cores, so M4 threads may run on performance or efficiency cores; the chips are compared only on whether an outcome was seen.
- In a first S25 attempt, Android reduced the cores available to Termux from 8 to 6 to 4 and refused thread pinning; that incomplete run is not used, and the package falls back to unpinned runs.
- Weak-outcome rates vary a lot between runs (WRC on the S25: 3 in one run, 2,225 in the other); a test counts as observed if any run saw it.
- rmem could not be installed on Apple Silicon because of an OCaml version constraint; Flat was run in the RMEM web interface on five tests, reloading the page before each test because the console keeps old output.

## Repository layout

| Path | Contents |
|---|---|
| `demo.py` | One-command walkthrough of the results (`--full` reruns herd7) |
| `tests/` | The 13 litmus tests (SB, MP, LB, 2+2W, S, WRC, IRIW, LB+datas, IRIW+addrs, CoRR, CoWR, CoRW, CoWW) |
| `tests/ra/` | The 14 release/acquire variants (`+rel+acq` with STLR/LDAR, `+rel+acqpc` with STLR/LDAPR) |
| `models/baselines/` | `none.cat`, `rlx.cat`, `ra.cat`, `sra.cat`, `tso.cat`, `sc.cat` |
| `models/candidates/` | The 16 candidates, one flag each for W->W, W->R, R->R, R->W |
| `scripts/run_baselines.py` | herd7 on the baseline models, `results/baselines.csv` |
| `scripts/gen_candidates.py` | Writes the 16 candidate models |
| `scripts/predict.py`, `predict_ra.py` | herd7 verdicts for every model, `results/predictions.csv` and `predictions_ra.csv` |
| `scripts/check_predictions.py` | 15 automatic checks on the predictions and Phase 1 |
| `scripts/phase1.py` | Phase 1: simulated observations from known models |
| `scripts/infer.py` | Ranks the candidates against an observations CSV |
| `scripts/hw_obs.py` | Turns a litmus7 log into an observations CSV, checking hashes against herd7 |
| `scripts/combine_obs.py` | Combines repeated hardware runs (observed if any run saw it) |
| `scripts/opmodel.py` | Operational model, compared with herd7 on all 16 candidates x 13 tests |
| `scripts/make_android_package.py` | Builds the Termux test package for Android phones |
| `scripts/report_tables.py` | Writes the report's tables from the CSVs |
| `android/` | Phone-side script and instructions for the Termux package |
| `results/` | Predictions, Phase 1 results, raw hardware logs (`hw/`), observation and inference CSVs |
| `docs/` | Check-in, operational model (`opmodel.md`), Flat comparison, RMEM screenshots, report |
| `docs/proposal.pdf` | Project proposal |
| `notes.md` | Lab notebook: every command, result and problem, by date |

## AI use

Claude was used for planning, and Claude Code, an AI coding agent, for setup and implementation: it
installed the tools, generated the tests, wrote the models, scripts and demo, ran herd7 and the M4
hardware runs, built the Android package, and drafted the documentation and report from the author's
outline, checking every number against the result files. The author specified each step and the
expected results, resolved the cases where results disagreed with expectations, ran the S25 and RMEM web
tests, and reviewed every model and script.
