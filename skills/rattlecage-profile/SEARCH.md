# Independent candidate search

Use this for optimization requests. Respect the requested subsystem, existing numerical and behavioral contracts, proof rules and licenses. Keep one evaluation workload, shipped build, observable output and second input shape fixed throughout the search.

## Fix the operation before choosing a target

Use the supplied workload description. If none is supplied, choose a representative public operation from the request and shipped examples, state the assumption and write it down before searching. Define the input mix, timed region, required output and metric. Include setup only when the user pays for it in that region. For a blind evaluation, the coordinator supplies this description and keeps the exact evaluation driver, fixtures, competing solutions and timings private.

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

Build a stock driver for this operation before generating leads. Keep it unchanged across variants. For each lead, show the call path and the work it can save **inside the timed region**. Drop leads that only help another operation, move costs across the timing boundary or specialize to the fixture. A direct benchmark can explain an improvement. Keep a change only when it helps the fixed operation or contributes to a measured combination that does. Check controls for regressions and record unrelated wins separately. If the fixed operation cannot be measured, report the limitation and keep the outcome unscored.

## Before viewing samples

Start at the public entry point. List the stages that actually execute and the amount of work each does. Include setup, repeated calls and the output path. Generate the following leads separately. Use source, the shipped configuration and the local proof catalog. Leave their ranking open.

1. **Contract.** Trace a recurring operation through all its callers, including inlined copies. Read the relevant Rattle definitions. Identify exactly which inputs, outputs, precision, rounding and ordering must be preserved. Look for a cheaper implementation allowed by those rules. Estimate its reach across callers. Record a proof reference and missing obligations, or an explicit gap. For systems code use a concrete behavioral invariant. Never claim a native change inherits a Rattle proof.
2. **Structural.** Walk the data flow again from the required result backwards. Count work that could disappear, such as repeated preparation, copying, conversion, traversal or a redundant pass. Identify what makes its removal valid, who still pays for setup or storage, and a case where the shortcut cannot apply.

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

Reconcile all three in the ledger before editing. Keep overlapping nominations visible. If they converge on one operation, seek a challenger in a different stage of that same workload. A new file or a second implementation of the same operation does not establish broader coverage. If only one stage is reachable, show why. Never invent a candidate or assign a sample share to unsampled work.

## Decide with measurements

- For each lead record the site, predicted consumer saving, evidence, falsifying test and result. Estimate potential from nonoverlapping costs. A cheap measurement, counterexample or dispatch check can eliminate an infeasible lead.
- Give a different stage of the fixed operation a direct test even when the first win looks strong. Benchmark each viable change alone against stock on both the direct operation and the unprofiled consumer. Keep the control and complete output checks. Separate setup and memory costs.
- Reprofile after the first win. When changes help independently and can coexist, test their combination against each alone and stock. Check the combined contract again. Select by measured consumer benefit, correctness and tradeoffs. Keep rejected results and name the remaining cost. Stop with stock if no candidate holds up.
