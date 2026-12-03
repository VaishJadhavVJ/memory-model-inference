# Lab notebook

## 2026-10-31 — Project setup, herdtools7 install, first herd7 run

**Layout.** Created `tests/`, `models/baselines/`, `models/candidates/`, `scripts/`, `results/`
(empty ones hold a `.gitkeep` so git tracks them). `git init`, `.gitignore` for `__pycache__/`, `*.py[cod]`.

**Install** (machine: Apple M4, arm64, macOS, Homebrew 7.0.6):
```
brew install opam                 # opam 2.6.1
opam init -y --no-setup           # default switch; --no-setup = default "No" to editing ~/.zshrc
eval $(opam env)                  # needed in every new shell
opam install -y herdtools7        # herdtools7 7.58
herd7 -version; litmus7 -version; diyone7 -version   # all print 7.58
```
- Problem/quirk: `opam init` built OCaml 5.5.2, then `opam install herdtools7` downgraded the switch
  to OCaml 5.4.1 because herdtools7 7.58 does not yet support 5.5. Not an error; install succeeded.
- No shell profile was modified, so `eval $(opam env)` is required before using herd7 etc.

**First test.** `tests/SB.litmus` (store buffering: each thread writes its own location, then reads the other's).
```
herd7 tests/SB.litmus            # default AArch64 model = aarch64.cat
```
Result: 4 final states, condition `0:X2=0 /\ 1:X2=0` reachable →
`Observation SB Sometimes 1 3` (1 execution satisfies it, 3 don't). Arm allows the weak SB outcome.
Same result with explicit `-model aarch64.cat` (same Hash `dca0cdb9…`).

Contrast (herd's built-in `sc.cat`, not our own baseline yet): `herd7 -model sc.cat tests/SB.litmus` →
3 states, `Observation SB Never 0 3`. SC forbids both reads returning 0, as expected.

Note to self: the first output line `Test SB Allowed` only says the test uses `exists`
(it asks "is this allowed?"); it is NOT the verdict. The verdict is `Ok`/`No` and the Observation line.

## 2026-10-31 — GitHub repo

- `gh auth status`: logged in as VaishJadhavVJ (scopes include `repo`).
- Checked what litmus7 generates (`litmus7 -o <dir> tests/SB.litmus`, then `make`): C sources,
  Makefile, run.sh, plus `*.exe`, `*.o`, `*.t` after compiling. Convention: litmus7 output goes in
  `build/`, which is gitignored along with `*.exe`, `*.o`, `*.t`, `.DS_Store`, Python caches.
  Verified with `git check-ignore` that .litmus, .cat, .py, .csv, logs and notes.md stay tracked.
- Added README.md.
- `gh repo create memory-model-inference --private --source=. --push`
  → https://github.com/VaishJadhavVJ/memory-model-inference (private)

## 2026-10-31 — Baseline models, diy-generated tests, herd7 runner

**Models** in `models/baselines/` (all `include "cos.cat"` to enumerate coherence orders `co` and derive `fr`):
- `sc.cat`: `acyclic po | rf | co | fr`
- `tso.cat`: uniproc `acyclic po-loc | rf | co | fr`; global `acyclic ppo | rfe | co | fr`, ppo = po minus W->R
- `rlx.cat`: `acyclic po-loc | rf | co | fr` only
- `ra.cat`: hb = `(po | rf)+`; `acyclic hb`; `irreflexive hb ; (rf | co | fr)+`
- `sra.cat`: ra.cat's axioms + `acyclic po | rf | co`

**Tests** (replaces the hand-written SB; diyone7's SB is the same test with registers renamed):
```
cd tests && diyone7 -arch AArch64 -name SB PodWR Fre PodWR Fre    # etc. for MP LB 2+2W S WRC IRIW LB+datas IRIW+addrs
```
**Runner:** `python3 scripts/run_baselines.py` → `results/baselines.csv` (test, model, observation, positive, negative, verdict).

**Result:** all 54 cells (9 tests x 6 models) match the expected table. 0 disagreements.
```
Test        RLX  RA   SRA  TSO  SC   Arm
2+2W        A    A    F    F    F    A
IRIW        A    A    A    F    F    A
IRIW+addrs  A    A    A    F    F    F
LB          A    F    F    F    F    A
LB+datas    A    F    F    F    F    F
MP          A    F    F    F    F    A
S           A    F    F    F    F    A
SB          A    A    A    A    F    A
WRC         A    F    F    F    F    A
```
Cross-check: our sc.cat and rlx.cat give the same Observation as herd's built-in sc.cat and uniproc.cat on all 9 tests.

**Problems hit:**
- `diyone7 -name X` writes `X.litmus` into the current directory (prints nothing), so run it inside `tests/`.
- `include "ra.cat"` in sra.cat failed: herd7 looks for includes in the cwd and its own lib dir, not next to
  the model file. Fixed by copying RA's 3 lines into sra.cat so each model file stands alone.
- herd7 exits 0 even when a model fails to load (it just prints the error, no Observation line).
  The runner therefore stops with an error if the Observation line is missing.
- Our sc.cat/tso.cat share names with herd's built-ins; `herd7 -model sc.cat` from the project root loads
  herd's. Always pass the path (`models/baselines/sc.cat`).

**Limitation to fix later:** no test here touches a single location only, so rlx.cat's coherence axiom never
forbids anything in this suite (RLX = A everywhere). Add coherence tests (CoRR, CoWR, ...) to exercise it.

## 2026-10-31 — Coherence tests (CoRR, CoWR, CoRW, CoWW): diyone7 problem

Goal: add single-location tests so rlx.cat's coherence axiom is actually exercised; expect F under every model.

- `diyone7` refuses one-location cycles ("Unique location") unless given `-oneloc`.
  Single-thread cycles (`PosWR Fri`, `PosRW Rfi`, `PosWW Coi`) fail with `CannotNormalise("find_start")`:
  diy needs at least one external edge. `PosWW Coe Coe` also needs `-obs accept` (adds an observer thread).
- Cycles tried: CoRR `Rfe PosRR Fre`, CoWR `PosWR Fre Coe`, CoRW `Rfe PosRW Coe`, CoWW `PosWW Coe Coe`.
- **Problem:** with `-oneloc`, diy writes a wrong final condition whenever the cycle has a co edge. Write values
  are assigned correctly along co, but the condition lists writes in cycle order instead of co order
  (with one location the cycle wraps around, so the two differ). herd7 results (scratchpad copies):

  | test | condition | RLX RA SRA TSO SC Arm |
  |---|---|---|
  | CoRR (diy) | `1:X1=1 /\ 1:X2=0` | all Never |
  | CoWR (diy) | `[x]=1 /\ 0:X2=0` | all Never (reading 0 after own write is forbidden anyway; `[x]=1` does not match the cycle) |
  | CoWR (fixed) | `[x]=2 /\ 0:X2=0` | all Never |
  | CoRW (diy) | `[x]=1 /\ 1:X1=2` | all **Sometimes**: plain SC run (P0 x=2; P1 reads 2; P1 x=1) |
  | CoRW (fixed) | `[x]=2 /\ 1:X1=2` | all Never |
  | CoWW (diy) | `0:X0=3 /\ 0:X2=1 /\ 0:X3=2` | all **Sometimes**: observer sees P1's own order 3,1,2 |
  | CoWW (fixed) | `0:X0=1 /\ 0:X2=2 /\ 0:X3=3` | all Never |

  Verdict: the models are right; diy's CoRW/CoWW conditions are wrong. `-obs accept|force`,
  `-cond observe|unicond`, `-optcoherence` all keep the wrong order. The opam package ships no Co* tests.
- Nothing added to `tests/` yet (CLAUDE.md: explain and ask before editing tests).

## 2026-11-01 — Coherence tests added

Decision (mine): keep diy's code, rewrite only the `exists` line of CoWR/CoRW/CoWW to follow the cycle's co order.
```
cd tests
diyone7 -arch AArch64 -oneloc -name CoRR Rfe PosRR Fre
diyone7 -arch AArch64 -oneloc -name CoWR PosWR Fre Coe
diyone7 -arch AArch64 -oneloc -name CoRW Rfe PosRW Coe
diyone7 -arch AArch64 -oneloc -obs accept -name CoWW PosWW Coe Coe
```
Then edited by hand (CoRR untouched). Each edited file has a `Fix=` header line with diy's original condition:
- CoWR: `[x]=1 /\ 0:X2=0` → `[x]=2 /\ 0:X2=0`
- CoRW: `[x]=1 /\ 1:X1=2` → `[x]=2 /\ 1:X1=2`
- CoWW: `0:X0=3 /\ 0:X2=1 /\ 0:X3=2` → `0:X0=1 /\ 0:X2=2 /\ 0:X3=3`

Checked herd7 and litmus7 both parse the files with the extra `Fix=` line.

`python3 scripts/run_baselines.py`: all 24 new cells (4 tests x 6 models) are F, as expected.
The 9 earlier tests' rows in results/baselines.csv are unchanged. RLX's coherence axiom is now exercised.

Quirk: results/baselines.csv has `\r\n` line endings (Python csv default), so shell tools see `F\r`;
strip with `tr -d '\r'` before awk/grep on the last column.

## 2026-11-08 — none.cat sanity baseline, LF line endings in CSV

- `run_baselines.py`: CSV now written with `lineterminator="\n"` (was `\r\n`). Checked: 0 `\r` in the file.
- Added `models/baselines/none.cat`: only `include "cos.cat"`, no axioms. herd7 still enumerates every rf and
  every co per location, then accepts all of them. Added as first column "None".
- Checked that `cos.cat` → `cos-no-opt.cat` → `cross.cat` contain only definitions, no checks.
  herd7's `-optace` (default `iico`) could in principle prune candidates early; `-optace false` gives identical
  counts on CoRR/CoWR/CoRW/CoWW (1 3, 1 5, 1 5, 6 378), so nothing is pruned before the model.
- Result: all 13 tests are A under none.cat. In particular CoWR, CoRW, CoWW (edited conditions) are reachable,
  so their F under every other model comes from the models' coherence axioms, not from an impossible condition.
  All earlier cells unchanged.
```
Test        None RLX  RA   SRA  TSO  SC   Arm
2+2W        A    A    A    F    F    F    A
CoRR        A    F    F    F    F    F    F
CoRW        A    F    F    F    F    F    F
CoWR        A    F    F    F    F    F    F
CoWW        A    F    F    F    F    F    F
IRIW        A    A    A    A    F    F    A
IRIW+addrs  A    A    A    A    F    F    F
LB          A    A    F    F    F    F    A
LB+datas    A    A    F    F    F    F    F
MP          A    A    F    F    F    F    A
S           A    A    F    F    F    F    A
SB          A    A    A    A    A    F    A
WRC         A    A    F    F    F    F    A
```

## 2026-11-08 — 16 candidate models, predictions table, expectation checks

**Generator:** `python3 scripts/gen_candidates.py` writes `models/candidates/cand_WW?_WR?_RR?_RW?.cat` (16 files).
Same shape as tso.cat (uniproc axiom + `acyclic ppo | rfe | co | fr as global`); only `let ppo = ...` changes:
the union of `(po & (A * B))` for each preserved pair, or `0` (cat's empty relation) if none is preserved.

**Sanity checks (step 2), full Observation line incl. execution counts, all 13 tests:**
- `sc.cat` vs `cand_WW1_WR1_RR1_RW1`: 13/13 identical. PASS
- `tso.cat` vs `cand_WW1_WR0_RR1_RW1`: 13/13 identical (its ppo line is word-for-word tso.cat's). PASS

**Predictions:** `python3 scripts/predict.py` → `results/predictions.csv` (23 models x 13 tests, A/F).
Reuses `observe()`, `VERDICT` and the baseline list `MODELS` from run_baselines.py. ~2 s.
```
model                2+2W CoRR CoRW CoWR CoWW IRIW IRIW+addrs LB LB+datas MP S SB WRC
none                 A    A    A    A    A    A    A          A  A        A  A A  A
rlx                  A    F    F    F    F    A    A          A  A        A  A A  A
ra                   A    F    F    F    F    A    A          F  F        F  F A  F
sra                  F    F    F    F    F    A    A          F  F        F  F A  F
tso                  F    F    F    F    F    F    F          F  F        F  F A  F
sc                   F    F    F    F    F    F    F          F  F        F  F F  F
aarch64              A    F    F    F    F    A    F          A  F        A  A A  A
cand_WW0_WR0_RR0_RW0 A    F    F    F    F    A    A          A  A        A  A A  A
cand_WW0_WR0_RR0_RW1 A    F    F    F    F    A    A          F  F        A  A A  A
cand_WW0_WR0_RR1_RW0 A    F    F    F    F    F    F          A  A        A  A A  A
cand_WW0_WR0_RR1_RW1 A    F    F    F    F    F    F          F  F        A  A A  F
cand_WW0_WR1_RR0_RW0 A    F    F    F    F    A    A          A  A        A  A F  A
cand_WW0_WR1_RR0_RW1 A    F    F    F    F    A    A          F  F        A  A F  A
cand_WW0_WR1_RR1_RW0 A    F    F    F    F    F    F          A  A        A  A F  A
cand_WW0_WR1_RR1_RW1 A    F    F    F    F    F    F          F  F        A  A F  F
cand_WW1_WR0_RR0_RW0 F    F    F    F    F    A    A          A  A        A  A A  A
cand_WW1_WR0_RR0_RW1 F    F    F    F    F    A    A          F  F        A  F A  A
cand_WW1_WR0_RR1_RW0 F    F    F    F    F    F    F          A  A        F  A A  A
cand_WW1_WR0_RR1_RW1 F    F    F    F    F    F    F          F  F        F  F A  F
cand_WW1_WR1_RR0_RW0 F    F    F    F    F    A    A          A  A        A  A F  A
cand_WW1_WR1_RR0_RW1 F    F    F    F    F    A    A          F  F        A  F F  A
cand_WW1_WR1_RR1_RW0 F    F    F    F    F    F    F          A  A        F  A F  A
cand_WW1_WR1_RR1_RW1 F    F    F    F    F    F    F          F  F        F  F F  F
```
**Expectation checks (step 4):** `python3 scripts/check_predictions.py` (reads the CSV, exit 1 on any FAIL).
All PASS: 16 candidates; SC/TSO matches; coherence tests F for every candidate; no ties; SB/2+2W/LB/IRIW are F
exactly when W->R/W->W/R->W/R->R is preserved; LB+datas = LB and IRIW+addrs = IRIW for every candidate.
Checked the checker: flipping one SB cell in a temp copy of the CSV gives FAIL on the pin and tie checks, exit 1.

**Observations:**
- `cand_WW0_WR0_RR0_RW0` = `rlx` on every test. Expected in general: with ppo = 0 the global axiom is
  `acyclic rfe | co | fr`, and any such cycle is already a uniproc cycle, so the candidate is just coherence.
- The two-pair tests come out as conjunctions: MP F iff W->W and R->R; S iff W->W and R->W; WRC iff R->R and R->W.
- aarch64 differs from cand_0000/rlx only on LB+datas and IRIW+addrs (dependencies), which no candidate can express.

## 2026-11-08 — Inference script and Phase 1 validation

- `scripts/infer.py OBS.csv` (OBS has columns `test, observed` = yes/no; predictions from results/predictions.csv).
  Per candidate: contradictions = observed but F (eliminated), mismatches = A but not observed (listed by name).
  Writes `OBS_inference.csv` next to the input (all 16, sorted by contradictions then mismatches, so survivors
  come first) and prints the survivors. Rejects observed values other than yes/no and unknown test names.
- `scripts/phase1.py`: for truth in sc, tso, aarch64, ra, sra, writes `results/phase1/<truth>.csv` with
  observed = yes exactly where herd7 says the truth allows the test (A), then runs infer.py on it.
- `scripts/check_predictions.py`: added one check per truth (unique best survivor + its mismatched tests).
  All 15 checks PASS. Checked a wrong expectation gives FAIL, and a bad `observed` value is rejected.

### Phase 1 summary (for check-in)

Simulated observations: a test is "observed" exactly when the ground-truth model allows it.

| Truth | Survivors | Best candidate (unique) | Mismatches |
|---|---|---|---|
| sc | 16 | WW1_WR1_RR1_RW1 | 0 |
| tso | 8 | WW1_WR0_RR1_RW1 | 0 |
| aarch64 | 1 | WW0_WR0_RR0_RW0 | 2: IRIW+addrs, LB+datas |
| ra | 2 | WW0_WR0_RR0_RW1 | 3: MP, S, WRC |
| sra | 4 | WW1_WR0_RR0_RW1 | 2: MP, WRC |

All five rows match the expected table.

**SC and TSO are recovered exactly.** Both lie inside the candidate space; inference picks the right candidate
uniquely with 0 mismatches, and the runner-up is at least 1 mismatch behind (for SC, the TSO candidate, off by SB).
So the 13 tests and the inference rules separate the models we can express.

**aarch64, RA and SRA lie outside the candidate space.** Their leftover mismatches are not a search failure: each
one is forced, because an observed test switches off the flag that would forbid it. What they point to:

- **aarch64 → dependencies.** Arm allows every plain shape (SB, MP, LB, 2+2W, S, WRC, IRIW), so only the fully
  relaxed candidate survives. Arm still forbids LB+datas and IRIW+addrs: a data dependency orders R->W and an
  address dependency orders R->R. Candidates ignore dependencies, so none can forbid LB+datas while allowing LB.
  Fix: add dependency-aware flags (e.g. "R->W preserved when data-dependent", "R->R when address-dependent").
- **RA → causality without a single global order.** RA forbids MP, S, WRC (once you read a value, you also see
  everything that happened before its write: hb = (po | rf)+), but allows IRIW, 2+2W and SB. In our space MP needs
  W->W and R->R, S needs W->W and R->W, WRC needs R->R and R->W. Observing 2+2W forces W->W off and observing IRIW
  forces R->R off, so MP, S and WRC must stay allowed. The root cause: our candidates put co and fr in one global
  order (multi-copy atomic), so preserving R->R forbids both MP and IRIW. RA is not multi-copy atomic: two readers
  can disagree on the order of independent writes, yet causal chains through rf are still respected.
- **SRA → same as RA, minus S.** SRA also orders writes consistently with hb (`acyclic po | rf | co`), which
  forbids 2+2W and S; W->W + R->W captures that, so S is no longer a mismatch. MP and WRC remain, for the same
  reason as RA: SRA still allows IRIW, which forces R->R off.

**For Phase 2:** zero mismatches can only be expected if the hardware lies inside the space. Leftover mismatches on
the dependency tests would point to dependency ordering (expected for an Arm core); MP/WRC-style mismatches
alongside an observed IRIW would point to a non-multi-copy-atomic, causality-based model. On hardware, "not
observed" may also mean "allowed but rare", so mismatches stay soft evidence and need enough litmus7 iterations.

## 2026-11-08 — Phase 1 rule in CLAUDE.md

Changed the Phase 1 inference rule in CLAUDE.md: zero mismatches is required only for truths inside the
candidate space (SC, TSO). For truths outside it (aarch64, RA, SRA), the leftover mismatches show what the
candidate space cannot express. This matches the Phase 1 results above; no code or results changed.
Follow-up: the rule now starts with "In Phase 1," so it is scoped to Phase 1, and the Phases list names all five
simulated truths (SC, TSO, RA, SRA, aarch64).

## 2026-11-11 — Phase 2: first hardware run, Apple M4 in Arm mode (native macOS)

Step 0 (my predictions table for the M4) skipped at my request; it does not exist yet, so the comparison
with my own predictions is still to do.

**Toolchain problems (fixed with two shell variables only, no system settings changed):**
- `gcc` is Xcode.app's clang, whose license was never accepted ("You have not agreed to the Xcode license
  agreements"). Accepting it needs `sudo xcodebuild -license`; left alone. Used the separate Command Line
  Tools instead: `export DEVELOPER_DIR=/Library/Developer/CommandLineTools`.
- Linking then failed: `ld: tapi error: malformed file ... MacOSX27.0.sdk/usr/lib/libSystem.B.tbd: unknown
  architecture arm64e.x1-macos`. clang picked the newest SDK (27.0), which is newer than the CLT 26.6
  linker understands. Fixed with the SDK matching the tools and macOS 26.6:
  `export SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk`.

**litmus7 options** (litmus7 7.58):
- `-mach M1`: litmus7's bundled MacBook M1 config (`$(litmus7 -libdir)/M1.cfg`): `os = Mac` (target macOS),
  `affinity = none` (macOS has no call to pin a thread to a core), `memory = direct` (threads access the test
  locations directly, not through pointers), `stride = 1` (threads walk the array of test instances one
  slot at a time). Its size/run/avail values are overridden by the options below.
- `-a 10`: the M4 has 10 cores (4 P + 6 E). litmus7 runs floor(10 / threads) copies of a test at once:
  5 for 2-thread tests, 3 for 3-thread tests (CoWW, WRC), 2 for 4-thread tests (IRIW, IRIW+addrs).
- `-s 100k -r 10`: litmus7's own defaults (100,000 iterations per run, 10 runs), compiled in. Executions
  per test = s x r x copies.
- `-o build/m4_arm`: write C files, Makefile and run.sh there instead of running immediately (build/ is
  gitignored). run.sh passes its arguments to every test binary.
- **No thread pinning: the OS scheduler decides, so test threads may land on P or E cores, and this can change
  between runs.**

**Commands:**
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

**New script `scripts/hw_obs.py LOG OUT.csv`:** reads each test's `Hash=` and `Observation` lines from a
litmus7 log, runs herd7 on the same tests/ file and compares hashes (stops, writing nothing, if one differs
or a test is missing), and writes `test, observed, weak, total`. Checked by editing one hash in a copy of
the log: it reports "DIFFERS", exits 1 and writes no CSV.

**Hash check:** all 13 litmus7 hashes equal herd7's, so the hardware ran exactly the tests herd7 analysed.

**Results (real run) vs herd7 aarch64:**

| Test | aarch64 | M4 observed | weak / total |
|---|---|---|---|
| 2+2W | A | yes | 126 / 50M |
| CoRR | F | no | 0 / 50M |
| CoRW | F | no | 0 / 50M |
| CoWR | F | no | 0 / 50M |
| CoWW | F | no | 0 / 30M |
| IRIW | A | yes | 31177 / 20M |
| IRIW+addrs | F | no | 0 / 20M |
| LB | A | **no** | 0 / 50M |
| LB+datas | F | no | 0 / 50M |
| MP | A | yes | 456 / 50M |
| S | A | yes | 29 / 50M |
| SB | A | yes | 2255 / 50M |
| WRC | A | yes | 106 / 30M |

The small run gave the same yes/no on all 13 tests (LB also 0 there).

**Nothing observed that aarch64 forbids** (no contradiction with the Arm model). The only difference: LB is
allowed by aarch64 but was never observed in 50M runs.

**Inference** (`results/obs_m4_arm_inference.csv`): 2 of 16 candidates survive.
- `cand_WW0_WR0_RR0_RW1` (only R->W preserved): 0 contradictions, 1 mismatch (IRIW+addrs).
- `cand_WW0_WR0_RR0_RW0` (fully relaxed): 0 contradictions, 3 mismatches (IRIW+addrs, LB, LB+datas).
Every other candidate is eliminated by an observed test (SB kills W->R, 2+2W kills W->W, IRIW kills R->R).

**Reading:**
- The M4 shows every weak behaviour aarch64 allows on these tests except LB. Best fit: "Arm without
  load->store reordering", i.e. a later store never becomes visible before an earlier load has read.
  This is soft evidence: 0 in 50M could also mean "allowed but very rare".
- The leftover IRIW+addrs mismatch is the dependency effect seen in Phase 1 for aarch64: with an address
  dependency between the two reads, IRIW disappears. Plain IRIW shows up only because the readers' loads are
  reordered, which is consistent with Arm's multi-copy atomicity.
- Preliminary answer to question (1): on these 13 tests the M4 is not as weak as the Arm spec allows (no LB).

**Next:** fill in my predictions table and compare; run LB with many more iterations and other `-a`/stride
settings to strengthen (or overturn) the LB result.

## 2026-11-12 — First M4 Arm-mode run vs the proposal's prediction

Decided to skip a separate predictions table for the M4. The prediction to test is the one already made in
the proposal (Oct 23, docs/proposal.pdf): the M4 in Arm mode preserves R->W order, citing Y. Khayet and
A. Morrison, "Arm Weak Memory Consistency on Apple Silicon: What Is It Good For?", ASPLOS 2026.

The first run (2026-11-11) is consistent with it:
- LB, the test for R->W reordering, was observed 0 times in 50M runs (also 0 in the 5M small run).
- The best surviving candidate is `cand_WW0_WR0_RR0_RW1`, which preserves R->W and nothing else.
This does not prove R->W is preserved: 0 in 50M could still mean "allowed but rare". The longer LB runs
listed under "Next" on 2026-11-11 are the way to strengthen it.

## 2026-11-12 — Check-in draft

Drafted `docs/checkin.md` for Prof. Mansky: goal, progress (test suite, models, inference rules, Phase 1
table, first M4 Arm-mode table, inference result), problems, next steps, key files, AI use. Built only from
this notebook and the repo. About 1,100 words including tables. `docs/proposal.pdf` is not in the repo yet.
Revision: header with name and email, Key files reduced to folders, Phase 1 paragraph cut to 2 sentences,
added "Questions for you" (scope: operational model vs non-Apple Arm core; reporting LB 0/50M with a 3/N
bound). Now about 1,150 words including tables.
Appendix: added "Appendix: two example files" with the exact contents of `tests/LB.litmus` and
`models/candidates/cand_WW0_WR0_RR0_RW1.cat`, each with a GitHub link; checked both blocks are identical to
the files (diff) and both links load. Added the repo link to the header.
Repo made public (by me); `gh repo view` reports PUBLIC. Updated the "Repo:" line in CLAUDE.md to "public".

## 2026-11-22 — Extension (requested by Prof. Mansky): release/acquire tests vs theoretical RA

**LDAPR support:** `sysctl hw.optional.arm.FEAT_LRCPC` → 1 (also `FEAT_LRCPC2` → 1). The M4 has LDAPR.

**Tests** in `tests/ra/` (diyone7 annotations: L = STLR, A = LDAR, Q = LDAPR; the annotation letters after a
po edge give its source and target, e.g. `PodWWLL` = po from a release store to a release store):
```
cd tests/ra
for v in "acq:A" "acqpc:Q"; do s=${v%%:*}; a=${v##*:}; L=L    # s = name suffix, a = load annotation
diyone7 -arch AArch64 -name MP+rel+$s   PodWW$L$L Rfe$L$a PodRR$a$a Fre$a$L
diyone7 -arch AArch64 -name SB+rel+$s   PodWR$L$a Fre$a$L PodWR$L$a Fre$a$L
diyone7 -arch AArch64 -name LB+rel+$s   PodRW$a$L Rfe$L$a PodRW$a$L Rfe$L$a
diyone7 -arch AArch64 -name 2+2W+rel+$s PodWW$L$L Coe$L$L PodWW$L$L Coe$L$L
diyone7 -arch AArch64 -name S+rel+$s    PodWW$L$L Rfe$L$a PodRW$a$L Coe$L$L
diyone7 -arch AArch64 -name WRC+rel+$s  Rfe$L$a PodRW$a$L Rfe$L$a PodRR$a$a Fre$a$L
diyone7 -arch AArch64 -name IRIW+rel+$s Rfe$L$a PodRR$a$a Fre$a$L Rfe$L$a PodRR$a$a Fre$a$L
done
# e.g. MP+rel+acq is PodWWLL RfeLA PodRRAA FreAL; MP+rel+acqpc is PodWWLL RfeLQ PodRRQQ FreQL
```
- External edges carry annotations too (`RfeLA`, `FreAL`): needed for WRC and IRIW, whose writer threads have a
  single store and no po edge to carry the L.
- Checked: every store is STLR, every load is LDAR (+acq) or LDAPR (+acqpc), no plain STR/LDR left; each
  variant's `exists` line is identical to the plain test's. 2+2W has no loads, so 2+2W+rel+acq and
  2+2W+rel+acqpc are the same test (identical body and hash).

**Predictions:** `python3 scripts/predict_ra.py` → `results/predictions_ra.csv` (5 models x 14 tests).
- Refactored `scripts/predict.py`: the body of main() is now `predict(tests, models, out_path)`, reused by
  `predict_ra.py`. Re-ran predict.py: predictions.csv byte-identical; check_predictions.py still all PASS.
- Only aarch64.cat reads the annotations. ra/sra/tso/sc.cat treat every access alike, so under ra.cat every
  access is release/acquire (theoretical RA). Their verdicts equal the plain tests' verdicts.

**Expectation checks:** all PASS.
- +rel+acq: aarch64 forbids all 7. PASS. RA allows exactly SB, 2+2W, IRIW. PASS.
- +rel+acqpc: aarch64 allows only SB. PASS. RA allows exactly SB, 2+2W, IRIW. PASS.

**Hardware run:** same settings as the Arm-mode run.
```
export DEVELOPER_DIR=/Library/Developer/CommandLineTools
export SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk
litmus7 -mach M1 -a 10 -s 100k -r 10 -o build/m4_ra tests/ra/*.litmus
cd build/m4_ra && make -j 8
sh run.sh > ../../results/hw/m4_ra/small.log           # 4.4 s
sh run.sh -r 100 > ../../results/hw/m4_ra/run.log      # 20M-50M per test, 18 s
cd ../.. && python3 scripts/hw_obs.py results/hw/m4_ra/run.log results/obs_m4_ra.csv tests/ra
```
- No extra compiler flags needed for LDAPR: Apple clang's default target CPU on arm64 macOS is `apple-m1`,
  which enables `+rcpc` (seen with `gcc -### -c t.c`). `otool -tv` on the binaries shows `ldapr` in the
  +acqpc tests and `ldar` in the +acq tests.
- `scripts/hw_obs.py` takes an optional third argument, the tests folder (default `tests/`). Re-ran it on the
  Arm-mode log with the default: obs_m4_arm.csv unchanged.
- Hash check: all 14 litmus7 hashes equal herd7's.
- The small run gave the same yes/no on all 14 tests (only SB+rel+acqpc observed, 479 / 5M).
- infer.py not run on these (the 16 candidates ignore acquire/release).

| Test | aarch64 | RA | SRA | TSO | SC | M4 observed (weak / total) |
|---|---|---|---|---|---|---|
| MP+rel+acq | F | F | F | F | F | no (0 / 50M) |
| SB+rel+acq | F | A | A | A | F | no (0 / 50M) |
| LB+rel+acq | F | F | F | F | F | no (0 / 50M) |
| 2+2W+rel+acq | F | A | F | F | F | no (0 / 50M) |
| S+rel+acq | F | F | F | F | F | no (0 / 50M) |
| WRC+rel+acq | F | F | F | F | F | no (0 / 30M) |
| IRIW+rel+acq | F | A | A | F | F | no (0 / 20M) |
| MP+rel+acqpc | F | F | F | F | F | no (0 / 50M) |
| SB+rel+acqpc | A | A | A | A | F | yes (4655 / 50M) |
| LB+rel+acqpc | F | F | F | F | F | no (0 / 50M) |
| 2+2W+rel+acqpc | F | A | F | F | F | no (0 / 50M) |
| S+rel+acqpc | F | F | F | F | F | no (0 / 50M) |
| WRC+rel+acqpc | F | F | F | F | F | no (0 / 30M) |
| IRIW+rel+acqpc | F | A | A | F | F | no (0 / 20M) |

**Reading:**
- aarch64 and RA disagree on 5 tests, always RA = A, aarch64 = F: SB+rel+acq, 2+2W (both variants), IRIW
  (both variants). Arm's release/acquire is strictly stronger than theoretical RA on these tests:
  - SB+rel+acq: on Arm an LDAR cannot pass an earlier STLR (RCsc). RA has no such rule.
  - 2+2W: Arm has one global order of writes and STLR keeps earlier stores before it. RA lets threads
    disagree on write order.
  - IRIW: Arm is multi-copy atomic, so with ordered reads both readers must agree. RA lets them disagree.
- LDAPR is weaker than LDAR in exactly one place: SB. On Arm, an LDAPR may pass an earlier STLR (RCpc), and
  SB+rel+acqpc is the only test aarch64 allows. This is also where RA and aarch64 agree on SB.
- The M4 matches aarch64 on all 14 tests: nothing observed that aarch64 forbids, and the one test aarch64
  allows (SB+rel+acqpc) was observed. The M4 really treats LDAR and LDAPR differently (SB: 0 vs 4655 in 50M).
- The M4 never showed any RA-only behaviour (SB+rel+acq, 2+2W, IRIW with release/acquire). That is soft
  evidence: 0 in 20M-50M.

## 2026-11-22 — Android test package (Termux, no root) for S25 Ultra and Pixel 8

**Files:** `android/build_and_run.sh` and `android/README_RUN.txt` (tracked), and
`scripts/make_android_package.py`, which runs litmus7 on all 27 tests (tests/ and tests/ra/) into
`build/android/`, copies the two files in and writes `build/android_tests.zip` (root folder
`android_tests/`). build/ is gitignored, so the package and zip are not committed.
```
eval $(opam env)
python3 scripts/make_android_package.py
```
**litmus7 options** (the phone compiles the C itself, so no cross-compiling `-mach` config such as redmi9a.cfg):
- `-os android8`: Linux kernel with Android's C library (bionic). Compared with `-os linux`, it pins threads
  with `sched_setaffinity(gettid(), ...)` and drops `-pthread` (bionic has threads built into libc).
- `-affinity random`: pins every thread to its own core and reshuffles the assignment at every run, so over
  many runs a test sees many combinations of core types (both phones mix big and small cores).
  Not `-force_affinity`: it retries forever if a core is refused.
- `-mem direct -st 1 -s 100k`: same as the M4 runs. `-gcc clang`: Termux has clang, not gcc.
- `-ccopts "-O2 -march=armv8.2-a+rcpc"`: an Android-targeted clang assumes a generic Armv8.0 CPU and rejects
  LDAPR ("instruction requires: rcpc"); `+rcpc` adds only that extension. Both phones support it.

**build_and_run.sh** (POSIX sh, because Termux's `sh` is dash): checks clang and make; builds only the `.exe`
targets (the Makefile's `.t` listings need awk); writes `uname -a`, `getprop ro.product.model`,
`getprop ro.soc.model`, `/proc/cpuinfo` at the top of `results_<model>_<date>.txt`; runs each test with
`-a $(nproc) -s 100000 -r R`, where R = ceil(10M / (100k x floor(nproc / threads))), so every test does at
least 10M executions. If a test prints no Observation line (pinning refused), it reruns it with `-i 0`
(no pinning) and records a NOTE in the results file. Copies the results to Downloads if storage is set up.

**Checks done on the Mac (the phones themselves are untested):**
- Installed the Android NDK (`brew install --cask android-ndk`) and compiled the package with its
  `aarch64-linux-android24-clang`: all 27 tests build (only warning: unused `-D_GNU_SOURCE` at link time),
  binaries are Android arm64 ELF (`/system/bin/linker64`), `ldapr` present in the +acqpc tests.
- Ran build_and_run.sh under dash on a macOS build of the same 27 tests (`-os mac -affinity none`), with a
  stand-in `nproc` and `TARGET=1000000`: all 27 run, run counts as expected, missing getprop gives "unknown".
- Fallback: replaced SB.exe by a stub that fails unless given `-i 0`: the script reran SB without pinning and
  wrote the NOTE.
- `scripts/hw_obs.py` reads the results file for both folders with no code change (all hashes match herd7):
  `python3 scripts/hw_obs.py RESULTS.txt OUT.csv` and `python3 scripts/hw_obs.py RESULTS.txt OUT_ra.csv tests/ra`.
  Added this to its docstring.

**Problem hit:** my first NDK test build failed to link because zsh does not split an unquoted `$TESTS`, so
only the last test got `.exe` and make fell back to its built-in rule with macOS `cc`. Not a package bug:
the script runs under sh, which splits; the rebuild under sh worked.

## 2026-11-23 — Samsung S25 Ultra results (Termux package)

**Files** (copied from `termux/`, which is left untracked): `results/hw/s25/trial1_incomplete.txt`
(run started 17:24, 4 tests), `results/hw/s25/results_SM_S938B_20261123_1803.txt` and `..._1806.txt` (27 tests each).

**Phone** (identical header in all three files):
- Model `SM-S938B`, SoC `SM8750`.
- Kernel: `Linux localhost 6.6.127-android15-8-p87b1ce1-abogkiS938BXXUDDZJB-4k #1 SMP PREEMPT Mon Oct 19
  08:36:50 UTC 2026 aarch64 Android`.
- CPUs: 8 (`nproc=8`), all implementer 0x51, part 0x001, revision 4. CPUs 0-5: variant 0x4; CPUs 6-7:
  variant 0x3. So two core types, 6 + 2. Features include `lrcpc` and `ilrcpc` (LDAPR is supported).

**NOTE lines (pinning / core limits):** none in runs 1803 and 1806. In the incomplete trial (17:24):
```
=== NOTE: 2+2W failed with thread pinning, output:
sched_setaffinity: Unknown error -1
=== NOTE: 2+2W rerun without pinning (-i 0)
Warning: avail=8, available=6
=== NOTE: CoRR failed with thread pinning, output:
Warning: avail=8, available=6
sched_setaffinity: Unknown error -1
=== NOTE: CoRR rerun without pinning (-i 0)
Warning: avail=8, available=4
```
Android shrank the cores the app may use (8 -> 6 -> 4) and refused pinning. CoRR then took 671 s (other
tests: about 0.6 s). The trial is kept for the record only and is not used below.

**Overlap check:** run 1803's settings line says 18:03:06 and its 27 Time lines sum to 28.19 s, so it
finished about 18:03:35. Run 1806's settings line says 18:06:59 (3 min 53 s later; the settings line is
written after the build, and the file name shows the script started in the 18:06 minute). No overlap; run
1806 is not tainted. (Run 1806's Time lines sum to 44.86 s, slower than 1803.)

**Hashes:** `hw_obs.py` on both runs, tests/ and tests/ra/: 27/27 hashes match herd7 in each run.
Per-run CSVs: `results/hw/s25/obs_1803.csv`, `obs_1803_ra.csv`, `obs_1806.csv`, `obs_1806_ra.csv`.

**Run comparison** (new `scripts/combine_obs.py OUT RUN1 RUN2 ...`: prints the runs side by side, sums the
counts only if every run agrees on seen/never for every test, otherwise lists the disagreements and writes
nothing):
- tests/: **disagree on MP**: 6 / 10M in run 1803 (genuine: the starred histogram state has count 6),
  0 / 10M in run 1806. Every other test agrees. **`results/obs_s25.csv` not written.**
- tests/ra/: agree on all 14 (only SB+rel+acqpc seen, 27 and 24). Wrote `results/obs_s25_ra.csv` (summed).
- Run-to-run variation is large even where the runs agree: WRC 3 vs 2225, IRIW 51134 vs 36956.

**Inference** (on each run separately, since obs_s25.csv was not written):
- Both runs: the same 4 survivors in the same order. Best fit `cand_WW1_WR0_RR0_RW1` (W->W and R->W
  preserved): 1 mismatch (IRIW+addrs) in run 1803, 2 (IRIW+addrs, MP) in run 1806.
- Then `cand_WW0_WR0_RR0_RW1`, `cand_WW1_WR0_RR0_RW0`, `cand_WW0_WR0_RR0_RW0`.
- MP cannot eliminate any candidate here (every survivor has R->R off); it only adds a mismatch.
- Outputs: `results/hw/s25/obs_1803_inference.csv`, `obs_1806_inference.csv`.

**All 27 tests: aarch64 vs M4 vs S25**

| Test | aarch64 | M4 | S25 run 1803 | S25 run 1806 | Flag |
|---|---|---|---|---|---|
| 2+2W | A | 126 / 50M | 0 / 10M | 0 / 10M | M4 seen, S25 never |
| CoRR | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| CoRW | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| CoWR | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| CoWW | F | 0 / 30M | 0 / 10M | 0 / 10M | |
| IRIW | A | 31177 / 20M | 51134 / 10M | 36956 / 10M | |
| IRIW+addrs | F | 0 / 20M | 0 / 10M | 0 / 10M | |
| LB | A | 0 / 50M | 0 / 10M | 0 / 10M | |
| LB+datas | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| MP | A | 456 / 50M | 6 / 10M | 0 / 10M | M4 seen, S25 seen in run 1803 only |
| S | A | 29 / 50M | 0 / 10M | 0 / 10M | M4 seen, S25 never |
| SB | A | 2255 / 50M | 19 / 10M | 16 / 10M | |
| WRC | A | 106 / 30M | 3 / 10M | 2225 / 10M | |
| 2+2W+rel+acq | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| 2+2W+rel+acqpc | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| IRIW+rel+acq | F | 0 / 20M | 0 / 10M | 0 / 10M | |
| IRIW+rel+acqpc | F | 0 / 20M | 0 / 10M | 0 / 10M | |
| LB+rel+acq | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| LB+rel+acqpc | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| MP+rel+acq | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| MP+rel+acqpc | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| S+rel+acq | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| S+rel+acqpc | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| SB+rel+acq | F | 0 / 50M | 0 / 10M | 0 / 10M | |
| SB+rel+acqpc | A | 4655 / 50M | 27 / 10M | 24 / 10M | |
| WRC+rel+acq | F | 0 / 30M | 0 / 10M | 0 / 10M | |
| WRC+rel+acqpc | F | 0 / 30M | 0 / 10M | 0 / 10M | |

**Reading:**
- Nothing the S25 showed is forbidden by aarch64.
- M4 vs S25 seen/never differ on 2+2W, S (M4 seen, S25 never in 20M) and MP (seen in one S25 run only).
- Like the M4, the S25 never showed LB, and it treats LDAR and LDAPR differently (SB+rel+acq 0, SB+rel+acqpc
  seen).
- Unlike the M4, it never showed 2+2W or S, so its best fit also keeps W->W. Soft evidence: 20M runs over two
  runs, and rates vary a lot between runs (WRC 3 vs 2225).

**Open question for me:** how to treat MP (seen in one run, not the other) before combining tests/.

## 2026-11-23 — S25: combining rule changed, MP counted as observed

Decision (mine), answering the open question above: MP counts as observed. One observation is hard evidence
that the hardware allows the outcome; absence in one run is soft (CLAUDE.md inference rules).

- `scripts/combine_obs.py` now always writes the combined file: weak and total are summed, a test is observed
  if any run saw it, and tests seen in some runs only are listed ("Seen in some runs only (counted as
  observed): [...]") instead of stopping.
- `python3 scripts/combine_obs.py results/obs_s25.csv results/hw/s25/obs_1803.csv results/hw/s25/obs_1806.csv`
  → lists `['MP']`; wrote `results/obs_s25.csv` (20M per test; MP yes, 6 / 20M).
  Re-ran it for tests/ra: `results/obs_s25_ra.csv` byte-identical (the runs agreed there).
- `python3 scripts/infer.py results/obs_s25.csv` → `results/obs_s25_inference.csv`, 4 of 16 survive:
  - `cand_WW1_WR0_RR0_RW1` (W->W and R->W preserved): 1 mismatch (IRIW+addrs)
  - `cand_WW0_WR0_RR0_RW1`: 3 (2+2W, IRIW+addrs, S)
  - `cand_WW1_WR0_RR0_RW0`: 4 (IRIW+addrs, LB, LB+datas, S)
  - `cand_WW0_WR0_RR0_RW0`: 5 (2+2W, IRIW+addrs, LB, LB+datas, S)
  Same as run 1803 alone, since the combined observed set equals run 1803's.

**Next:** 3 more S25 runs with the same package (5 runs x 10M = 50M per test, matching the M4). Add each the
same way: copy to `results/hw/s25/`, check NOTE lines and overlap, `hw_obs.py` for tests/ and tests/ra/,
then `combine_obs.py` over all complete runs, then `infer.py`.

## 2026-11-23 — Operational model (Prof. Mansky's extension (a))

**docs/opmodel.md** (filled in my outline): "shared whiteboard" machine. State = one shared memory
(multi-copy atomic) + per thread its registers and its unfinished instructions in program order.
Parameters = the 4 candidate flags. A load/store may perform unless an earlier unfinished instruction of
the same thread touches the same location or the matching flag is set (R->R/W->R for loads, W->W/R->W for
stores). No store forwarding: irrelevant here, since the only thread that reads its own write is CoWR's P0,
a single-location test. Hand simulations for candidate 0001: SB and MP runs reaching the weak outcome; LB
impossible (P0's load would have to precede itself through the R->W waits); CoRR impossible (same-location
loads stay in order and x is never reset to 0).

**scripts/opmodel.py:** the 13 tests as Python data (no litmus parser; MOVs folded into store values;
LB+datas and IRIW+addrs keep only loads and stores, since the machine ignores dependencies). Depth-first
search over every order of steps, skipping states already seen, collecting final states over the
condition's variables. For each of the 16 candidates x 13 tests, compares with the full `States` list from
herd7 on the candidate .cat file.
```
eval $(opam env)
python3 scripts/opmodel.py      # 1.6 s
```
**Result:** 208 of 208 (candidate, test) pairs have identical final-state sets (1556 states on each side).
`results/opmodel_check.csv` (candidate, test, herd_states, machine_states, match, only_herd, only_machine).

**Checks of the check:** removing the same-location rule makes CoRR differ from herd7; swapping the W->R and
R->W flags makes SB and LB differ (done in memory, file not changed). Replayed the doc's SB and MP step
sequences with the machine's own functions: every step allowed, weak outcomes reached; LB and CoRR weak
outcomes unreachable under 0001, and the blocked first steps claimed in the doc are indeed blocked.

**Known limits (no effect on the 13 tests):** dependencies ignored (as in the candidates); the machine
orders all accesses, including same-location pairs and reads of own stores, in one global order, while the
candidates check `uniproc` and `global` separately, so the candidates could be weaker on tests that mix
repeated accesses to one location with other locations.

## 2026-11-23 — Our operational model vs Arm's Flat (Pulte et al., POPL 2018)

**rmem install attempt (about 15 minutes, stopped):**
- `opam show rmem`: not in the default opam repository. The rmem README installs it with
  `opam switch create opam-4.11.2-for-rmem 4.11.2`, the REMS opam repository and `opam install rmem`.
- `opam switch create rmem-4.11.2 4.11.2 --no-switch` failed at once: OCaml 4.11.2 has
  `available: !(os = "macos" & arch = "arm64")`.
- rmem 0.1's opam file (REMS repository, branch opam2) needs `lwt` {>= 4.1.0 & <= 4.5.0} and `sail` 0.14;
  `lwt.4.5.0` needs `ocaml < 4.12`. opam only offers OCaml >= 4.12 on Apple Silicon, so there is no
  supported combination on this Mac. Did not override the constraints (rmem would be built against
  library versions it was never tested with).
- Cleanup checked: the failed switch was removed; `opam switch list` shows only `default`, and the REMS
  repository was never added.
- Possible later route: the Ubuntu ARM64 VM planned for Phase 3, where OCaml 4.11.2 is available.

**Web interface fallback:** read the RMEM page's HTML/JS for the exact labels (Model -> Storage model ->
Flat; Load litmus -> Load from file... / box + OK; Search -> Search exhaustively). Step-by-step instructions
for LB, LB+datas, IRIW, IRIW+addrs, MP are at the end of `docs/flat_comparison.md`, with a table to fill in.

**docs/flat_comparison.md:** 13-test table (machine 0001, machine 1001, aarch64.cat as the Flat stand-in,
M4, S25 20M), built from predictions.csv (machine = candidates, 208/208) and the obs CSVs.
- 0001 differs from aarch64 on LB (R->W rule) and IRIW+addrs (no dependency tracking).
- 1001 differs on 2+2W, S (W->W rule), LB and IRIW+addrs.
- LB+datas: everyone forbids it, but our machines for the R->W rule, Flat because of the data dependency.
- Plus what Flat models that we do not (speculative out-of-order execution, dependencies through real
  instruction semantics, restarts/discards, store forwarding, barriers and acquire/release) and what both
  share (one flat multi-copy-atomic memory, same-location order kept).

**.gitignore:** added `termux/` (the three files there are byte-identical to the tracked copies in
results/hw/s25/, checked with cmp).

## 2026-11-23 — Flat (RMEM web interface) results

**Run by me** in the RMEM web interface (storage model Flat, exhaustive search), on LB, MP, IRIW, LB+datas,
IRIW+addrs:

| Test | aarch64.cat | Flat | RMEM output |
|---|---|---|---|
| LB | A | A | weak state marked `*>` (States 4) |
| MP | A | A | `*>1:R1=0x1; 1:R3=0x0;` |
| IRIW | A | A | weak state marked `*>` |
| LB+datas | F | F | States 3 of 4, no `*>` |
| IRIW+addrs | F | F | States 15 of 16, no `*>` |

**Flat matches aarch64.cat on all five.** Filled in `docs/flat_comparison.md` (status, results table with
screenshot links, how to read RMEM output, problems; step 6 of the instructions now says to reload the page).

**Screenshots** in `docs/figures/rmem/` (copied from `cs554_ss/`, byte-identical, checked with cmp):
- `flat_LB.png` <- `LB_litmus_console.png`; `flat_MP.png` <- `MP_litmus_all.png`.
- `flat_IRIW.png` <- `IRIW_console.png`, `flat_LB+datas.png` <- `LB_datas.png`, `flat_IRIW+addrs.png` <-
  `IRIW_addrs.png`. The screenshots I first named (7.26.01, 7.28.05, 7.29.49 PM) were not on disk. The files
  used were captured at 7:26:42, 7:28:48 and 7:30:17 PM (Spotlight kMDItemContentCreationDate). Opened them
  before copying: each console starts with `search exhaustive`, the Sources pane shows the matching test,
  and LB+datas / IRIW+addrs read States 3 / States 15, so they are not stale. Used them (my decision).

**How to read RMEM output:** `States N` = number of distinct final states; a state line starting with `*>`
satisfies the `exists` condition (weak outcome reachable = allowed), `:>` does not. No `*>` line = forbidden.
Registers appear as `R1` (for X1/W1), values in hex.

**Problem:** RMEM's console keeps earlier output when a new test is loaded, so my first LB+datas and
IRIW+addrs attempts showed stale results from the previous test. Reloaded the page before each test and
reran those two.

## 2026-11-23 — Final report skeleton (docs/report/, Overleaf-ready LaTeX)

- `docs/report/main.tex` (article, 11pt, 0.75in margins, booktabs, listings, blue links) and `refs.bib`.
  Sections 1-11 as planned plus appendix (full prediction tables, LB.litmus and the 0001 candidate).
  Compiles with `latexmk -pdf` (pdflatex + bibtex): 11 pages, body through page 8, appendix pages 9-11; no
  errors, no overfull boxes, no undefined references; no em or en dashes in the sources.
- Every TODO for me is a red box (`\TODOme{...}`) with a `% TODO(me)` comment above it (7 boxes: intro,
  hardware interpretation, release/acquire interpretation, machine explanation, plan-table check, AI-use
  check), plus `TODO(me)` cells in the plan table (Phase 3, Pixel 8, LB stress test, extra S25 runs, paper
  proof). Search main.tex for "TODO(me)".
- New `scripts/report_tables.py`: writes all tables in `docs/report/tables/` from the result CSVs (Phase 1,
  hardware, survivors, release/acquire, Flat, full predictions, plus `numbers.tex` with the 208/208 and
  1,556-state counts) and copies the RMEM figure and the two example files into the report folder.
  Flat verdicts are the only hard-coded values (from this notebook, 2026-11-23). **Rerun it after the three
  extra S25 runs**, then update the S25 prose.
- Facts stated in the prose were checked against the CSVs first: both chips match aarch64 on all 14
  release/acquire tests; whenever ra.cat forbids, aarch64.cat forbids; aarch64 forbids 5 tests RA allows.
- docs/proposal.pdf is still not in the repo, so the intro hints and the plan table come from CLAUDE.md, the
  check-in and this notebook; the report says to check them against the proposal.
- `.gitignore`: added `cs554_ss/` (raw RMEM screenshots; the ones used are in docs/figures/rmem/).

## 2026-11-28 — Decisions on the remaining plan items (recorded in the report's plan table)

- **Phase 3 (M4 TSO mode): Dropped.** After the check-in, Prof. Mansky asked for the release/acquire
  extension and suggested the operational model. TSO mode needed a Linux VM plus a kernel module, so I
  prioritized his requests. Future work.
- **Pixel 8: Dropped.** It depended on a friend running the package remotely, and the S25 already gives a
  non-Apple Arm core for comparison.
- **LB stress test: Not done.** LB was never seen in 50M runs on the M4 and 20M on the S25. Prof. Mansky said
  reporting this with a bound is reasonable and pointed to https://stackoverflow.com/questions/79930460.
  Checked it via the StackExchange API (the page itself returns 403 to scripts): "Do any ARMv8 processors
  exhibit load buffering?", asked 2026-04-23. Its one answer links to the herdtools AArch64 results page
  https://cambium.inria.fr/~maranget/cats7/model-aarch64/tests.html ("A few specific tests"). In that page's
  LB row, only 2 of 27 Armv8 machines show LB: Snapdragon820 (18M of 6.1G) and S922X-N2Plus (1.2M of 948M).
  Apple M1: 0 of 734M; Apple M2: 0 of 4.0G (both show 2+2W: 127k of 734M and 115k of 4.0G). Columns matched
  to machines by checking that each column's run total is the same in the 2+2W and LB rows.
  Cited both in Section 5 and refs.bib.
- **Extra S25 runs: Not done.** 20M runs per test were enough for the 2+2W/S difference from the M4. The
  "Next" plan of three more runs (2026-11-23) is cancelled; removed the report TODO about rerunning scripts.
- **Paper proof that SB, 2+2W, LB, IRIW pin the four flags: Not done.** Covered empirically by the
  check_predictions.py pin checks and the 208/208 operational/axiomatic agreement. Future work.
- **Kept as "Changed":** operational model in Python instead of OCaml; Flat via the RMEM web interface on
  5 tests (rmem not installable).
- **Proposal:** the report now references `docs/proposal.pdf` (intro hints, plan table, files table). The
  PDF itself is not in the repo yet.

## 2026-12-01 — Report text filled in, report.pdf, README

- Filled every TODO(me) block in `docs/report/main.tex` from my outline: introduction (2 paragraphs),
  hardware interpretation (Section 5), release/acquire and C11 mapping interpretation (Section 6), and the
  machine explanation plus Flat differences and limits (Section 7). Plain first person; switched the rest of
  the report from "we" to "I"; replaced the bold run-in headings with unnumbered subsections.
- Every number in the new prose was checked against the CSVs first: LB 0/50M (M4), 0/20M (S25); rule of
  three 3/50M = 6e-8 and 3/20M = 1.5e-7; 2+2W 126/50M and S 29/50M on the M4, 0/20M on the S25, which is
  50.4 and 11.6 expected at the M4's rates; MP 6/20M and IRIW 88,090/20M on the S25; WRC 3 vs 2225 between
  S25 runs; SB+rel+acqpc 4,655/50M (M4) and 51/20M (S25), SB+rel+acq 0 on both; no +rel+acq test seen;
  M1/M2 from the herdtools page as recorded on 2026-11-28.
- Not checkable from my data, stated with attribution: Khayet and Morrison's claims (Cortex A76 and later
  do not reorder loads with later stores; Apple P cores may let cache-hitting stores overtake older misses,
  given as a hypothesis) and that the S922X's big cores are Cortex-A73 (the herdtools page only names
  "S922X-N2Plus").
- Updated the AI-use paragraph: Claude Code also wrote the report prose from my points and checked the
  numbers.
- Layout: floats `[htbp]`, compact lists (enumitem), RMEM figure at 0.8 width, appendix tables pinned with
  `[H]`, `\clearpage` before the appendix; dropped two Problems items that repeated Section 5. Result:
  11 pages, body pages 1-8 (text 1-7, plan and file tables on 8), references page 9, appendix pages 10-11;
  no overfull boxes, no undefined references, no TODO, no em/en dashes.
- Saved the compiled PDF as `docs/report/report.pdf`. Rewrote README.md (summary, link to the report,
  file guide, how to reproduce). `docs/proposal.pdf` is still not in the repo.

## 2026-12-01 — Report revised to a neutral report tone

- Rewrote the prose of `docs/report/main.tex`: no personal backstory or decision narrative, no attribution
  of ideas or requests to the instructor (only "per check-in feedback", once, in the scope table), Pixel 8
  and "extra S25 runs" removed everywhere, first person removed (passive voice / "this project"). The
  introduction now states the two research questions, which Sections 5 and 10 refer to.
- Section 9 replaced with the given "Project scope and completion" block (label `sec:plan` kept).
- AI-use paragraph rewritten in the same neutral tone, same facts ("the author" for my part).
- Checks: the set of citations, references, labels, table inputs and the figure is identical before and
  after (diff of counts); no number changed except the scope table's column widths. Search for friend,
  Mansky, professor, instructor, prioriti, decided, suggested, asked, felt, honestly (plus chose, pixel):
  no hits in main.tex; one hit in refs.bib (`note = {Asked April 23, 2026}`, Stack Overflow's posting
  date, kept as citation metadata). No first person, no em/en dashes.
- Compiled (pdflatex + bibtex): 11 pages, body pages 1-8, references page 9, appendix 10-11, no overfull
  boxes, no undefined references. Updated `docs/report/report.pdf`.
- README.md: summary moved from first person to "This project ..."; no hits for the same terms.

## 2026-12-01 — Humanizer pass on the report

Ran the humanizer skill on `docs/report/main.tex` (all 11 sections and both appendices reviewed; prose only).
Fixed staged contrasts ("advertise performance, not the rules", "the model's rules, not a broken test",
"not the architecture", "rather than a longer stress test"), the run-up "The main findings are as follows",
the staging line "The informative results are ...", stacked qualifiers ("one possible explanation, offered
only as a hypothesis"), "can be described as", the C11 mapping stated three times in Section 6 (now once,
with its citation), and the bold labels on the Problems items. Section 9 block unchanged. Checked: no
number lost or changed; same set of citations, references, labels and inputs (one duplicate
`\cite{c11mappings}` dropped with the duplicate sentence); no em/en dashes. Recompiled: 11 pages, body 1-8,
no overfull boxes. Updated docs/report/report.pdf.

## 2026-12-01 — LB wording in Section 5

- Replaced "The architecture allows LB; its absence on the M4 and the S25 comes from the design of modern
  cores." with "The architecture allows LB, but it is rare in practice: on the herdtools results page only
  2 of 27 Armv8 machines showed it, and none of the Apple chips did."
- Removed the two sentences that tied LB's absence to core design: the Snapdragon 820 / Amlogic S922X
  sentence with "both older designs" and the S922X Cortex-A73 claim, and the Khayet and Morrison claim
  about Cortex A76 and later. No sentence in the report or README now attributes LB's absence to core
  design. Khayet and Morrison remain cited for the proposal's prediction and the 2+2W hypothesis.
- Verified "none of the Apple chips did" by re-fetching the herdtools page and parsing the LB row with its
  header cells (27 machines): Apple machines A8X 0/7.6G, A10XFusion 0/3.3G, iPhone7 0/620M, M1 0/734M,
  M2 0/4.0G; only Snapdragon820 (18M/6.1G) and S922X-N2Plus (1.2M/948M) show LB.
- Recompiled: 11 pages, body 1-8, no overfull boxes. Updated docs/report/report.pdf.

## 2026-12-01 — LB paragraph: machine names and Cortex-A76 note

- Section 5 now reads "... only 2 of 27 Armv8 machines showed it (a Snapdragon 820 and an Amlogic S922X),
  and none of the five Apple chips did (A8X through M2)." The five Apple machines on the herdtools page are
  A8X, A10XFusion, iPhone7, M1, M2 (all 0 for LB, recorded above).
- Added: "Khayet and Morrison also note that Arm's Cortex cores explicitly prohibit load-to-store reordering
  from the Cortex-A76 onward" with \cite{khayet2026}. This is the paper's claim as I reported it; the paper
  is not in the repo, so it was not checked here.
- Recompiled: 11 pages, body 1-8, no overfull boxes. Updated docs/report/report.pdf.

## 2026-12-02 — demo.py (one-command walkthrough for graders)

- `python3 demo.py`: 8 numbered steps (SB question, model grid, M4 observations, M4 survivors via
  scripts/infer.py, the same for the S25, release/acquire table with matches per device, check_predictions.py,
  operational-model summary) and a summary. Every number is read from committed files; Python 3 only; about
  0.1 s. infer.py rewrites the two inference CSVs with identical content, so git status stays clean.
- `python3 demo.py --full`: exits 1 with the opam install line if herd7 is missing; otherwise reruns
  predict.py, predict_ra.py (git diff --stat on both CSVs) and opmodel.py, and says plainly if anything differs
  from the committed files (exit 1, with the git checkout command to restore). About 4 s; all identical.
- "Match" for release/acquire = weak outcome seen exactly when aarch64.cat allows it (as in report Section 6).
- README.md rewritten in demo order: question and report link, "Results at a glance" (numbers computed from
  the results files, Data column links them), demo command with the real quick-mode output (long tables
  trimmed with "..."; every pasted line checked verbatim against the output), --full, hardware commands
  copied from this notebook and android/README_RUN.txt (checked line by line), planned vs done, challenges,
  layout (now with demo.py and docs/proposal.pdf), AI use. All links resolve; no em dashes.
- Fresh-clone test (`git clone` into /tmp, `python3 demo.py`): exit 0, output identical, git status clean.
  In a second clone, a deliberately committed wrong cell in predictions.csv made `--full` print "DIFFERENT
  from the committed files" and exit 1. Test clones removed afterwards.
- docs/proposal.pdf is still not in the repo (README lists it in the layout).

## 2026-12-02 — demo order, collapsed README output

- demo.py steps 3 and 5 now list tests in the step 2 order (SB, MP, LB, 2+2W, S, WRC, IRIW), then LB+datas,
  IRIW+addrs, CoRR, CoRW, CoWR, CoWW; an assert stops the demo if an observations CSV has a different set of
  tests. infer.py's "wrote results/..." lines are left out of the demo output (infer.py unchanged).
- README: one line of section links under the title; the demo section shows only the Summary block, with the
  full output in a collapsed <details> block, regenerated from the new demo.py and diffed against its output
  (identical). `python3 demo.py` and `python3 demo.py --full` both exit 0 and leave git status clean.
- docs/proposal.pdf is still not in the repo. ~/Downloads/CS554_project_proposal.pdf (Oct 23) is probably it,
  but its text could not be read here (no PDF tools), so it was not copied.

## 2026-12-02 — report restructured so results are easy to find

- docs/proposal.pdf committed (copied from ~/Downloads/CS554_project_proposal.pdf, the Oct 23 proposal, 2 pages).
- main.tex, no numbers or claims changed: "Results at a glance" table at the end of Section 1 (Question, Answer,
  clickable Section, Data file); a "Data: ... Reproduce: ..." line under every table and figure in Sections 4-7;
  each of Sections 4-7 opens with its finding (wording from the introduction, or for Section 4 from the section
  itself); new Section 8 "Demo and reproduction" with a verbatim demo.py excerpt (checked line by line against the
  output); "Problems and limitations" renamed "Challenges and limitations" and split into Challenges and
  Limitations (every item kept; the rmem item's two sentences went one to each list; one new limitation: TSO mode
  not run); order after the results is Demo, Project scope, Challenges and limitations, Future work, Files and AI
  use (demo.py added to the files table).
- Every reproduce command was run in a fresh clone (phase1.py, hw_obs.py x2, combine_obs.py x2, infer.py x2,
  predict.py, predict_ra.py, opmodel.py, report_tables.py): all exit 0 and git status stays clean.
- A script checked that every sentence of the old main.tex is still in the new one verbatim (only the renamed
  heading differs). Every file path in the report exists, apart from herd7's built-in aarch64.cat.
- Compiled (latexmk -pdf): 13 pages, body 1-10, references 10-11, appendix 12-13. No overfull or underfull
  boxes, no undefined references. Fixes made along the way: ragged-right columns in the new table (one path was
  too wide), `-{}-full` (T1 typewriter turned `--` into a dash), \FloatBarrier before Section 10 so the scope
  table stays in Section 9. bibtex's 4 "need author or key" warnings (the @misc entries) were already there.
- Installed poppler (Homebrew) to render pages and read the proposal PDF.

## 2026-12-02 — proposal's expected-result table filled in; Table 7 and Table 1 additions

- Filled in the proposal's "Expected final result" table (Section 5, Table 5, and README "What was planned and
  what was done"). Every cell checked against the CSVs: best fits cand_WW0_WR0_RR0_RW1 (M4) and
  cand_WW1_WR0_RR0_RW1 (S25); M4 2+2W 126, SB 2,255, IRIW 31,177, LB 0 of 50M; S25 SB 35, MP 6, IRIW 88,090,
  LB/2+2W/S 0 of 20M; check_predictions.py ties SB, 2+2W, LB, IRIW to one flag each; MP is F exactly when W->W
  and R->R are both kept. Arm spec column = aarch64.cat allows SB, MP, LB, 2+2W, IRIW (Phase 1 best 0000);
  x86-TSO column = tso.cat equals cand_WW1_WR0_RR1_RW1. All cells as expected. S25 R->R: IRIW (88,090) was
  also seen; IRIW removes R->R from every S25 survivor, MP removes it from the W->W-kept ones.
- Table 7: new "Candidate space" row (32 planned, Changed, 16 with the multi-copy atomicity flag dropped, the
  proposal's fallback; notes.md records no reason, so none given). Phase 1 notes: proposal named SC, TSO, PSO;
  PSO not run as a separate reference model.
- Table 1 caption: candidate names give the flags in the order W->W, W->R, R->R, R->W (1 = order kept).
- Layout: the longer caption pushed Table 1 off page 1, so it is now \footnotesize; Table 5 and the scope table
  are [H] (the \FloatBarrier gave the scope table a page of its own); scope table columns ragged-right.
  13 pages (body 1-10, references 11, appendix 12-13), no overfull/underfull boxes, no undefined references.

## 2026-12-02 — report: non-observation claims worded as behaviour

- Five sentences reworded so results from never seeing an outcome read as behaviour, not hardware facts:
  "turned out stricter than the Arm specification" -> "behaved more strictly than the Arm specification
  requires on these tests" (intro, Section 5 opening); "is stricter than the Arm specification on these
  tests" -> "behaves more strictly than the Arm specification requires on these tests"; "it also keeps its
  stores in order" -> "it also behaved as if it keeps its stores in order" (intro, Section 5 opening);
  "Since the S25 keeps its stores in order" -> "If the S25 keeps its stores in order, as its results suggest".
- Section 5, after the best-fits paragraph: both best fits still allow IRIW+addrs (0 on both chips, F under
  aarch64.cat); the candidates ignore dependencies, so each best fit is the closest candidate, not an exact
  recovery.
- The longer intro pushed Table 1 to page 2 (14 pages); \arraystretch 0.9 in that table brings it back.
  13 pages, no overfull/underfull boxes, no undefined references.

## 2026-12-02 — README plan table: candidate-space row

- Added the "Candidate space" row to the README plan table, same wording as report Table 8 (notes in
  parentheses, since the README table has no Notes column).

## 2026-12-03 — shorter AI use statement

- Report: the AI use paragraph replaced with a three-line version (Claude for planning; Claude Code wrote the
  models, tests and scripts, ran the M4 experiments and drafted the report; the author specified each step and
  the expected results, ran the S25 and Flat tests, and reviewed every model and script).
- README: "AI use" section and its section link removed. The "Candidate space" plan row was already there.
- Recompiled: 13 pages, no overfull/underfull boxes, no undefined references.

## 2026-12-03 — AI use paragraph (author edit)

- Author rewrote the report's AI use paragraph in first person (adds "and the repository documentation").
- Recompiled: 13 pages, no overfull/underfull boxes, no undefined references; report.pdf updated.
