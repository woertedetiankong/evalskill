"""Every number the script gives, on data whose answer is known by hand or by simulation. Run: python -m unittest discover tests"""

import contextlib
import io
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import judge_calibration as jc  # noqa: E402


def labels(tp, fn, tn, fp):
    return [True] * (tp + fn) + [False] * (tn + fp), [True] * tp + [False] * fn + [False] * tn + [True] * fp


def cli(*args, **files):
    """Run the command line on CSV texts; return its JSON."""
    with tempfile.TemporaryDirectory() as folder:
        out = io.StringIO()
        argv = []
        for arg in args:
            if arg in files:
                path = Path(folder) / f"{arg}.csv"
                path.write_text(files[arg])
                arg = str(path)
            argv.append(arg)
        with contextlib.redirect_stdout(out):
            jc.main(argv)
        return json.loads(out.getvalue())


class Alignment(unittest.TestCase):
    def test_a_table_worked_out_by_hand(self):
        # 40 right passes, 10 missed, 30 right fails, 20 let through. Agreement 0.70, by chance 0.5*0.6+0.5*0.4 = 0.50.
        m = jc.compute_alignment(*labels(40, 10, 30, 20))
        self.assertEqual((m.tpr, m.tnr, m.percent_agreement, m.cohens_kappa), (0.8, 0.6, 0.7, 0.4))
        self.assertEqual(m.note, "OK")

    def test_high_agreement_can_mean_nothing(self):
        # The judge passes everything; 90 of 100 are good. 90% agreement, kappa 0.
        m = jc.compute_alignment(*labels(90, 0, 0, 10))
        self.assertEqual((m.percent_agreement, m.cohens_kappa, m.tnr), (0.9, 0.0, 0.0))

    def test_one_kind_of_label_gives_no_score_instead_of_a_perfect_or_a_zero_one(self):
        m = jc.compute_alignment([True] * 20, [True] * 20)
        self.assertIsNone(m.tnr)
        self.assertIsNone(m.cohens_kappa)
        self.assertIn("Only one kind", m.note)


class Correction(unittest.TestCase):
    def test_rogan_gladen_gives_back_the_truth_it_was_made_from(self):
        for truth in (0.0, 0.3, 0.7, 0.95, 1.0):
            for tpr, tnr in ((0.9, 0.8), (0.7, 0.95), (1.0, 1.0)):
                observed = truth * tpr + (1 - truth) * (1 - tnr)
                self.assertAlmostEqual(jc.rogan_gladen(observed, tpr, tnr), truth)
        self.assertIsNone(jc.rogan_gladen(0.5, 0.5, 0.5))
        self.assertEqual(jc.rogan_gladen(0.05, 0.9, 0.9), 0.0)  # below what the judge's own errors give

    def test_a_judge_with_no_mistake_on_few_labels_still_has_an_interval(self):
        e = jc.estimate_true_pass_rate(*labels(10, 0, 10, 0), 40, 40)
        self.assertEqual(e.corrected_rate, 1.0)
        self.assertLess(e.ci_low, 0.96)
        self.assertFalse(e.reliable)

    def test_labels_of_one_kind_are_named_as_the_problem(self):
        e = jc.estimate_true_pass_rate([True] * 20, [True] * 20, 40, 40)
        self.assertIsNone(e.corrected_rate)
        self.assertIn("all Pass or all Fail", e.note)

    def test_the_interval_holds_the_truth_about_19_times_in_20(self):
        rng, held, reps = random.Random(5), 0, 300
        for _ in range(reps):
            tp = sum(rng.random() < 0.95 for _ in range(40))
            tn = sum(rng.random() < 0.90 for _ in range(40))
            seen = sum(rng.random() < (0.95 if rng.random() < 0.95 else 0.10) for _ in range(200))
            e = jc.estimate_true_pass_rate(*labels(tp, 40 - tp, tn, 40 - tn), seen, 200, n_boot=400)
            held += e.ci_low <= 0.95 <= e.ci_high
        self.assertGreater(held / reps, 0.91)


class Paired(unittest.TestCase):
    def test_exact_mcnemar_by_hand(self):
        self.assertAlmostEqual(jc.exact_mcnemar_p(10, 2), 2 * (1 + 12 + 66) / 4096)
        self.assertEqual(jc.exact_mcnemar_p(0, 0), 1.0)
        self.assertEqual(jc.exact_mcnemar_p(5, 0), 0.0625)  # five tasks are never enough
        self.assertEqual(jc.exact_mcnemar_p(6, 0), 0.03125)

    def test_one_run_per_task(self):
        # 30 both pass, 4 both fail, 10 only B, 2 only A: B - A = 8/46.
        a = [True] * 30 + [False] * 4 + [False] * 10 + [True] * 2
        b = [True] * 30 + [False] * 4 + [True] * 10 + [False] * 2
        c = jc.compare_paired_systems(a, b)
        self.assertEqual((c.tasks, len(c.better), len(c.worse)), (46, 10, 2))
        self.assertAlmostEqual(c.delta_b_minus_a, 8 / 46, places=4)
        self.assertTrue(c.significant_at_05)
        self.assertTrue(0 < c.ci_low < 8 / 46 < c.ci_high)

    def test_the_sign_flip_test_is_mcnemar_when_there_is_one_run_per_task(self):
        for up, down in ((10, 2), (6, 0), (3, 3), (9, 4)):
            self.assertAlmostEqual(jc.sign_flip_p([1.0] * up + [-1.0] * down), jc.exact_mcnemar_p(up, down))

    def test_one_task_that_broke_is_not_a_worse_system(self):
        # Ten runs each of twelve tasks; one task goes from always to never. As 120 separate rows this looks certain.
        a = {f"t{i}": [True] * 10 for i in range(12)}
        b = a | {"t3": [False] * 10}
        c = jc.compare_paired_tasks(a, b)
        self.assertLess(jc.exact_mcnemar_p(0, 10), 0.01)
        self.assertFalse(c.significant_at_05)
        self.assertEqual(c.worse, ["t3"])
        self.assertIn("Fewer than 6 tasks", c.note)

    def test_a_task_missing_on_one_side_is_refused(self):
        with self.assertRaises(ValueError):
            jc.compare_paired_tasks({"x": [True], "y": [True]}, {"x": [True]})


class Trials(unittest.TestCase):
    def test_by_hand(self):
        self.assertEqual(jc.pass_all_k(3, 3, 3), 1.0)
        self.assertAlmostEqual(jc.pass_all_k(4, 5, 3), 4 / 10)
        self.assertAlmostEqual(jc.pass_any_k(1, 5, 3), 6 / 10)
        self.assertIsNone(jc.pass_all_k(2, 2, 3))

    def test_pass_all_k_is_right_on_average_where_the_plain_power_is_too_high(self):
        rng, p, runs, k = random.Random(3), 0.8, 5, 3
        counts = [sum(rng.random() < p for _ in range(runs)) for _ in range(20000)]
        self.assertAlmostEqual(sum(jc.pass_all_k(c, runs, k) for c in counts) / len(counts), p**k, delta=0.01)
        self.assertGreater(sum((c / runs) ** k for c in counts) / len(counts), p**k + 0.03)

    def test_wilson_against_published_values(self):
        low, high = jc.wilson(3, 3)
        self.assertAlmostEqual(low, 0.4385, places=3)
        self.assertEqual(high, 1.0)
        low, high = jc.wilson(8, 10)
        self.assertAlmostEqual(low, 0.4902, places=3)
        self.assertAlmostEqual(high, 0.9433, places=3)


class Plan(unittest.TestCase):
    def test_runs_to_see_a_failure(self):
        self.assertEqual([jc.runs_to_see(f) for f in (0.5, 0.3, 0.1, 0.05)], [5, 9, 29, 59])
        self.assertGreaterEqual(1 - 0.9**29, 0.95)
        self.assertLess(1 - 0.9**28, 0.95)

    def test_tasks_to_detect_finds_the_difference_in_about_4_of_5_tries(self):
        n = jc.tasks_to_detect(0.10, 0.20)
        self.assertTrue(140 <= n <= 155)
        rng, found, reps = random.Random(4), 0, 1500
        for _ in range(reps):
            draws = [rng.random() for _ in range(n)]
            up, down = sum(d < 0.15 for d in draws), sum(0.15 <= d < 0.20 for d in draws)
            found += abs(up - down) / math.sqrt(up + down - (up - down) ** 2 / n) > 1.96
        self.assertAlmostEqual(found / reps, 0.80, delta=0.05)


class CommandLine(unittest.TestCase):
    def test_every_mode(self):
        out = cli("--test-csv", "one", "--obs-passes", "9", "--obs-total", "10", one="human,judge\n" + "pass,1\nfail,0\n" * 40)
        self.assertEqual(out["alignment"]["tnr"], 1.0)
        self.assertAlmostEqual(out["estimate"]["corrected_rate"], 0.9)
        out = cli("--compare-paired", "two", two="task,a,b\nx,1,1\nx,1,\ny,0,1\n")["paired_comparison"]
        self.assertEqual((out["tasks"], out["runs_a"], out["runs_b"], out["better"]), (2, 3, 2, ["y"]))
        out = cli("--compare-paired", "two", two="a,b\n1,1\n0,1\n")["paired_comparison"]
        self.assertEqual((out["tasks"], out["better"]), (2, ["row 2"]))
        out = cli("--trials", "runs", "-k", "2", runs="task,passed\nx,1\nx,0\ny,1\ny,1\n")["trials"]
        self.assertEqual((out["mean_pass^2"], out["sometimes_failed"]), (0.5, ["x"]))
        self.assertEqual(cli("--plan-fail-rate", "0.1")["runs_per_task"], 29)

    def test_half_an_instruction_is_refused_and_not_ignored(self):
        for argv in (["--obs-passes", "3"], ["--plan-delta", "0.1"], []):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                jc.main(argv)


if __name__ == "__main__":
    unittest.main()
