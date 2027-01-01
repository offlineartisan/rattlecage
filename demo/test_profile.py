#!/usr/bin/env python3
"""Offline checks for the installed profile CLI. No perf or compiler required."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CLI = (
    Path(__file__).resolve().parents[1] / ".agents/skills/rattlecage-profile/scripts/rc_profile.py"
)
BUILD = ("--backend", "scalar", "--compiler", "cc 1", "--flags=-O2", "--revision", "abc")
STACKS = """# equal-weight CPU samples
app;dot;dot 30
app;dot;dot 10
app;other;dot 10
app;mix samples 20
app;copy 10
app;[unknown] 20
"""
REUSE = {
    "fit": "reuse",
    "operation": "dot",
    "evidence": "test fixture",
    "factor": 2,
    "basis": "assumed",
}


class ProfileTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.env = dict(os.environ, HOME=directory.name, PATH=directory.name)

    def cli(self, *args, fail=False):
        result = subprocess.run(
            [sys.executable, CLI, *args],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotIn("Traceback", result.stderr)
        if fail:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def load(
        self,
        name,
        stacks=STACKS,
        workload="render",
        command="render --input a",
        cpu="test CPU",
        fail=False,
        leads=None,
        objective=None,
        kernel=None,
    ):
        (self.root / "audio.folded").write_text(stacks)
        return self.cli(
            "import",
            *BUILD,
            "--out",
            name,
            "--workload",
            workload,
            "--command",
            command,
            "--cpu",
            cpu,
            "--sampler",
            "clock 99 Hz",
            "--folded",
            "audio.folded",
            *(("--leads", leads) if leads else ()),
            *(("--objective", objective) if objective else ()),
            *(("--kernel-objective", kernel) if kernel else ()),
            fail=fail,
        )

    def example(self, key, index=0):
        doc = CLI.parents[1] / "SEARCH.md"
        for block in doc.read_text().split("```json\n")[1:]:
            example = json.loads(block.split("```")[0])
            if key in example:
                if not index:
                    return example
                index -= 1
        self.fail(f"missing example for {key}")

    def test_fixed_operation_comparison(self):
        path = self.root / "objective.json"
        obj = self.example("operation")
        path.write_text(json.dumps(obj))
        self.load("before", objective=path)
        path.write_text(json.dumps(obj, sort_keys=True))
        self.load("after", objective=path)
        compare = ("compare", "before", "after", "--metric")
        self.assertIn("2.000x", self.cli(*compare, "lower", "us/block", "4", "2"))
        for direction, unit in (("higher", "us/block"), ("lower", "ms")):
            self.assertIn("objective", self.cli(*compare, direction, unit, "4", "2", fail=True))
        self.load("legacy")
        for field in obj:
            new = "higher" if field == "direction" else "different"
            path.write_text(json.dumps({**obj, field: new}))
            self.load(field, objective=path)
        for other in (*obj, "legacy"):
            error = self.cli("compare", "before", other, "--allow-command-change", fail=True)
            self.assertIn("objective", error)
        saved = json.loads((self.root / "before/profile.json").read_text())
        self.assertEqual(saved["objective"], obj)

    def objectives(self):
        public = self.root / "objective.json"
        kernel = self.root / "kernel.json"
        public.write_text(json.dumps(self.example("operation")))
        kernel.write_text(json.dumps(self.example("operation", 1)))
        return public, kernel

    def test_paired_objectives_and_separate_directions(self):
        public, kernel = self.objectives()
        for run in ("before", "after"):
            self.load(run, objective=public, kernel=kernel)
        compare = ("compare", "before", "after")
        elapsed = ("--metric", "lower", "us/block", "100", "80")
        rate = ("--kernel-metric", "higher", "samples/s", "100", "90")
        self.assertIn("effects unknown", self.cli(*compare))
        result = self.cli(*compare, *elapsed, *rate)
        self.assertIn("kernel_objective.operation", result)
        self.assertIn("ratio 1.250x", result)
        self.assertIn("ratio 0.900x", result)
        for args in (elapsed, rate, (*elapsed, "--kernel-metric", "lower", "samples/s", "1", "2"),
                     (*elapsed, "--kernel-metric", "higher", "Hz", "1", "2"),
                     (*elapsed, "--kernel-metric", "higher", "samples/s", "1", "nan")):
            self.cli(*compare, *args, fail=True)
        self.load("single", objective=public)
        self.cli("compare", "single", "single", *elapsed, *rate, fail=True)
        changed = dict(self.example("operation", 1), inputs="different call shape")
        kernel.write_text(json.dumps(changed))
        self.load("changed", objective=public, kernel=kernel)
        for other in ("changed", "single"):
            err = self.cli("compare", "before", other, "--allow-command-change", fail=True)
            self.assertIn("kernel_objective", err)

    def test_kernel_requires_a_distinct_pair_before_capture(self):
        public, kernel = self.objectives()
        self.load("baseline", kernel=kernel, fail=True)
        for bad in ({}, self.example("operation"), dict(self.example("operation", 1), unit="")):
            kernel.write_text(json.dumps(bad))
            err = self.cli("capture", *BUILD, "--out", "reject", "--workload", "w",
                           "--objective", public, "--kernel-objective", kernel,
                           "--", "must-not-run", fail=True)
            self.assertIn("kernel_objective", err)
            self.assertFalse((self.root / "reject").exists())

    def test_matrix_checks_both_objectives_and_exposes_lost_gains(self):
        public, kernel = self.objectives()
        self.load("before", objective=public, kernel=kernel)
        self.load("single", objective=public)
        doc = (CLI.parents[1] / "RUNS.md").read_text()
        header, *rows = doc.split("```csv\n")[1].split("```")[0].splitlines()
        trials = self.root / "trials.csv"
        data = [header] + [str(i) + row[1:] for i in range(1, 25) for row in rows]
        trials.write_text("\n".join(data))
        self.cli("matrix", "single", trials, fail=True)
        cmd = ("matrix", "before", trials)
        result = self.cli(*cmd)
        self.assertIn("combined vs stock  1.250x  faster in 24/24", result)
        self.assertIn("combined vs stock  1.500x  faster in 24/24", result)
        self.assertEqual(result.count("1.000x  faster in 0/24"), 4)
        raw = trials.read_text()
        trials.write_text(raw.replace("combined,80", "combined,90"))
        self.assertIn("combined vs public  0.889x  faster in 0/24", self.cli(*cmd))
        for bad in ("\n".join(data[:-1]), "\n".join(data[:5]), raw + "\n" + rows[0],
                    raw.replace("2,stock", "2,other"), raw.replace("24,", "25,"),
                    raw.replace("pass,pass", "fail,pass", 1),
                    raw.replace("pass,pass", "pass,unknown", 1),
                    raw.replace("samples/s", "Hz", 1), raw.replace("us/block", "ms", 1),
                    raw.replace("combined,80", "combined,inf", 1)):
            trials.write_text(bad)
            self.cli(*cmd, fail=True)

    def test_bad_objective_stops_before_collection(self):
        path = self.root / "objective.json"
        obj = self.example("operation")
        for bad in (None, {}, dict(obj, operation=" "), dict(obj, unit=0),
                    dict(obj, direction="fast"), dict(obj, extra="unknown")):
            path.write_text(json.dumps(bad))
            err = self.cli("capture", *BUILD, "--out", "reject", "--workload", "w",
                           "--objective", path, "--", "must-not-run", fail=True)
            self.assertIn("objective", err)
            self.assertFalse((self.root / "reject").exists())

    def test_independent_leads_are_saved_separately_from_review(self):
        example = self.example("contract")
        path = self.root / "leads.json"
        path.write_text(json.dumps(example))
        self.load("baseline", leads=path)
        path.write_text("{}")
        run = self.root / "baseline"
        self.assertEqual(json.loads((run / "leads.json").read_text()), example)
        self.assertEqual(json.loads((run / "review.json").read_text()), {})
        self.load("plain")
        self.assertFalse((self.root / "plain/leads.json").exists())
        self.cli("compare", run, "plain")

    def test_invalid_leads_fail_before_workload_or_output(self):
        path = self.root / "leads.json"
        path.write_text('{"contract":{"operation":"  "}}')
        error = self.cli("capture", *BUILD, "--out", "baseline", "--workload", "w",
                         "--leads", path, "--", "must-not-run", fail=True)
        self.assertIn("contract.operation", error)
        self.assertFalse((self.root / "baseline").exists())
        path.write_text('{"contract":{"operation":"op","site":"f","evidence":"e","change":"c","test":"t"}}')
        self.assertIn("structural.operation", self.load("bad", leads=path, fail=True))

    def review(self, name, notes):
        (self.root / name / "review.json").write_text(json.dumps(notes))

    def test_read_only_scout_handles_a_trace_without_metadata(self):
        trace = self.root / "supplied.folded"
        trace.write_text(STACKS)
        report = self.cli("report", trace)
        self.assertIn("100 samples", report)
        self.assertIn("50.00%", report)
        self.assertIn("metadata unavailable", report)
        self.cli("compare", trace, trace, fail=True)
        self.assertEqual(list(self.root.iterdir()), [trace])
        self.assertEqual(trace.read_text(), STACKS)

    def test_self_counts_with_recursion_repeats_and_unresolved_samples(self):
        self.load("before")
        data = json.loads((self.root / "before/profile.json").read_text())
        self.assertEqual(len(data["stacks"]), 5)
        self.assertEqual(data["stacks"][0], {"frames": ["app", "dot", "dot"], "count": 40})
        self.review("before", {"dot": REUSE, "copy": {"fit": "systems", "evidence": "copy"}})
        report = self.cli("report", "before", "--top", "1")
        for value in (
            "reuse 50.00%",
            "unresolved 20.00%",
            "systems 10.00%",
            "unreviewed 20.00%",
            "1.333x",
            "assumed",
            "dot (40 samples)",
        ):
            self.assertIn(value, report)
        self.assertNotIn("mix samples", report)

    def test_new_runs_only_and_strict_inputs(self):
        for invalid in ("", "# empty", "main;func", "main;;dot 1", "dot 10%", "dot -1", "dot 0"):
            self.load("bad", invalid, fail=True)
            self.assertFalse((self.root / "bad").exists())
        self.load("old")
        self.review("old", {"dot": REUSE})
        self.load("old", "new 100", fail=True)
        self.assertIn("reuse 50.00%", self.cli("report", "old"))

    def test_invalid_reviews_do_not_inflate_coverage(self):
        self.load("before")
        for leaf, note in (
            ("absent", REUSE),
            ("[unknown]", REUSE),
            ("dot", dict(REUSE, evidence="")),
            ("dot", dict(REUSE, fit="proved")),
            ("dot", dict(REUSE, factor=0)),
            ("dot", dict(REUSE, basis="")),
            ("dot", dict(REUSE, factor=float("inf"))),
        ):
            self.review("before", {leaf: note})
            self.cli("report", "before", fail=True)

    def test_comparison_uses_separate_denominators_and_independent_metrics(self):
        self.load("before")
        self.load("after", "app;dot 50\napp;other 150\n")
        compare = ("compare", "before", "after")
        output = self.cli(*compare)
        self.assertIn("-25.00  dot", output)
        self.assertIn("+75.00  other", output)
        self.assertIn("effect unknown", output)
        self.assertIn("0.800x", self.cli(*compare, "--metric", "lower", "ms", "4", "5"))
        self.assertIn("1.250x", self.cli(*compare, "--metric", "higher", "MB/s", "4", "5"))
        for invalid in ("-1", "0", "nan", "inf"):
            self.cli(*compare, "--metric", "lower", "ms", "4", invalid, fail=True)

    def test_unmatched_comparisons(self):
        self.load("a")
        self.load("b", workload="new input", cpu="other CPU")
        self.load("c", command="variant --input a")
        self.assertIn(
            "workload, cpu", self.cli("compare", "a", "b", "--allow-command-change", fail=True)
        )
        self.cli("compare", "a", "c", fail=True)
        self.cli("compare", "a", "c", "--allow-command-change")

    def test_recurring_obligations_keep_per_workload_shares(self):
        gap = {"fit": "gap", "operation": "recurrence", "evidence": "no state invariant"}
        for name, label in (("a", "x"), ("b", "y"), ("repeat", "x")):
            self.load(name, workload=label)
            self.review(name, {"dot": gap, "mix samples": dict(gap, fit="partial")})
        summary = self.cli("gaps", "a", "b", "repeat")
        self.assertIn("2 distinct workload labels", summary)
        self.assertEqual(summary.count("70.00%"), 3)

    @unittest.skipUnless(sys.platform.startswith("linux"), "live capture is Linux-only")
    def test_live_protocol_without_perf_permissions(self):
        # Fake only the process boundary. Exercise the same parser as live recording.
        fake = self.root / "perf"
        fake.write_text("""#!/bin/sh
case "$1" in
    record)
        while [ "$1" != -- ]; do shift; done
        shift
        printf '%s\\n' "$@" >> calls
        exit "${RECORD_STATUS:-0}" ;;
    script)
        printf 'cpu-clock:u:\\n\\t aa mix (lib one.so)\\n\\t bb caller (app)\\n\\n'
        printf 'cpu-clock:u:\\n\\t cc mix (lib two.so)\\n\\ncpu-clock:u:\\n'
        exit "${DECODE_STATUS:-0}" ;;
    stat) printf 'counters' > "$3" ;;
    *) exit 1 ;;
esac
""")
        fake.chmod(0o755)
        capture = (
            "capture",
            *BUILD,
            "--cpu",
            "test CPU",
            "--workload",
            "render",
            "--out",
            "run",
            "--stat",
            "--",
            "./prog",
            "a b",
            "$(false)",
        )
        for key in ("RECORD_STATUS", "DECODE_STATUS"):
            self.env[key] = "1"
            self.cli(*capture, fail=True)
            self.assertFalse((self.root / "run").exists())
            del self.env[key]
        result = self.cli(*capture)
        self.assertIn("3 samples", result)
        self.assertIn("unresolved 33.33%", result)
        self.assertIn("leading caller  caller (app)", result)
        self.assertIn("mix (lib one.so)", result)
        self.assertIn("mix (lib two.so)", result)
        self.assertEqual((self.root / "run/stat.txt").read_text(), "counters")
        self.assertEqual((self.root / "calls").read_text(), "./prog\na b\n$(false)\n" * 3)
        self.assertFalse(list((self.root / "scratch").iterdir()))


if __name__ == "__main__":
    unittest.main()
