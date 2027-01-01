# Astra candidate search

Use [independent candidate search](SEARCH.md) when asked to optimize. Pursue the public operation and a reusable kernel independently. Two implementations of one loop count as one target. Keep the proof, licensing, test and benchmark requirements of the native workflow.

## Choose two objectives before viewing samples

1. Use the supplied operation and timing boundary. When choosing your own, prefer a representative shipped example, public API or benchmark. Freeze the driver, expected output and a second input shape before generating leads. Exercise the default dispatch and check what actually ran. Identify setup, steady-state and output costs separately when relevant.
2. Trace recurring operations across shipped callers, including inlined code and callers outside the public driver. Select a kernel by its contract, reach and removable cost. Freeze a separate direct benchmark and control. Record calls, bytes moved, temporary storage or dependent steps per unit. A quiet public profile is no reason to drop the kernel.
3. Record contract and structural proposals first, then the CPU proposal. Compare leads within each objective. Estimate the consumer ceiling from the **nonoverlapping** fraction affected, using `1 / (1 - f + f / s)` for assumed local speedup `s` and fraction `f`. Mark assumptions. Do not add inclusive profile shares or extrapolate from another caller.

## Challenge the first improvement

- For the first change, look for an invariant that lets the caller batch work, prepare a representation once, skip provably unnecessary work, or avoid a temporary. Count the saved work and charge any extra setup, storage and cleanup to the caller that pays for it.
- For the competing change, examine the generated code in the shipped build. Check for serial dependencies, spills, scalar tails, bounds checks, repeated dispatch and helper calls. Try a materially different implementation under the same contract. Keep the portable fallback and test sizes on both sides of a fast-path boundary. Do not change the problem, precision, validation rules or shipping flags to make the result look better.
- Test viable changes separately on both drivers and their controls. Reprofile the consumer after the first win. Follow the [combination checks](SEARCH.md#decide-with-measurements) before retaining both changes. Preserve a safe kernel-only gain even when the public result stays flat.

## Keep the evidence that decides

Use a separate correctness run to compare complete outputs with stock and an independent reference when feasible. Exercise ties, tails, degenerate inputs and fallback paths. Deliberately break the proposed invariant in a disposable copy and confirm the check fails. Restore the clean candidate. Record the numerical contract and any tolerances before timing.

Keep paired, interleaved raw timings for both objectives. Report any loss, code size or memory tradeoff. Explain a discrepancy between kernel and consumer results using measured evidence. Prefer the smallest change that preserves the supported gains.

In the existing ledger, keep one row per experiment with the predicted effect, observed kernel and consumer results, control, parity check and keep or reject decision. State which alternative lost and why. A Rattle proof applies only to its stated kernel and assumptions.
