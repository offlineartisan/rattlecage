# Independent candidate search

Use this for optimization requests. Respect the requested subsystem, existing numerical and behavioral contracts, proof rules and licenses. Pursue two objectives independently. Optimize the public operation people run and a reusable kernel selected from its contract and callers. Give each its own benchmark and keep both fixed. A control is an additional input that might regress.

## Choose both objectives before profiling

**Public operation.** Use the supplied workload description. If none is supplied, choose a representative public operation from the request and shipped examples, state the assumption and write it down before searching. Define the input mix, timed region, required output and metric. Include setup only when the user pays for it in that region. For a blind evaluation, the coordinator supplies this description and keeps the exact evaluation driver, fixtures, competing solutions and timings private.

Save the description as `objective.json` outside the run directories. Pass the same `--objective objective.json` to baseline and candidate captures or imports. A standalone example follows.

```json
{
  "operation": "Render one stereo audio block through the public processing API",
  "inputs": "256 frames, default effect settings, alternating quiet and full-scale blocks",
  "boundary": "Time processing with a warm instance and preallocated input and output. Exclude device I/O.",
  "observable": "Compare every output sample and final state against stock",
  "unit": "us/block",
  "direction": "lower"
}
```

**Reusable kernel.** Inspect the shipped source, dispatch guards, callers and local proof catalog before reading samples. Look for repeated arithmetic or a shared operation with a precise behavioral invariant. Choose by real call shapes, frequency across callers, avoidable work and proof fit. Record the evidence and why this target merits its own benchmark. It can serve another caller in the requested subsystem, even if the public driver never exercises it. For example, a mixer may also expose a gain routine used independently in offline processing.

Save a second description as `kernel.json` and include `--kernel-objective kernel.json` alongside `--objective objective.json` on every public profile. A direct driver measures the kernel at shipped sizes and dispatch. The public profile describes only the public driver.

```json
{
  "operation": "Apply gain to a buffer via the shipped mixer routine",
  "inputs": "64, 256 and 1024 f32 samples, equal calls per size, default dispatch",
  "boundary": "Time gain calls on prepared buffers, including dispatch",
  "observable": "Compare every output sample and verify untouched buffer tails",
  "unit": "samples/s",
  "direction": "higher"
}
```

Freeze both stock drivers, inputs, expected outputs, tolerances and timing boundaries. Pick a separate regression control for each, such as short blocks or an overlapping buffer. Record how you will distinguish gains, noise and regressions before timing. Keep builds and dispatch matched. Reject fixture specialization or moving work out of the timed region.

If scope or the shipped code offers no distinct kernel, record why and proceed on the public operation alone. Do not rename the same benchmark, broaden the request or use a control as a substitute. If a declared workload becomes unavailable, mark its result unknown and withhold any claim that the combination passed both.

## Before viewing samples

Trace the public entry point and the selected kernel independently. List the stages that actually execute and the amount of work each does. Include setup, repeated calls and the output path. Generate the following leads separately. Use source, the shipped configuration and the local proof catalog. Leave their ranking open.

1. **Contract.** Trace the selected kernel through its callers, including inlined copies. Read the relevant Rattle definitions. Identify exactly which inputs, outputs, precision, rounding and ordering must be preserved. Look for a cheaper implementation allowed by those rules. Estimate its reach across callers. Record a proof reference and missing obligations, or an explicit gap. For systems code use a concrete behavioral invariant. Never claim a native change inherits a Rattle proof.
2. **Structural.** Walk the public operation backwards from its required result. Count work that could disappear, such as repeated preparation, copying, conversion, traversal or a redundant pass. Identify what makes its removal valid, who still pays for setup or storage, and a case where the shortcut cannot apply.

Save the two proposals before collection. This example shows the shape for `--leads leads.json` on the baseline `capture` or `import`. Use actual sites and evidence. Keep it outside the new run directory. If samples were already supplied or viewed, disclose that and avoid claiming a blind nomination.

```json
{
  "contract": {
    "operation": "apply gain",
    "site": "mix.c:42",
    "evidence": "Independent lanes, one f32 multiply per output. Gap for overlapping buffers.",
    "change": "Process disjoint lanes together with the existing overlap fallback",
    "test": "Compare every output bit for tails and partial overlap"
  },
  "structural": {
    "operation": "prepare channel map",
    "site": "render.c:60",
    "evidence": "The same map is built once per block with unchanged configuration",
    "change": "Build once per configuration change",
    "test": "Count builds and compare output across midstream changes"
  }
}
```

## Once the profile is available

3. **CPU.** Independently nominate the largest plausible saving from self samples, callers and the executed instructions. Record it in the baseline review. Explain a competing cause and predict the change in the user metric. Distinguish costs spread across symbols from a single expensive leaf.

Record all three in the ledger before editing. For each, name the objective, site, reachable callers, predicted saving, proof or gap and falsifying test. Rank changes within each objective. If structural and CPU leads coincide, test another stage of the public operation when possible. Keep the kernel search independent even when the profile shows no samples for it. Never infer a sample share for unsampled work.

## Decide with measurements

1. **Isolate.** Start both searches from the same shipped revision. Test each plausible change alone on both unprofiled drivers and their controls. A counterexample or dispatch check can eliminate an infeasible lead. Keep the public and kernel patches independently applicable where possible. Reprofile after the first public win. Record displaced costs, setup, storage and cleanup.
2. **Combine.** When both searches yield compatible wins, build the actual combination. Run stock, public-only, kernel-only and combined on both objectives in interleaved rounds. Recheck full outputs, dispatch, proof assumptions and controls for every variant. Use the [measurement matrix](RUNS.md#compare-isolated-and-combined-changes). If the changes overlap or only one works, record that and test the feasible variants. Never add isolated gains or count the same patch twice.
3. **Decide.** Keep a standalone improvement on either objective if the other and the controls are stable. A kernel-only win needs a real caller and earns only a kernel claim. A combined change must retain both gains against stock and avoid material losses against each standalone winner on its objective. Check what each part still contributes against the build without it. Prefer the simpler build when a part is redundant. Investigate noisy results, regressions or failed parity before accepting a combination. If the gains conflict, keep the safe standalone result for the requested operation and document the alternative separately. Keep stock when neither holds up.
4. **Report.** In `FLOW_LEDGER.md`, record build IDs, driver and profile paths, raw rounds, both results against stock, controls, parity, cost and decision for each variant. Include rejected alternatives and the remaining bottleneck. Report the public and kernel metrics separately, even if one is flat. Never average them into a single score.
