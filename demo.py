#!/usr/bin/env python3
"""A short walk through the project's results, read from the committed files.

Usage:
  python3 demo.py          a few seconds; needs only Python 3 (no herd7, no hardware)
  python3 demo.py --full   also reruns the herd7 predictions and the operational model and
                           compares them with the committed files (needs herd7 on PATH)

Every number printed here is read from a file in the repository.
"""
import csv
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
SHAPES = ["SB", "MP", "LB", "2+2W", "S", "WRC", "IRIW"]
TESTS = SHAPES + ["LB+datas", "IRIW+addrs", "CoRR", "CoRW", "CoWR", "CoWW"]  # display order
MODELS = ["sc", "tso", "aarch64", "cand_WW0_WR0_RR0_RW1", "cand_WW1_WR0_RR0_RW1"]
STEP = [0]


def step(title, sentence):
    STEP[0] += 1
    print(f"\n{STEP[0]}. {title}\n   {sentence}\n")


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def by_model(path):
    return {row.pop("model"): row for row in read(path)}


def by_test(path):
    return {row["test"]: row for row in read(path)}


def millions(n):
    return f"{n // 1_000_000}M" if n % 1_000_000 == 0 else f"{n:,}"


def table(header, rows):
    widths = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
    for r in [header] + rows:
        print("   " + "  ".join(str(c).ljust(w) for c, w in zip(r, widths)).rstrip())


def run(script, *args):
    """Run one of the project's scripts from the repo root and indent its output,
    leaving out infer.py's "wrote <file>" line."""
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / script), *args],
                         cwd=ROOT, capture_output=True, text=True)
    for line in (out.stdout + out.stderr).splitlines():
        if not (script == "infer.py" and line.lstrip().startswith("wrote ")):
            print("   " + line)
    return out


def span(obs):
    totals = [int(row["total"]) for row in obs.values()]
    lo, hi = millions(min(totals)), millions(max(totals))
    return lo if lo == hi else f"{lo} to {hi}"


def observations(obs):
    assert set(obs) == set(TESTS), "observations CSV has a different set of tests"
    table(["test", "weak", "runs"],
          [[t, f"{int(obs[t]['weak']):,}", millions(int(obs[t]["total"]))] for t in TESTS])


def survivors(obs_file):
    print()
    run("infer.py", f"results/{obs_file}")


def best(inference_file):
    row = read(RESULTS / inference_file)[0]
    word = "mismatch" if row["mismatches"] == "1" else "mismatches"
    return f"{row['candidate']} ({row['mismatches']} {word}: {row['mismatched_tests'] or 'none'})"


def committed(path):
    """The committed version of a file (git HEAD), or the file on disk if git is not available."""
    try:
        out = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT, capture_output=True)
        if out.returncode == 0:
            return out.stdout
    except FileNotFoundError:
        pass
    return (ROOT / path).read_bytes()


def full_rerun():
    step("Full rerun with herd7",
         "herd7 recomputes every prediction and the operational model is checked again; "
         "the results are compared with the committed files.")
    files = ["results/predictions.csv", "results/predictions_ra.csv", "results/opmodel_check.csv"]
    before = {f: committed(f) for f in files}
    for script in ("predict.py", "predict_ra.py"):
        out = subprocess.run([sys.executable, str(ROOT / "scripts" / script)],
                             cwd=ROOT, capture_output=True, text=True)
        print(f"   {script}: {'ok' if out.returncode == 0 else 'FAILED'}")
        if out.returncode != 0:
            print(out.stdout + out.stderr)
    try:
        stat = subprocess.run(["git", "diff", "--stat", "--", files[0], files[1]],
                              cwd=ROOT, capture_output=True, text=True).stdout.strip()
        print("   git diff --stat on the predictions CSVs: " + ("\n      ".join(stat.splitlines()) or "no changes"))
    except FileNotFoundError:
        print("   git not found; comparing file contents instead")
    run("opmodel.py")
    changed = [f for f in files if (ROOT / f).read_bytes() != before[f]]
    if changed:
        print("\n   DIFFERENT from the committed files: " + ", ".join(changed))
        print("   The rerun did not reproduce the saved results. To restore the committed versions:")
        print("   git checkout -- " + " ".join(changed))
    else:
        print("\n   All rerun results are identical to the committed files.")
    return not changed


def main():
    full = "--full" in sys.argv[1:]
    if full and not shutil.which("herd7"):
        print("herd7 is not on PATH. Install herdtools7 with:  opam install herdtools7")
        print("then run  eval $(opam env)  in this shell and try again.")
        sys.exit(1)

    print("Memory-model inference on the Apple M4 and the Samsung S25 Ultra")

    sb = (ROOT / "tests" / "SB.litmus").read_text().splitlines()
    step("The question",
         "SB (store buffering): each thread stores 1 to its own location, then loads the other "
         "thread's location; the exists line names the weak outcome.")
    for line in sb[sb.index("}") + 1:]:
        print("   " + line)
    print("\n   Can both loads read 0?")

    pred = by_model(RESULTS / "predictions.csv")
    step("What each model allows",
         "A = the model allows the weak outcome, F = it forbids it. The candidate names list four "
         "flags (W->W, W->R, R->R, R->W): 0001 keeps only R->W order, 1001 keeps W->W and R->W.")
    table(["model"] + SHAPES, [[m] + [pred[m][t] for t in SHAPES] for m in MODELS])

    m4, s25 = by_test(RESULTS / "obs_m4_arm.csv"), by_test(RESULTS / "obs_s25.csv")
    step("What the Apple M4 did",
         f"Each of the {len(m4)} tests ran {span(m4)} times on the M4 (litmus7); 'weak' counts the runs "
         "that ended in the weak outcome.")
    observations(m4)
    step("Which candidates survive on the M4",
         "A candidate is eliminated if it forbids an outcome the chip showed; survivors are ranked by "
         "mismatches (allowed outcomes the chip never showed).")
    run("infer.py", "results/obs_m4_arm.csv")
    step("The same for the Samsung S25 Ultra",
         f"The same tests ran {span(s25)} times each on the S25 (Termux), followed by the same elimination.")
    observations(s25)
    survivors("obs_s25.csv")

    pred_ra = by_model(RESULTS / "predictions_ra.csv")
    m4_ra, s25_ra = by_test(RESULTS / "obs_m4_ra.csv"), by_test(RESULTS / "obs_s25_ra.csv")
    tests_ra = sorted(path.stem for path in (ROOT / "tests" / "ra").glob("*.litmus"))
    step("Release/acquire",
         "Every store is STLR; every load is LDAR (+acq) or LDAPR (+acqpc). A test matches "
         "aarch64.cat when its weak outcome was seen exactly when aarch64.cat allows it.")
    table(["test", "aarch64", "ra", "M4 weak/runs", "S25 weak/runs"],
          [[t, pred_ra["aarch64"][t], pred_ra["ra"][t],
            f"{int(m4_ra[t]['weak']):,} / {millions(int(m4_ra[t]['total']))}",
            f"{int(s25_ra[t]['weak']):,} / {millions(int(s25_ra[t]['total']))}"] for t in tests_ra])
    match = {}
    for label, obs in [("M4", m4_ra), ("S25", s25_ra)]:
        match[label] = sum((obs[t]["observed"] == "yes") == (pred_ra["aarch64"][t] == "A") for t in tests_ra)
        print(f"\n   {label}: {match[label]} of {len(tests_ra)} tests match aarch64.cat", end="")
    print()

    step("The method on known models",
         "Checks that the candidates behave as designed and that inference recovers known models "
         "from simulated observations (Phase 1).")
    checks = run("check_predictions.py")
    passed = sum(line.startswith("PASS") for line in checks.stdout.splitlines())
    total_checks = sum(line.startswith(("PASS", "FAIL")) for line in checks.stdout.splitlines())

    op = read(RESULTS / "opmodel_check.csv")
    op_match = sum(row["match"] == "yes" for row in op)
    step("Operational model",
         "A step-by-step machine with the same four flags, compared with herd7's full list of "
         "final states for every candidate on every test.")
    print(f"   {op_match}/{len(op)} candidate-test pairs match herd7 (saved run; --full reruns it)")

    ok = True
    if full:
        ok = full_rerun()

    forbidden_seen = {}
    for label, obs, obs_ra in [("M4", m4, m4_ra), ("S25", s25, s25_ra)]:
        forbidden_seen[label] = (sum(obs[t]["observed"] == "yes" and pred["aarch64"][t] == "F" for t in obs)
                                 + sum(obs_ra[t]["observed"] == "yes" and pred_ra["aarch64"][t] == "F"
                                       for t in obs_ra))
    flat_rows = [line.split("&") for line in (ROOT / "docs" / "report" / "tables" / "flat.tex").read_text().splitlines()
                 if line.count("&") == 4 and not line.startswith("Test")]
    flat_agree = sum(r[3].strip() == r[4].replace("\\\\", "").strip() for r in flat_rows)

    print("\nSummary")
    print(f"   LB (needs R->W reordering): {int(m4['LB']['weak'])} in {millions(int(m4['LB']['total']))} runs "
          f"on the M4, {int(s25['LB']['weak'])} in {millions(int(s25['LB']['total']))} on the S25")
    print(f"   M4 best fit:  {best('obs_m4_arm_inference.csv')}")
    print(f"   S25 best fit: {best('obs_s25_inference.csv')}")
    print(f"   Outcomes aarch64.cat forbids, seen on hardware: {forbidden_seen['M4']} on the M4, "
          f"{forbidden_seen['S25']} on the S25")
    print(f"   Release/acquire tests matching aarch64.cat: {match['M4']}/{len(tests_ra)} on the M4, "
          f"{match['S25']}/{len(tests_ra)} on the S25")
    print(f"   Prediction and Phase 1 checks: {passed}/{total_checks} pass")
    print(f"   Operational model vs herd7: {op_match}/{len(op)} pairs identical")
    print(f"   Flat (RMEM) vs aarch64.cat: {flat_agree}/{len(flat_rows)} tests agree")
    print("   Full write-up: docs/report/report.pdf")
    if checks.returncode != 0 or not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
