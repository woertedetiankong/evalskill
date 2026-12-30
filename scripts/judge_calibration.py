"""Numbers for evals: can a judge be trusted, is B better than A, how steady is a task, how many runs are needed.

Standard library only. Prints JSON. Every CSV has a header row; labels are 1/0, true/false, pass/fail or yes/no.

    # 1. A model judge against a person's labels; with --obs-*, the true pass rate behind the judge's count
    python judge_calibration.py --test-csv labels.csv                       # columns: human,judge
    python judge_calibration.py --test-csv labels.csv --obs-passes 170 --obs-total 200

    # 2. Version A against version B on the same tasks
    python judge_calibration.py --compare-paired ab.csv                     # columns: a,b        one row per task
    python judge_calibration.py --compare-paired ab_runs.csv                # columns: task,a,b   several rows per task
      Repeats need the task column: runs of one task are not independent tasks. Leave a cell empty when one side has
      fewer runs of a task.

    # 3. Repeated runs of each task: pass rate, pass^k, pass@k
    python judge_calibration.py --trials runs.csv -k 3                      # columns: task,passed

    # 4. Before a run: how many
    python judge_calibration.py --plan-fail-rate 0.1                        # runs of one task to see a 10% failure
    python judge_calibration.py --plan-delta 0.1 --plan-discordant 0.2      # tasks to see a 10-point difference
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from dataclasses import asdict, dataclass
from pathlib import Path

FEW = 30
"""Fewer human Pass (or Fail) labels than this: TPR (or TNR) is a rough guess, and the output says so."""


@dataclass
class AlignmentMetrics:
    n: int
    tp: int
    tn: int
    fp: int
    fn: int
    tpr: float | None
    """Of what the person passed, the share the judge passed. None: the person passed nothing."""
    tnr: float | None
    """Of what the person failed, the share the judge failed. None: the person failed nothing."""
    percent_agreement: float
    cohens_kappa: float | None
    """None: both gave every item the same label, so agreement says nothing."""
    note: str


@dataclass
class CorrectedEstimate:
    observed_rate: float
    corrected_rate: float | None
    ci_low: float | None
    ci_high: float | None
    reliable: bool
    note: str


@dataclass
class PairedComparison:
    tasks: int
    runs_a: int
    runs_b: int
    rate_a: float
    rate_b: float
    delta_b_minus_a: float
    ci_low: float
    ci_high: float
    better: list[str]
    worse: list[str]
    p_value: float
    test: str
    significant_at_05: bool
    note: str


def _counts(human: list[bool], judge: list[bool]) -> tuple[int, int, int, int]:
    if len(human) != len(judge) or not human:
        raise ValueError("human and judge must be non-empty lists of equal length")
    pairs = list(zip(human, judge))
    tp = sum(h and j for h, j in pairs)
    tn = sum(not h and not j for h, j in pairs)
    fp = sum(not h and j for h, j in pairs)
    return tp, tn, fp, len(pairs) - tp - tn - fp


def compute_alignment(human: list[bool], judge: list[bool]) -> AlignmentMetrics:
    tp, tn, fp, fn = _counts(human, judge)
    n, passes, fails = tp + tn + fp + fn, tp + fn, tn + fp
    p_o = (tp + tn) / n
    p_e = (passes * (tp + fp) + fails * (tn + fn)) / n**2
    notes = []
    if passes < FEW or fails < FEW:
        notes.append(f"{passes} human Pass and {fails} human Fail labels; aim for {FEW} or more of each.")
    if not passes or not fails:
        notes.append("Only one kind of label: add examples of the other, or the judge cannot be checked.")
    return AlignmentMetrics(
        n=n, tp=tp, tn=tn, fp=fp, fn=fn,
        tpr=round(tp / passes, 4) if passes else None,
        tnr=round(tn / fails, 4) if fails else None,
        percent_agreement=round(p_o, 4),
        cohens_kappa=None if p_e > 1 - 1e-12 else round((p_o - p_e) / (1 - p_e), 4),
        note=" ".join(notes) or "OK",
    )


def rogan_gladen(p_obs: float, tpr: float, tnr: float, min_denom: float = 0.05) -> float | None:
    """The true pass rate behind an observed one (Rogan and Gladen, 1978). None: the judge is close to a coin flip."""
    denom = tpr + tnr - 1.0
    if denom < min_denom:
        return None
    return max(0.0, min(1.0, (p_obs + tnr - 1.0) / denom))


def estimate_true_pass_rate(
    human_test: list[bool],
    judge_test: list[bool],
    obs_passes: int,
    obs_total: int,
    n_boot: int = 4000,
    seed: int = 42,
) -> CorrectedEstimate:
    """The corrected rate with a 95% interval.

    The interval draws TPR, TNR and the observed rate from Beta(successes + 1/2, failures + 1/2). Resampling the
    labels instead gives a width of zero for a judge that made no mistake on a handful of labels.
    """
    if obs_total <= 0 or not 0 <= obs_passes <= obs_total:
        raise ValueError("obs_passes must be in [0, obs_total] with obs_total > 0")
    tp, tn, fp, fn = _counts(human_test, judge_test)
    p_obs = obs_passes / obs_total

    def unusable(note: str, point: float | None = None) -> CorrectedEstimate:
        rounded = None if point is None else round(point, 4)
        return CorrectedEstimate(round(p_obs, 4), rounded, None, None, False, note)

    if not tp + fn or not tn + fp:
        return unusable("The labels are all Pass or all Fail; TPR and TNR both need examples.")
    point = rogan_gladen(p_obs, tp / (tp + fn), tn / (tn + fp))
    if point is None:
        return unusable("The judge is close to chance (TPR + TNR - 1 < 0.05); improve it first.")
    rng = random.Random(seed)
    draw = rng.betavariate
    drawn = (
        rogan_gladen(
            draw(obs_passes + 0.5, obs_total - obs_passes + 0.5), draw(tp + 0.5, fn + 0.5), draw(tn + 0.5, fp + 0.5)
        )
        for _ in range(n_boot)
    )
    samples = sorted(value for value in drawn if value is not None)
    if len(samples) < n_boot * 0.9:
        return unusable("Too uncertain for an interval; label more examples or improve the judge.", point)
    few = min(tp + fn, tn + fp) < FEW
    return CorrectedEstimate(
        observed_rate=round(p_obs, 4),
        corrected_rate=round(point, 4),
        ci_low=round(samples[int(0.025 * len(samples))], 4),
        ci_high=round(samples[int(0.975 * len(samples))], 4),
        reliable=not few,
        note=f"Fewer than {FEW} labels of one kind: use the interval, not the point." if few else "OK",
    )


def exact_mcnemar_p(b_only: int, a_only: int) -> float:
    """Two-sided exact McNemar p-value from the tasks only one side passed. With fewer than 6 it cannot reach 0.05."""
    n = b_only + a_only
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b_only, a_only) + 1)) / 2**n
    return min(1.0, 2.0 * tail)


def sign_flip_p(deltas: list[float], n_perm: int = 20000, seed: int = 42) -> float:
    """Two-sided: how often a mean at least this large comes up when each task's difference may as well have had the
    other sign. Exact up to 14 tasks that differ. For one run per task this is the exact McNemar test."""
    moved = [d for d in deltas if abs(d) > 1e-12]
    if not moved:
        return 1.0
    seen = abs(sum(moved)) - 1e-9
    if len(moved) <= 14:
        sums = [0.0]
        for d in moved:
            sums = [s + d for s in sums] + [s - d for s in sums]
        return sum(abs(s) >= seen for s in sums) / len(sums)
    rng = random.Random(seed)
    hits = sum(abs(sum(d if rng.random() < 0.5 else -d for d in moved)) >= seen for _ in range(n_perm))
    return (hits + 1) / (n_perm + 1)


def compare_paired_tasks(
    a: dict[str, list[bool]], b: dict[str, list[bool]], n_boot: int = 4000, seed: int = 42
) -> PairedComparison:
    """A against B on the same tasks, each with one or more runs. The task is the unit, not the run."""
    if not a or set(a) != set(b) or not all(a.values()) or not all(b.values()):
        raise ValueError("both sides need at least one result for every task")
    names = list(a)
    mean = lambda runs: sum(runs) / len(runs)  # noqa: E731
    deltas = [mean(b[t]) - mean(a[t]) for t in names]
    n, delta = len(names), sum(deltas) / len(names)
    single = all(len(a[t]) == len(b[t]) == 1 for t in names)
    better = [t for t, d in zip(names, deltas) if d > 1e-12]
    worse = [t for t, d in zip(names, deltas) if d < -1e-12]
    p = exact_mcnemar_p(len(better), len(worse)) if single else sign_flip_p(deltas, seed=seed)
    rng = random.Random(seed)
    boots = sorted(sum(rng.choices(deltas, k=n)) / n for _ in range(n_boot))
    low, high = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]
    significant = p < 0.05 and (low > 0 or high < 0)
    if significant:
        note = "B is better than A on tasks like these." if delta > 0 else "A is better than B on tasks like these."
    elif len(better) + len(worse) < 6:
        note = "Fewer than 6 tasks differ, which can never reach p < 0.05. Read the transcripts of the tasks that differ."
    else:
        note = "Could be noise. Add tasks (repeats help less), or read the transcripts of the tasks that differ."
    return PairedComparison(
        tasks=n, runs_a=sum(map(len, a.values())), runs_b=sum(map(len, b.values())),
        rate_a=round(sum(map(mean, a.values())) / n, 4), rate_b=round(sum(map(mean, b.values())) / n, 4),
        delta_b_minus_a=round(delta, 4), ci_low=round(low, 4), ci_high=round(high, 4),
        better=better, worse=worse, p_value=round(p, 4),
        test="exact McNemar" if single else "sign flip over tasks", significant_at_05=significant, note=note,
    )


def compare_paired_systems(results_a: list[bool], results_b: list[bool], n_boot: int = 4000, seed: int = 42):
    """One run per task: two lists in the same task order."""
    if len(results_a) != len(results_b) or not results_a:
        raise ValueError("results_a and results_b must be non-empty lists of equal length")
    named = lambda results: {f"row {i}": [r] for i, r in enumerate(results, 1)}  # noqa: E731
    return compare_paired_tasks(named(results_a), named(results_b), n_boot, seed)


def pass_all_k(passes: int, runs: int, k: int) -> float | None:
    """pass^k from `runs` runs: the chance that k runs drawn from them all passed. None: fewer than k runs.
    (passes / runs) ** k is too high on average when runs are few."""
    return None if runs < k else math.comb(passes, k) / math.comb(runs, k)


def pass_any_k(passes: int, runs: int, k: int) -> float | None:
    """pass@k: the chance that at least one of k runs passed."""
    return None if runs < k else 1 - math.comb(runs - passes, k) / math.comb(runs, k)


def wilson(passes: int, runs: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval of a pass rate."""
    p, zz = passes / runs, z * z / runs
    middle, half = p + zz / 2, z * math.sqrt(p * (1 - p) / runs + zz / (4 * runs))
    return max(0.0, (middle - half) / (1 + zz)), min(1.0, (middle + half) / (1 + zz))


def summarize_trials(tasks: dict[str, list[bool]], k: int) -> dict[str, object]:
    rows, short = {}, []
    for name, runs in tasks.items():
        c, n = sum(runs), len(runs)
        low, high = wilson(c, n)
        if n < k:
            short.append(name)
        rows[name] = {"passed": c, "runs": n, "ci": [round(low, 3), round(high, 3)],
                      f"pass^{k}": _round(pass_all_k(c, n, k)), f"pass@{k}": _round(pass_any_k(c, n, k))}  # fmt: skip
    full = [t for t in tasks if t not in short]
    average = lambda key: round(sum(rows[t][key] for t in full) / len(full), 4) if full else None  # noqa: E731
    return {"tasks": rows, "mean_pass_rate": round(sum(sum(r) / len(r) for r in tasks.values()) / len(tasks), 4),
            f"mean_pass^{k}": average(f"pass^{k}"), f"mean_pass@{k}": average(f"pass@{k}"),
            "sometimes_failed": [t for t, r in tasks.items() if 0 < sum(r) < len(r)],
            "always_failed": [t for t, r in tasks.items() if not sum(r)],
            f"fewer_than_{k}_runs": short}  # fmt: skip


def runs_to_see(fail_rate: float, sure: float = 0.95) -> int:
    """Runs of one task needed to see a failure of this rate at least once. Also: this many passes in a row are what
    it takes to say, with this confidence, that the failure rate is below it."""
    if not 0 < fail_rate < 1:
        raise ValueError("the failure rate must be between 0 and 1")
    return math.ceil(math.log(1 - sure) / math.log(1 - fail_rate) - 1e-9)


def tasks_to_detect(delta: float, discordant: float) -> int:
    """Tasks (one run each, both versions) to see a true difference `delta` in 4 of 5 comparisons at 0.05.
    `discordant`: the share of tasks on which the versions differ."""
    if not 0 < abs(delta) <= discordant <= 1:
        raise ValueError("need 0 < |delta| <= discordant <= 1")
    return math.ceil((1.96 + 0.8416) ** 2 * (discordant - delta**2) / delta**2 - 1e-9) or 1


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def _parse_bool(val: str) -> bool:
    v = val.strip().lower()
    if v in {"1", "true", "pass", "yes", "y"}:
        return True
    if v in {"0", "false", "fail", "no", "n"}:
        return False
    raise ValueError(f"Unrecognized boolean label: {val!r}")


def _read(path: Path, *columns: str) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    missing = [c for c in columns if not rows or c not in rows[0]]
    if missing:
        raise SystemExit(f"{path}: needs a header row and data with the column(s) {', '.join(missing)}")
    return rows


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test-csv", type=Path, help="CSV with columns: human,judge")
    parser.add_argument("--obs-passes", type=int, help="the judge's Pass count on the unlabeled runs")
    parser.add_argument("--obs-total", type=int, help="how many unlabeled runs it judged")
    parser.add_argument("--compare-paired", type=Path, help="CSV with columns: a,b or task,a,b")
    parser.add_argument("--trials", type=Path, help="CSV with columns: task,passed")
    parser.add_argument("-k", type=int, default=3, help="k of pass^k and pass@k (default 3)")
    parser.add_argument("--plan-fail-rate", type=float)
    parser.add_argument("--plan-delta", type=float)
    parser.add_argument("--plan-discordant", type=float)
    parser.add_argument("--n-boot", type=int, default=4000)
    args = parser.parse_args(argv)
    if (args.obs_passes is None) != (args.obs_total is None) or (args.obs_total is not None and not args.test_csv):
        parser.error("--obs-passes and --obs-total go together, with --test-csv.")
    if (args.plan_delta is None) != (args.plan_discordant is None):
        parser.error("--plan-delta and --plan-discordant go together.")

    out: dict[str, object] = {}
    if args.test_csv:
        rows = _read(args.test_csv, "human", "judge")
        human, judge = ([_parse_bool(row[c]) for row in rows] for c in ("human", "judge"))
        out["alignment"] = asdict(compute_alignment(human, judge))
        if args.obs_total is not None:
            found = estimate_true_pass_rate(human, judge, args.obs_passes, args.obs_total, args.n_boot)
            out["estimate"] = asdict(found)
    if args.compare_paired:
        rows = _read(args.compare_paired, "a", "b")
        sides: tuple[dict[str, list[bool]], dict[str, list[bool]]] = ({}, {})
        for i, row in enumerate(rows, 1):
            for side, column in zip(sides, ("a", "b")):
                runs = side.setdefault(row.get("task") or f"row {i}", [])
                if (row[column] or "").strip():
                    runs.append(_parse_bool(row[column]))
        out["paired_comparison"] = asdict(compare_paired_tasks(*sides, n_boot=args.n_boot))
    if args.trials:
        tasks: dict[str, list[bool]] = {}
        for row in _read(args.trials, "task", "passed"):
            tasks.setdefault(row["task"], []).append(_parse_bool(row["passed"]))
        out["trials"] = summarize_trials(tasks, args.k)
    if args.plan_fail_rate is not None:
        out["runs_per_task"] = runs_to_see(args.plan_fail_rate)
    if args.plan_delta is not None:
        out["tasks"] = tasks_to_detect(args.plan_delta, args.plan_discordant)
    if not out:
        parser.error("Nothing to do: see the examples in --help.")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
