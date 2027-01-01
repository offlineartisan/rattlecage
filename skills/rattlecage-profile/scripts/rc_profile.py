#!/usr/bin/env python3
"""Collect local CPU samples, review proof fit and compare matched workloads."""

import argparse
import csv
import json
import math
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

CONTEXT = ("workload", "backend", "compiler", "flags", "cpu", "sampler")
METADATA = ("revision", *CONTEXT, "command")
FITS = ("reuse", "partial", "gap", "systems", "unreviewed", "unresolved")
OBJECTIVE_FIELDS = ("operation", "inputs", "boundary", "observable", "unit", "direction")
OBJECTIVES = ("objective", "kernel_objective")


def folded_stacks(lines):
    """Read root-to-leaf folded stacks with integer sample counts."""
    for number, line in enumerate(lines, 1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.rsplit(None, 1)
        if len(parts) != 2 or not parts[1].isdecimal() or int(parts[1]) <= 0:
            raise ValueError(f"expected 'root;leaf count' at line {number}")
        frames = tuple(frame.strip() for frame in parts[0].split(";"))
        if not all(frames):
            raise ValueError(f"empty frame at line {number}")
        yield frames, int(parts[1])


def perf_stacks(lines):
    """perf script -F event,ip,sym,dso emits a header and leaf-first frames."""
    frames = None
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line in ("cpu-clock:u:", "cpu-clock:"):
            if frames is not None:
                yield tuple(reversed(frames)) or ("[unknown]",), 1
            frames = []
        else:
            match = re.fullmatch(r"[0-9a-fA-F]+\s+(.+)", line)
            if frames is None or not match:
                raise ValueError(f"unexpected perf script output: {line!r}")
            # Keep the DSO to distinguish common names across loaded libraries.
            frames.append(match[1])
    if frames is not None:
        yield tuple(reversed(frames)) or ("[unknown]",), 1


def aggregate(samples):
    counts = Counter()
    for stack, count in samples:
        counts[stack] += count
    if not counts:
        raise ValueError("empty profile. Check permissions and symbols or run a longer workload")
    return [{"frames": list(frames), "count": count} for frames, count in counts.most_common()]


def capture(args):
    if not sys.platform.startswith("linux"):
        raise ValueError("live sampling needs Linux perf. Use import for folded stacks")
    command = args.command
    if not command or command[0] != "--" or len(command) < 2:
        raise ValueError("pass the workload after --")
    args.command = shlex.join(command[1:])
    args.sampler = f"perf cpu-clock:u 199 Hz {args.unwind}"
    if not args.cpu:
        with open("/proc/cpuinfo") as info:
            args.cpu = next(
                (s.partition(":")[2].strip() for s in info if s.startswith("model name")), ""
            )
        if not args.cpu:
            raise ValueError("could not identify the CPU. Specify --cpu for this machine")
    scratch = Path.home() / "scratch"
    scratch.mkdir(exist_ok=True)
    env = dict(os.environ, DEBUGINFOD_URLS="")
    with tempfile.TemporaryDirectory(dir=scratch, prefix="rattlecage-profile-") as tmp:
        raw = str(Path(tmp) / "perf.data")
        subprocess.run(
            [
                "perf",
                "record",
                "--no-buildid-cache",
                "-o",
                raw,
                "-e",
                "cpu-clock:u",
                "-F",
                "199",
                "--user-callchains",
                "--call-graph",
                args.unwind,
                *command,
            ],
            check=True,
            env=env,
        )
        decode = ["perf", "script", "--no-inline", "-i", raw, "-F", "event,ip,sym,dso"]
        with subprocess.Popen(decode, stdout=subprocess.PIPE, text=True, env=env) as proc:
            stacks = aggregate(perf_stacks(proc.stdout))
            if proc.wait():
                raise ValueError("perf script failed")
        counters = None
        if args.stat:
            stat = Path(tmp) / "stat.txt"
            subprocess.run(
                [
                    "perf",
                    "stat",
                    "-o",
                    str(stat),
                    "-e",
                    "cycles:u,instructions:u,cache-misses:u,branch-misses:u",
                    *command,
                ],
                check=True,
                env=env,
            )
            counters = stat.read_text()
    return stacks, counters


def validate_objective(value, name):
    """A declared workload boundary, separate from implementation proposals."""
    if not isinstance(value, dict) or set(value) != set(OBJECTIVE_FIELDS):
        raise ValueError(f"{name} needs exactly " + ", ".join(OBJECTIVE_FIELDS))
    for field in OBJECTIVE_FIELDS:
        if not isinstance(value[field], str) or not value[field].strip():
            raise ValueError(f"expected nonempty text for {name}.{field}")
    if value["direction"] not in ("lower", "higher"):
        raise ValueError(f"{name}.direction must be lower or higher")


def validate_objectives(data):
    for name in OBJECTIVES:
        if name in data:
            validate_objective(data[name], name)
    if "kernel_objective" in data:
        if "objective" not in data:
            raise ValueError("--kernel-objective requires a public --objective")
        if data["kernel_objective"] == data["objective"]:
            raise ValueError("kernel_objective duplicates the public objective")


def read_leads(path):
    """Read the independent proposals before sampling or inspecting stacks."""
    leads = json.loads(path.read_text())
    if not isinstance(leads, dict):
        raise ValueError("expected a JSON object with contract and structural leads")
    for kind in ("contract", "structural"):
        entry = leads.get(kind)
        for key in ("operation", "site", "evidence", "change", "test"):
            value = entry.get(key) if isinstance(entry, dict) else None
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"expected nonempty text for {kind}.{key}")
    return leads


def collect(args):
    if args.out.exists() or args.out.is_symlink():
        raise ValueError(f"{args.out} already exists. Use a fresh run directory")
    for field in METADATA:
        value = getattr(args, field, None)
        if isinstance(value, str) and not value.strip():
            raise ValueError(f"empty {field}")
    objectives = {}
    for name in OBJECTIVES:
        path = getattr(args, name)
        if path:
            objectives[name] = json.loads(path.read_text())
    validate_objectives(objectives)
    leads = read_leads(args.leads) if args.leads else None
    if args.action == "capture":
        stacks, counters = capture(args)
    else:
        with args.folded.open() as stream:
            stacks = aggregate(folded_stacks(stream))
        counters = None
    context = {k: getattr(args, k) for k in METADATA}
    profile = dict(
        context, version=1, created=datetime.now(timezone.utc).isoformat(), stacks=stacks
    )
    profile.update(objectives)
    args.out.mkdir(mode=0o700, parents=True)
    (args.out / "profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    (args.out / "review.json").write_text("{}\n")
    if leads is not None:
        (args.out / "leads.json").write_text(json.dumps(leads, indent=2) + "\n")
    if counters is not None:
        (args.out / "stat.txt").write_text(counters)
    report(Run(args.out), args.top)


def positive(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError("expected a positive finite number")
    return value


def unresolved(leaf):
    return leaf.split()[0].lower() in ("[unknown]", "unknown", "??") or leaf.startswith("0x")


def review_fit(leaf, note):
    if unresolved(leaf):
        raise ValueError(f"cannot assign proof coverage to unresolved frame {leaf!r}")
    fields = {
        "fit",
        "operation",
        "evidence",
        "hypothesis",
        "challenge",
        "decision",
        "factor",
        "basis",
    }
    if not isinstance(note, dict) or note.keys() - fields:
        raise ValueError(f"invalid review fields for {leaf!r}")
    for key in note.keys() - {"factor"}:
        if not isinstance(note[key], str) or not note[key].strip():
            raise ValueError(f"empty or invalid {key} for {leaf!r}")
    if note.get("fit") not in ("reuse", "partial", "gap", "systems") or not note.get("evidence"):
        raise ValueError(f"review needs fit and evidence for {leaf!r}")
    if note["fit"] != "systems" and not note.get("operation"):
        raise ValueError(f"review needs an operation for {leaf!r}")
    if "factor" in note or "basis" in note:
        if note.get("basis") not in ("assumed", "measured"):
            raise ValueError(f"factor needs an assumed or measured basis for {leaf!r}")
        positive(note.get("factor"))
    return note["fit"]


class Run:
    def __init__(self, path, *, folded=False):
        self.path = path
        if folded:
            # A source-only scout can inspect a trace without creating a run or
            # inventing build metadata. Comparisons still require recorded runs.
            with path.open() as stream:
                stacks = aggregate(folded_stacks(stream))
            self.data = None
            self.review = {}
        else:
            self.data = json.loads((path / "profile.json").read_text())
            validate_objectives(self.data)
            self.review = json.loads((path / "review.json").read_text())
            if (
                self.data["version"] != 1
                or not isinstance(self.review, dict)
                or not all(isinstance(self.data[k], str) and self.data[k].strip() for k in METADATA)
            ):
                raise ValueError(f"invalid profile or review in {path}")
            stacks = self.data["stacks"]
        self.counts = Counter()
        self.callers = defaultdict(Counter)
        for row in stacks:
            frames, count = row["frames"], row["count"]
            if (
                not isinstance(frames, list)
                or not frames
                or type(count) is not int
                or count <= 0
                or not all(isinstance(f, str) and f.strip() for f in frames)
            ):
                raise ValueError(f"invalid stack in {path}")
            leaf = frames[-1]
            self.counts[leaf] += count
            if len(frames) > 1:
                self.callers[leaf][frames[-2]] += count
        self.total = sum(self.counts.values())
        if not self.total or self.review.keys() - self.counts.keys():
            raise ValueError(f"empty profile or review names absent from sampled leaves in {path}")
        self.fit = {}
        for leaf in self.counts:
            if leaf in self.review:
                self.fit[leaf] = review_fit(leaf, self.review[leaf])
            else:
                self.fit[leaf] = "unresolved" if unresolved(leaf) else "unreviewed"

    def share(self, leaf):
        return self.counts[leaf] / self.total

    def describe(self):
        print(f"{self.path}  ({self.total} samples)")
        if self.data is None:
            print("  Folded stacks only. Workload and build metadata unavailable.")
            return
        for key in METADATA:
            print(f"  {key}  {self.data[key]}")
        for name in OBJECTIVES:
            if name not in self.data:
                continue
            for key in OBJECTIVE_FIELDS:
                print(f"  {name}.{key}  {self.data[name][key]}")


def report(run, top):
    run.describe()
    totals = Counter()
    for leaf, count in run.counts.items():
        totals[run.fit[leaf]] += count
    print("Reviewed proof fit by self samples (inspection only)")
    print("  " + "  ".join(f"{fit} {totals[fit] / run.total:.2%}" for fit in FITS))
    print("Self share    Samples  Fit          Leaf")
    for leaf, count in run.counts.most_common(top):
        print(f"{run.share(leaf):10.2%} {count:10}  {run.fit[leaf]:12} {leaf}")
        for caller, weight in run.callers[leaf].most_common(1):
            print(f"    leading caller  {caller} ({weight} samples)")
        note = run.review.get(leaf, {})
        for key in ("operation", "evidence", "hypothesis", "challenge", "decision"):
            if key in note:
                print(f"    {key}  {note[key]}")
        if "factor" in note:
            f, s = run.share(leaf), note["factor"]
            prediction = 1 / ((1 - f) + f / s)
            print(
                f"    Amdahl estimate for serial CPU work  {prediction:.3f}x "
                f"({note['basis']} kernel factor {s:g}x)"
            )


def speed_ratio(before, after, direction):
    return before / after if direction == "lower" else after / before


def metric_line(label, metric, objective):
    direction, unit, before, after = metric
    if objective and (direction, unit) != (objective["direction"], objective["unit"]):
        raise ValueError(f"{label} metric direction or unit differs from the fixed objective")
    if direction not in ("lower", "higher"):
        raise ValueError("metric direction must be lower or higher")
    x, y = positive(float(before)), positive(float(after))
    ratio = speed_ratio(x, y, direction)
    return (
        f"{label} unprofiled A/B  {before} -> {after} {unit} ({direction} is better), "
        f"ratio {ratio:.3f}x"
    )


def compare(args):
    a, b = Run(args.before), Run(args.after)
    mismatch = [key for key in CONTEXT if a.data[key] != b.data[key]]
    mismatch.extend(key for key in OBJECTIVES if a.data.get(key) != b.data.get(key))
    if mismatch:
        raise ValueError("unmatched profiles: " + ", ".join(mismatch))
    kernel = a.data.get("kernel_objective")
    if args.kernel_metric and not kernel:
        raise ValueError("--kernel-metric needs a recorded kernel objective")
    if kernel and bool(args.metric) != bool(args.kernel_metric):
        raise ValueError("supply both --metric and --kernel-metric or omit both for profiles only")
    metrics = []
    if args.metric:
        label = "Public" if kernel else "Supplied"
        metrics.append(metric_line(label, args.metric, a.data.get("objective")))
    if args.kernel_metric:
        metrics.append(metric_line("Kernel", args.kernel_metric, kernel))
    if a.data["command"] != b.data["command"] and not args.allow_command_change:
        raise ValueError(
            "commands differ. Check inputs and use --allow-command-change "
            "if only the variant differs"
        )
    a.describe()
    b.describe()
    print("Self shares (percentage point changes only)")
    print("   Before     After    Change  Leaf")
    leaves = a.counts.keys() | b.counts.keys()
    for leaf in sorted(leaves, key=lambda k: (-max(a.share(k), b.share(k)), k))[: args.top]:
        x, y = a.share(leaf), b.share(leaf)
        print(f"{x:9.2%} {y:9.2%} {100 * (y - x):+9.2f}  {leaf}")
    if metrics:
        print(*metrics, sep="\n")
    elif kernel:
        print("No unprofiled A/B supplied. Public and kernel effects unknown.")
    else:
        print("No unprofiled A/B supplied. End-to-end effect unknown.")


def matrix(run, trials):
    """Summarize a complete paired experiment without pooling the two metrics."""
    if "kernel_objective" not in run.data:
        raise ValueError("matrix requires both public and kernel objectives")
    arms = ("stock", "public", "kernel", "combined")
    objectives = {"public": run.data["objective"], "kernel": run.data["kernel_objective"]}
    columns = [
        "round", "arm", "public", "public_unit", "kernel", "kernel_unit", "parity", "controls"
    ]
    rounds = defaultdict(dict)
    with trials.open(newline="") as stream:
        rows = csv.DictReader(stream, strict=True)
        if rows.fieldnames != columns:
            raise ValueError("invalid matrix CSV header (see RUNS.md)")
        for row in rows:
            number, arm = int(row["round"]), row["arm"]
            if None in row or number < 1 or arm not in arms or arm in rounds[number]:
                raise ValueError(f"invalid or duplicate arm at line {rows.line_num}")
            if row["parity"] != "pass" or row["controls"] != "pass":
                raise ValueError(f"parity or controls did not pass for {arm} in round {number}")
            for name, obj in objectives.items():
                if row[name + "_unit"] != obj["unit"]:
                    raise ValueError(f"{name} unit differs from the fixed objective")
                row[name] = positive(float(row[name]))
            rounds[number][arm] = row
    if set(rounds) != set(range(1, len(rounds) + 1)) or any(
        len(r) != len(arms) for r in rounds.values()
    ):
        raise ValueError("expected consecutive rounds from 1 with all four arms")
    if len(rounds) < 20:
        raise ValueError("need at least 20 complete rounds after warm-up")
    for name, obj in objectives.items():
        direction = obj["direction"]
        print(f"{name}: {obj['operation']} ({obj['unit']}, {direction} is better)")
        med = {arm: median(r[arm][name] for r in rounds.values()) for arm in arms}
        print("  medians  " + "  ".join(f"{arm} {value:g}" for arm, value in med.items()))
        for arm in arms[1:]:
            references = arms[:3] if arm == "combined" else ("stock",)
            for ref in references:
                ratio = speed_ratio(med[ref], med[arm], direction)
                wins = sum(
                    speed_ratio(r[ref][name], r[arm][name], direction) > 1
                    for r in rounds.values()
                )
                print(f"  {arm} vs {ref}  {ratio:.3f}x  faster in {wins}/{len(rounds)} rounds")


def gaps(paths):
    by_op = defaultdict(list)
    for path in paths:
        run = Run(path)
        counts = Counter()
        for leaf, note in run.review.items():
            if note["fit"] in ("partial", "gap"):
                counts[note["operation"]] += run.counts[leaf]
        for operation, count in counts.items():
            by_op[operation].append((run.data["workload"], path, count / run.total))
    if not by_op:
        print("No reviewed partial matches or gaps.")

    def workloads(op):
        return len({row[0] for row in by_op[op]})

    for op in sorted(by_op, key=lambda op: (-workloads(op), op)):
        print(f"{op}  ({workloads(op)} distinct workload labels)")
        for label, path, share in by_op[op]:
            print(f"  {share:8.2%}  {label}  {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    live = actions.add_parser("capture", help="record a shipped workload with Linux perf")
    live.add_argument(
        "--cpu", help="processor description if missing or ambiguous in /proc/cpuinfo"
    )
    live.add_argument("--unwind", choices=("dwarf", "fp"), default="dwarf")
    live.add_argument("--stat", action="store_true", help="repeat the command once for counters")
    live.add_argument("command", nargs=argparse.REMAINDER, help="-- executable [args...]")
    offline = actions.add_parser(
        "import", help="read folded CPU stacks without executing a workload"
    )
    offline.add_argument("--folded", required=True, type=Path)
    for key in ("cpu", "sampler", "command"):
        offline.add_argument("--" + key, required=True)
    for p in (live, offline):
        for key in ("workload", "revision", "compiler", "flags", "backend"):
            p.add_argument("--" + key, required=True)
        p.add_argument("--out", required=True, type=Path)
        p.add_argument(
            "--objective", type=Path,
            help="record a fixed operation, inputs, timing boundary, observable, unit and direction",
        )
        p.add_argument(
            "--kernel-objective", type=Path,
            help="also record an independently benchmarked kernel alongside --objective",
        )
        p.add_argument(
            "--leads", type=Path,
            help="snapshot contract and structural candidates from JSON before reading samples",
        )
    show = actions.add_parser("report", help="read a saved run or a folded stack file")
    show.add_argument("run", type=Path, help="run directory or root-to-leaf folded stack file")
    diff = actions.add_parser("compare", help="compare two runs under the same conditions")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    diff.add_argument(
        "--allow-command-change",
        action="store_true",
        help="confirm that different commands exercise the same workload",
    )
    diff.add_argument("--metric", nargs=4, metavar=("lower|higher", "UNIT", "BEFORE", "AFTER"))
    diff.add_argument(
        "--kernel-metric", nargs=4, metavar=("lower|higher", "UNIT", "BEFORE", "AFTER"),
        help="direct kernel measurements paired with --metric for the public operation",
    )
    for p in (live, offline, show, diff):
        p.add_argument("--top", type=int, default=15, help="number of leaves to display")
    missing = actions.add_parser("gaps", help="group recurring proof gaps across selected runs")
    missing.add_argument("runs", nargs="+", type=Path)
    table = actions.add_parser("matrix", help="compare isolated and combined changes on both objectives")
    table.add_argument("baseline", type=Path, help="saved run with both objectives")
    table.add_argument("trials", type=Path, help="paired unprofiled CSV from RUNS.md")
    args = parser.parse_args()
    if getattr(args, "top", 1) < 1:
        parser.error("--top must be positive")
    try:
        if args.action == "report":
            report(Run(args.run, folded=args.run.is_file()), args.top)
        elif args.action == "compare":
            compare(args)
        elif args.action == "gaps":
            gaps(args.runs)
        elif args.action == "matrix":
            matrix(Run(args.baseline), args.trials)
        else:
            collect(args)
    except (OSError, ValueError, KeyError, TypeError, csv.Error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{args.action} failed: {error}\n")


if __name__ == "__main__":
    main()
