# Local profile runs

Run from the workload's normal working directory. Substitute the actual build and arguments in these examples. Give each case a stable workload label including project, input version, size, threads and affinity. Use the same label only for comparable runs.

For optimization, [choose a public operation and a reusable kernel](SEARCH.md) and prepare two independent source leads. On every public run use `--objective objective.json --kernel-objective kernel.json`. Pass `--leads leads.json` on the baseline. The helper reads these files before sampling, embeds both objectives in `profile.json` and saves the proposals as `leads.json`. These declarations do not collect kernel timings. Run both unprofiled drivers separately.

Use the six fields from each example exactly. Direction is `lower` or `higher`. The kernel requires a distinct public objective. For profile-only use, omit the objectives. An existing single-objective workflow can still compare two single-objective runs. For any comparison, the complete set of objectives must match, even with `--allow-command-change`. Verify the actual drivers, inputs and dispatch separately.

```bash
rc="$RATTLE_DSP/skills/rattlecage-profile/scripts/rc_profile.py"
case_dir="$HOME/.local/share/rattlecage/profiles/filter/stereo-256"
build=(--workload 'filter stereo 256 frames, fixture v1, 1 thread core 0'
       --backend 'default AVX2' --compiler 'GCC 15' --flags='-O3 -DNDEBUG')
objectives=(--objective objective.json --kernel-objective kernel.json)
python3 "$rc" capture "${objectives[@]}" --leads leads.json \
  --out "$case_dir/before" --revision "$(git rev-parse HEAD)" \
  "${build[@]}" --stat -- taskset -c 0 ./render fixture.wav
```

Use an accurate revision or build ID including any local edits. Supply `--cpu` if the CPU model in `/proc/cpuinfo` is missing or ambiguous. The helper runs argv directly. The workload shares stdout with the report, so direct binary output to a file in the driver. It collects user-space CPU clock samples at 199 Hz with DWARF unwinding and removes temporary perf data. Use `--unwind fp` for builds retaining frame pointers. Inlined work is attributed to its containing symbol. Check the actual instructions before assigning proof fit.

The optional `--stat` runs the workload **a second time** and saves counters in `stat.txt`. Only use it for repeatable commands. Check for unsupported or multiplexed events. Preserve missing values as unknown. Where available, `profile_execution` can supply additional independent counters and allocation data. Keep these separate from uninstrumented timings.

## Import or read existing evidence

For a read-only scout, run `python3 "$rc" report render.folded` directly. This needs no build metadata and creates no files. For a saved run, `report`, `compare` and `gaps` only read files.

To import folded stacks from another machine, supply the original machine's metadata. Each non-comment line has a semicolon-separated stack from root to leaf, whitespace and a positive integer CPU sample count. For example, `render;process;stereo dot 42`. Keep unresolved frames as `[unknown]`. Use the whole capture, with one event and equal sample weights. Do not feed in percentages, inclusive totals, differential stacks or a truncated top list.

```bash
python3 "$rc" import "${objectives[@]}" --leads leads.json \
  --out "$case_dir/imported" --folded render.folded \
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
# Rebuild the candidate and repeat capture with the same objectives, a fresh output
# directory ("$case_dir/after") and a distinct build ID. Omit --leads.
python3 "$rc" compare "$case_dir/before" "$case_dir/after"
# Supply actual paired unprofiled measurements when available.
python3 "$rc" compare "$case_dir/before" "$case_dir/after" \
  --metric lower us/block "$before_us" "$after_us" \
  --kernel-metric higher samples/s "$before_rate" "$after_rate" > "$case_dir/comparison.txt"
python3 "$rc" gaps "$case_dir/before" "$other_case/before"
```

On a run with both objectives, supply both metrics or neither. Each direction and unit must match its objective. Profiles alone leave both effects unknown. If commands differ, use `--allow-command-change` only after verifying that the difference is limited to the intended variant. A smaller sample share can mean something else got slower. Gap ranking counts distinct workload labels and keeps each profile's percentages separate.

## Compare isolated and combined changes

For two compatible wins, use the same pinned core, release settings, inputs and unprofiled drivers across four builds. Warm each build first. Shuffle the 24 possible build orders with a recorded seed and run one order per paired round. Keep setup and memory costs visible. Check outputs against the frozen oracle and contract. Rerun regression controls for each build, including the combination. Save individual results and uncertainty in the ledger.

Create `trials.csv` with one row per build per round. The `public` and `kernel` columns are the two measurements, in the units frozen in the baseline. The `arm` column identifies which changes are enabled. The following synthetic example illustrates one round.

```csv
round,arm,public,public_unit,kernel,kernel_unit,parity,controls
1,public,80,us/block,1000000,samples/s,pass,pass
1,stock,100,us/block,1000000,samples/s,pass,pass
1,combined,80,us/block,1500000,samples/s,pass,pass
1,kernel,100,us/block,1500000,samples/s,pass,pass
```

```bash
python3 "$rc" matrix "$case_dir/before" trials.csv > "$case_dir/matrix.txt"
```

Use positive finite measurements, consecutive rounds from 1 and at least 20 complete rounds after warm-up. Use `pass` only for checked parity on both objectives and controls within the declared limits. The command rejects missing arms, duplicates, unit changes and any unchecked or failed status. Keep failed rows and diagnose the failure. For a single viable change use `compare` with its actual measurements.

The summary reports medians and paired wins per objective against stock, then the combined build against each standalone variant. A ratio above 1 favors the first named build. The tool trusts the supplied measurements and check statuses. Review the raw results against the noise limits and [selection rules](SEARCH.md#decide-with-measurements) before keeping a patch.
