# Astra candidate search

Use [independent candidate search](SEARCH.md) when asked to optimize. Apply the experiments below across distinct operations in the same workload. Two implementations of one loop count as one target. Keep the proof, licensing, test and benchmark requirements of the native workflow. A failed experiment is useful evidence.

## Choose two views of the same work

1. Use the supplied operation and timing boundary. When choosing your own, prefer a representative shipped example, public API or benchmark. Freeze the driver, expected output and a second input shape before generating leads. Exercise the default dispatch and check what actually ran. Identify setup, steady-state and output costs separately when relevant.
2. Trace the expensive operation through the caller to a repeatable unit of useful work. Time that unit directly too. Look for a shared lower-level cost across callers, including code inlined into them. Record calls, bytes moved, temporary storage or dependent steps per unit. A hot symbol can be where an earlier decision becomes expensive.
3. Before picking a winner, compare all three leads and state a test that distinguishes them. Estimate the consumer ceiling from the **nonoverlapping** fraction affected, using `1 / (1 - f + f / s)` for assumed local speedup `s` and fraction `f`. Mark the assumptions. Do not add inclusive profile shares.

## Challenge the first improvement

- For the first change, look for an invariant that lets the caller batch work, prepare a representation once, skip provably unnecessary work, or avoid a temporary. Count the saved work and charge any extra setup, storage and cleanup to the caller that pays for it.
- For the competing change, examine the generated code in the shipped build. Check for serial dependencies, spills, scalar tails, bounds checks, repeated dispatch and helper calls. Try a materially different implementation under the same contract. Keep the portable fallback and test sizes on both sides of a fast-path boundary. Do not change the problem, precision, validation rules or shipping flags to make the result look better.
- Test each plausible change against stock in isolation. A cheap falsification can rule one out before implementation. If both help, time them together on the same inputs before retaining the combination. Reprofile the consumer after the first win. If substantial avoidable work remains, use the next experiment on that cost, even when the first change looks good in isolation.

## Keep the evidence that decides

Use a separate correctness run to compare complete outputs with stock and an independent reference when feasible. Exercise ties, tails, degenerate inputs and fallback paths. Deliberately break the proposed invariant in a disposable copy and confirm the check fails. Restore the clean candidate. Record the numerical contract and any tolerances before timing.

Keep paired, interleaved raw timings for the consumer and the direct operation. Include a realistic control where the proposed shortcut helps less. Report any loss, code size or memory tradeoff. Explain a discrepancy between the kernel and consumer results using measured evidence. Prefer the smallest supported change that helps the shipped workload.

In the existing ledger, keep one row per experiment with the predicted effect, observed kernel and consumer results, control, parity check and keep or reject decision. State which alternative lost and why. A Rattle proof applies only to its stated kernel and assumptions.
