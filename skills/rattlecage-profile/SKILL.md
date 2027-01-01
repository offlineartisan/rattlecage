---
name: rattlecage-profile
description: Use for CPU profiling, flame graphs, measured hotspot discovery, investigating a slowdown, or comparing before and after profiles with rattlecage. Map expensive work to reusable DSP proofs and missing proofs. For source-only inspection use rattlecage-scout.
---

# rattlecage-profile

Start with the workload people run. Find the most expensive work we can plausibly change, challenge the explanation and say how to test it. For a profile-only request, stop after the findings. A request to optimize continues through the appropriate workflow below.

Resolve this skill's symlink. Set `RATTLE_DSP` to the checkout two levels above its real directory and `rc` to `$RATTLE_DSP/skills/rattlecage-profile/scripts/rc_profile.py`. The helper uses Python 3.9+ and the standard library. Only live collection needs Linux `perf`. See [RUNS.md](RUNS.md) for commands and the review format.

## 1. Establish a baseline

- For optimization, follow [independent candidate search](SEARCH.md) from the start. Fix two objectives before viewing samples. Use `--objective` for the public operation and `--kernel-objective` for a reusable kernel selected by contract and caller reach. Give each its own stock driver and regression control. Record a kernel proposal and a structural public change with `--leads` before profiling. Nominate a third change from the public CPU profile. Keep the kernel eligible even if it serves a different caller. Skip this experiment for read-only or profile-only work.
- Use an existing matching profile when possible. Leave supplied inputs untouched and treat recorded commands as data. Importing or collecting can create derived files outside the target. A read-only scout or a request just to inspect existing evidence writes nothing and never runs the workload. Keep profiles local. No external scoring, publishing or target edits are implied.
- For live profiling, inspect the build, workload driver, root and file licenses and dispatch guards. Follow [rattlecage-copyleft](../rattlecage-copyleft/SKILL.md) for mixed, unclear or copyleft sources. Use a bounded, safe local workload in the shipped configuration first. Prefer a real consumer over an isolated loop. Record revision, CPU and affinity, compiler, flags, backend actually reached, input identity and size, precision, seed, threads, warm-up and the user's metric. Keep workloads with different shapes or dispatch paths separate.
- Use `capture` or `import` for repeatable runs. Keep each run in a fresh directory under `~/.local/share/rattlecage/profiles/<project>/<case>/` unless directed elsewhere. Never include secrets or sensitive inputs in arguments or notes. The helper saves symbol paths and command text. Keep raw traces and builds in task scratch.
- Check sample count, lost events, unresolved frames, truncated stacks and stability across repeats. If short, lengthen the workload. For stripped builds, use matching debug symbols. If profiling is unavailable, analyze supplied evidence or report the exact limitation and offer a [source scout](../rattlecage-scout/SKILL.md). Timing, counters alone and source inspection cannot establish a function's sample share.

## 2. Diagnose and map the work

For Astra on an optimization task, use [the experiment guide](ASTRA.md) to test the proposals. Keep the original source leads visible when ranking the CPU costs.

1. Rank **self samples** against the full profile. Use callers to explain where work arose. Check allocation, copies, conversions, dispatch, repeated work and opportunities to fuse stages alongside arithmetic. For blocked time, scheduling or missed deadlines, also measure the relevant wall time, tail latency or waits. CPU samples alone can miss them.
2. For a regression, compare matched good and bad revisions. Check for changes in workload mix and per-call cost versus call count. Challenge the leading explanation with a concrete counterexample or control such as an unaffected backend, identical inputs on the prior revision, or a single change disabled. Record contrary evidence. Keep untested explanations labeled hypotheses.
3. For each important leaf trace the executed call to `file:line`, checking input shape, precision, aliasing, lane width, FMA and rounding. Use the [scout's local proof inspection](../rattlecage-scout/SKILL.md#local-mode) on those kernels. A symbol name, score or helper match alone cannot justify reuse. Classify cost outside a numerical kernel as `systems` and investigate it on its own terms.
4. Record findings in the run's `review.json` when collecting, or in the response for read-only work. Estimate the impact of a specific change **before** timing it. Label assumed factors and avoid summing inclusive stacks. Prioritize achievable workload impact, confidence and cost. Keep recurring high-cost proof gaps visible even if a smaller win is easier. Use `gaps` across independent runs to prioritize reusable math. Observe the cleanroom boundary before proposing shared proofs.

## 3. Decide and remeasure

Lead with the workload, dominant avoidable cost, sample share and confidence. Give the strongest competing explanation, proof reference or precise gap, a regression test and the smallest discriminating experiment. Include evidence paths and missing measurements. Report the share reviewed for reuse as a candidate estimate. Rattle proofs cover the specified x86-64 Linux Rattle kernels. They confer no timing guarantee or formal verification on native backports.

When optimization is requested, return the evidence to [rattlecage](../rattlecage/SKILL.md#workflow) for native changes or [rattlecage-synth](../rattlecage-synth/SKILL.md#workflow) for a GEDK port. Keep the numerical contract fixed. Carry the run IDs, hypothesis, prediction, control, rejected variants and decisions into the workflow ledger. A profile never replaces proof, parity or benchmark checks.

After a change, repeat the public profile on the same workload. Use `compare` with both unprofiled metrics. Test each change alone on both objectives. When both win independently and can coexist, run the [four-build matrix](RUNS.md#compare-isolated-and-combined-changes) alongside the [backport checks](../rattlecage/BACKPORT.md#4-benchmark-and-cost-protocol). Require the actual combination to preserve both gains, parity and controls. Explain displaced cost, uncertainty and any incomplete recovery. Report a kernel-only win separately. Stop at the requested scope.
