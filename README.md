# Memory Model Inference

CS 554 final project by Vaishnavi Jadhav. This project infers the memory models of an Apple M4 (Arm
mode) and a Samsung S25 Ultra by black-box litmus testing. herd7 predicts which weak outcomes each of
16 candidate models allows, litmus7 runs the same 13 tests on the hardware (20M to 50M runs per test),
and every outcome a chip shows eliminates the candidates that forbid it. Neither chip showed anything
Arm's model forbids. Neither ever showed LB, so both behave as if R->W order is preserved, which makes
the M4 stricter than the Arm specification; the S25 also never showed 2+2W or S, so it keeps its stores
in order as well. Release/acquire versions of the tests (STLR, LDAR, LDAPR) match Arm's model on both
chips and support the C11 release/acquire compilation mapping. An operational "shared whiteboard"
version of the candidates matches herd7 on 208 of 208 candidate and test pairs, and Arm's Flat model
(RMEM web interface) matches herd7's aarch64.cat on all 5 tests checked.

**Final report:** [docs/report/report.pdf](docs/report/report.pdf) (LaTeX source in `docs/report/`).

## Files

| Path | Contents |
|---|---|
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
| `docs/` | Proposal, check-in, operational model (`opmodel.md`), Flat comparison, RMEM screenshots, report |
| `notes.md` | Lab notebook: every command, result and problem, by date |

## Reproducing

Requires herdtools7 (`opam install herdtools7`, then `eval $(opam env)` in each shell). Scripts use the
Python standard library only.

```
python3 scripts/predict.py && python3 scripts/check_predictions.py
python3 scripts/phase1.py
python3 scripts/infer.py results/obs_m4_arm.csv
python3 scripts/opmodel.py
python3 scripts/report_tables.py
```

Hardware runs and their settings are described step by step in `notes.md`.
