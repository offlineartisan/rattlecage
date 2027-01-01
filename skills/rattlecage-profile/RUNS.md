# Local profile runs

Run from the workload's normal working directory. Substitute the actual build and arguments in these examples. Give each case a stable workload label including project, input version, size, threads and affinity. Use the same label only for comparable runs.

For optimization, [fix the operation and prepare two independent source leads](SEARCH.md). Pass `--objective objective.json` on both runs and `--leads leads.json` on the baseline, before the command separator on `capture` or with `import`. The helper reads these inputs before sampling, embeds the objective in `profile.json` and saves the initial proposals as `leads.json`. It cannot establish what a person has already seen.

Use the six fields in the example exactly. Direction is `lower` or `higher`. With an objective, `compare` requires equal descriptions on both sides and matching direction and unit for any `--metric`. This check applies even with `--allow-command-change`. Review the actual driver and results too. Metadata cannot establish which code executed. Profiles without objectives can still be compared with one another.

```bash
rc="$RATTLE_DSP/skills/rattlecage-profile/scripts/rc_profile.py"
case_dir="$HOME/.local/share/rattlecage/profiles/filter/stereo-256"
build=(--workload 'filter stereo 256 frames, fixture v1, 1 thread core 0'
       --backend 'default AVX2' --compiler 'GCC 15' --flags='-O3 -DNDEBUG')
python3 "$rc" capture --out "$case_dir/before" --revision "$(git rev-parse HEAD)" \
  "${build[@]}" --stat -- taskset -c 0 ./render fixture.wav
```

Use an accurate revision or build ID including any local edits. Supply `--cpu` if the CPU model in `/proc/cpuinfo` is missing or ambiguous. The helper runs argv directly. It collects user-space CPU clock samples at 199 Hz with DWARF unwinding and removes temporary perf data. Use `--unwind fp` for builds retaining frame pointers. Inlined work is attributed to its containing symbol. Check the actual instructions before assigning proof fit.

The optional `--stat` runs the workload **a second time** and saves counters in `stat.txt`. Only use it for repeatable commands. Check for unsupported or multiplexed events. Preserve missing values as unknown. Where available, `profile_execution` can supply additional independent counters and allocation data. Keep these separate from uninstrumented timings.

## Import or read existing evidence

For a read-only scout, run `python3 "$rc" report render.folded` directly. This needs no build metadata and creates no files. For a saved run, `report`, `compare` and `gaps` only read files.

To import folded stacks from another machine, supply the original machine's metadata. Each non-comment line has a semicolon-separated stack from root to leaf, whitespace and a positive integer CPU sample count. For example, `render;process;stereo dot 42`. Keep unresolved frames as `[unknown]`. Use the whole capture, with one event and equal sample weights. Do not feed in percentages, inclusive totals, differential stacks or a truncated top list.

```bash
python3 "$rc" import --out "$case_dir/imported" --folded render.folded \
  "${build[@]}" --revision abc123 --cpu 'Ryzen 9 7900X3D' \
  --sampler 'user CPU clock 199 Hz' --command 'taskset -c 0 ./render fixture.wav'
python3 "$rc" report "$case_dir/imported" --top 30
```

If the evidence cannot support a complete denominator, describe what it does show and leave coverage unquantified.

## Review and predict

Each successful collection creates `profile.json` with context and aggregated stacks, and an empty `review.json`. Keep the profile unchanged. Key reviews by the exact sampled leaf including its library path when present. This illustrative review assumes the entire leaf implements one operation.

```json
{
  "complex_product (/opt/filter/libdsp.so)": {
    "fit": "reuse",
    "operation": "complex multiply f32, unfused",
    "evidence": "src/mix.cpp:42 matches dsp_core::cmul32 order and rounding with contraction disabled",
    "hypothesis": "Batching independent products removes dispatch per bin",
    "challenge": "Compare with an inlined scalar build at the same block size",
    "factor": 2,
    "basis": "assumed",
    "decision": "Pending the scalar control"
  }
}
```

- `fit` and `evidence` are required. Use `reuse` only for a reviewed whole-leaf match with an identified existing proof, `partial` for helpers or missing composition, `gap` for an uncovered obligation and `systems` for other costs. Name the shared mathematical `operation` for all except `systems`. Omit unreviewed leaves. Ambiguous or mixed symbols do not count as reuse.
- `hypothesis`, `challenge` and `decision` preserve reasoning and negative results. Record each subsequent trial in a new run or the flow ledger.
- Optional `factor` is shipped kernel time divided by proposed kernel time. Pair with `basis` of `assumed` or `measured` and cite the measurement in evidence. For that leaf alone, the [Amdahl estimate](../../docs/dsp/DOWNSTREAM.md#gate-p-profile-and-predict) is `1 / ((1 - f) + f / factor)` using its self fraction `f`. This models serial CPU work with everything else unchanged. It does not predict p99 latency or parallel wall time.

## Close the loop

```bash
python3 "$rc" report "$case_dir/before"
# Rebuild the candidate, then repeat capture with --out "$case_dir/after" and its revision.
python3 "$rc" compare "$case_dir/before" "$case_dir/after"
# Supply actual paired unprofiled measurements when available.
python3 "$rc" compare "$case_dir/before" "$case_dir/after" \
  --metric lower ms/render "$before_ms" "$after_ms" > "$case_dir/comparison.txt"
python3 "$rc" gaps "$case_dir/before" "$other_case/before"
```

Use `higher` for throughput. The ratio describes the supplied measurements only. Save the underlying trials, variance, parity and control result with the comparison. If commands differ, use `--allow-command-change` only after verifying that the difference is limited to the intended variant. Symbol paths can change between builds. A smaller sample share can simply mean something else got slower. Gap ranking counts distinct workload labels and keeps each profile's percentages separate.
