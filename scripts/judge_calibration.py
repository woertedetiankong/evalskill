"""Judge calibration, true success-rate estimation, and paired significance utilities.

Implements:
- Binary judge alignment metrics: TPR (sensitivity), TNR (specificity), Cohen's Kappa
- Rogan-Gladen (1978) bias correction for imperfect binary LLM judges
- Nonparametric bootstrap 95% confidence intervals (Evals for AI Engineers, Ch. 5)
- Paired statistical comparison between two systems (A vs B): paired bootstrap 95% CI
  on delta (B - A) + exact two-sided McNemar's test (Anthropic's Statistical Approach to Model Evals)

Usage:
    # 1. Calibrate a binary LLM judge (and optionally estimate true unlabeled pass rate)
    python judge_calibration.py --test-csv judge_test.csv --obs-passes 170 --obs-total 200

    # 2. Test whether System B significantly beats System A on the same paired task set
    python judge_calibration.py --compare-paired paired_ab.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class AlignmentMetrics:
    n: int
    tp: int
    tn: int
    fp: int
    fn: int
    tpr: float
    tnr: float
    percent_agreement: float
    cohens_kappa: float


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
    n: int
    rate_a: float
    rate_b: float
    delta_b_minus_a: float
    ci_low: float
    ci_high: float
    both_pass: int
    both_fail: int
    a_pass_b_fail: int
    a_fail_b_pass: int
    mcnemar_exact_p: float
    significant_at_05: bool
    note: str


def compute_alignment(human: list[bool], judge: list[bool]) -> AlignmentMetrics:
    if len(human) != len(judge) or not human:
        raise ValueError("human and judge must be non-empty lists of equal length")
    tp = sum(h and j for h, j in zip(human, judge))
    tn = sum((not h) and (not j) for h, j in zip(human, judge))
    fp = sum((not h) and j for h, j in zip(human, judge))
    fn = sum(h and (not j) for h, j in zip(human, judge))
    n = len(human)
    tpr = tp / (tp + fn) if (tp + fn) else 0.0
    tnr = tn / (tn + fp) if (tn + fp) else 0.0
    p_o = (tp + tn) / n
    p_h_pos = (tp + fn) / n
    p_j_pos = (tp + fp) / n
    p_e = p_h_pos * p_j_pos + (1 - p_h_pos) * (1 - p_j_pos)
    kappa = (p_o - p_e) / (1 - p_e) if (1 - p_e) > 1e-12 else 1.0
    return AlignmentMetrics(
        n=n, tp=tp, tn=tn, fp=fp, fn=fn,
        tpr=round(tpr, 4), tnr=round(tnr, 4),
        percent_agreement=round(p_o, 4), cohens_kappa=round(kappa, 4),
    )


def rogan_gladen(p_obs: float, tpr: float, tnr: float, min_denom: float = 0.05) -> float | None:
    denom = tpr + tnr - 1.0
    if denom < min_denom:
        return None
    raw = (p_obs + tnr - 1.0) / denom
    return max(0.0, min(1.0, raw))


def estimate_true_pass_rate(
    human_test: list[bool],
    judge_test: list[bool],
    obs_passes: int,
    obs_total: int,
    n_boot: int = 2000,
    seed: int = 42,
) -> CorrectedEstimate:
    """Correct observed unlabeled judge pass rate using Rogan-Gladen + bootstrap CI."""
    if obs_total <= 0 or not (0 <= obs_passes <= obs_total):
        raise ValueError("obs_passes must be in [0, obs_total] with obs_total > 0")
    metrics = compute_alignment(human_test, judge_test)
    p_obs = obs_passes / obs_total
    point = rogan_gladen(p_obs, metrics.tpr, metrics.tnr)
    if point is None:
        return CorrectedEstimate(
            observed_rate=round(p_obs, 4),
            corrected_rate=None, ci_low=None, ci_high=None, reliable=False,
            note="Judge accuracy too close to chance (TPR + TNR - 1 < 0.05); improve judge first.",
        )

    rng = random.Random(seed)
    pairs = list(zip(human_test, judge_test))
    n_test = len(pairs)
    samples: list[float] = []
    for _ in range(n_boot):
        boot_pairs = [pairs[rng.randrange(n_test)] for _ in range(n_test)]
        b_h, b_j = zip(*boot_pairs)
        bm = compute_alignment(list(b_h), list(b_j))
        b_passes = sum(1 for _ in range(obs_total) if rng.random() < p_obs)
        est = rogan_gladen(b_passes / obs_total, bm.tpr, bm.tnr)
        if est is not None:
            samples.append(est)

    if len(samples) < n_boot * 0.5:
        return CorrectedEstimate(
            observed_rate=round(p_obs, 4),
            corrected_rate=round(point, 4), ci_low=None, ci_high=None, reliable=False,
            note="Bootstrap unstable; collect more test labels or improve judge.",
        )

    samples.sort()
    ci_low = samples[int(0.025 * len(samples))]
    ci_high = samples[int(0.975 * len(samples))]
    return CorrectedEstimate(
        observed_rate=round(p_obs, 4),
        corrected_rate=round(point, 4),
        ci_low=round(ci_low, 4),
        ci_high=round(ci_high, 4),
        reliable=True,
        note="OK" if (metrics.tpr >= 0.85 and metrics.tnr >= 0.85) else "Wide CI expected; consider improving judge.",
    )


def exact_mcnemar_p(b_only: int, a_only: int) -> float:
    """Two-sided exact binomial McNemar's test p-value on discordant pairs."""
    n = b_only + a_only
    if n == 0:
        return 1.0
    k = min(b_only, a_only)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def compare_paired_systems(
    results_a: list[bool],
    results_b: list[bool],
    n_boot: int = 4000,
    seed: int = 42,
) -> PairedComparison:
    """Compare System A vs System B on the exact same paired task list."""
    if len(results_a) != len(results_b) or not results_a:
        raise ValueError("results_a and results_b must be non-empty lists of equal length")
    n = len(results_a)
    both_pass = sum(a and b for a, b in zip(results_a, results_b))
    both_fail = sum((not a) and (not b) for a, b in zip(results_a, results_b))
    a_pass_b_fail = sum(a and (not b) for a, b in zip(results_a, results_b))
    a_fail_b_pass = sum((not a) and b for a, b in zip(results_a, results_b))

    rate_a = sum(results_a) / n
    rate_b = sum(results_b) / n
    delta = rate_b - rate_a
    p_val = exact_mcnemar_p(a_fail_b_pass, a_pass_b_fail)

    rng = random.Random(seed)
    diffs = [int(b) - int(a) for a, b in zip(results_a, results_b)]
    boot_deltas = sorted(
        sum(diffs[rng.randrange(n)] for _ in range(n)) / n
        for _ in range(n_boot)
    )
    ci_low = boot_deltas[int(0.025 * n_boot)]
    ci_high = boot_deltas[int(0.975 * n_boot)]
    sig = p_val < 0.05 and (ci_low > 0.0 or ci_high < 0.0)
    if sig:
        direction = "B outperforms A" if delta > 0 else "A outperforms B"
        note = f"Statistically significant ({direction}, McNemar p={p_val:.4f})."
    else:
        note = "Inconclusive at alpha=0.05; expand task set, increase repeats, or inspect discordant transcripts."
    return PairedComparison(
        n=n,
        rate_a=round(rate_a, 4),
        rate_b=round(rate_b, 4),
        delta_b_minus_a=round(delta, 4),
        ci_low=round(ci_low, 4),
        ci_high=round(ci_high, 4),
        both_pass=both_pass,
        both_fail=both_fail,
        a_pass_b_fail=a_pass_b_fail,
        a_fail_b_pass=a_fail_b_pass,
        mcnemar_exact_p=round(p_val, 4),
        significant_at_05=sig,
        note=note,
    )


def _parse_bool(val: str) -> bool:
    v = val.strip().lower()
    if v in {"1", "true", "pass", "yes", "y"}:
        return True
    if v in {"0", "false", "fail", "no", "n"}:
        return False
    raise ValueError(f"Unrecognized boolean label: {val!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate an LLM judge or run paired A/B significance tests.")
    parser.add_argument("--test-csv", type=Path, help="CSV with columns: human,judge")
    parser.add_argument("--obs-passes", type=int, help="Observed judge Pass count on unlabeled run")
    parser.add_argument("--obs-total", type=int, help="Total traces in unlabeled run")
    parser.add_argument("--compare-paired", type=Path, help="CSV with columns: a,b (paired binary pass/fail)")
    parser.add_argument("--n-boot", type=int, default=2000)
    args = parser.parse_args()

    out: dict[str, object] = {}
    if args.test_csv is not None:
        human, judge = [], []
        with args.test_csv.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                human.append(_parse_bool(row["human"]))
                judge.append(_parse_bool(row["judge"]))
        out["alignment"] = asdict(compute_alignment(human, judge))
        if args.obs_passes is not None and args.obs_total is not None:
            out["estimate"] = asdict(
                estimate_true_pass_rate(human, judge, args.obs_passes, args.obs_total, n_boot=args.n_boot)
            )

    if args.compare_paired is not None:
        res_a, res_b = [], []
        with args.compare_paired.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                res_a.append(_parse_bool(row["a"]))
                res_b.append(_parse_bool(row["b"]))
        out["paired_comparison"] = asdict(compare_paired_systems(res_a, res_b, n_boot=max(args.n_boot, 2000)))

    if not out:
        parser.error("Provide --test-csv and/or --compare-paired.")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
