# Private writing brief

Make one brief per native topic after the final checks. Save it outside the checkout under
`~/.local/share/rattlecage/briefs/<owner>-<repo>/<topic>.md`. Reuse it when drafting a PR.
For older work, reconstruct it from the ledger, target sheet, native diff and check results.
Record the target, tested base and head SHAs at the top. Match each result to its build.
If the final patch differs from the experiment, label the earlier result separately or drop it.

Keep it to a few lines plus a small table. Point to the exact local results behind each claim.
Keep contribution assessments, reviewer history and publication decisions out of the brief.

1. **Who benefits?** Name the public operation, real caller, input and shipped configuration. Which users bypass the change?
2. **What did they gain?** For speedups, take the selected native build from the paired, unprofiled runs.
   Give the CPU, backend, compiler, flags, timing boundary, rounds and noise threshold once per setup.
   Use a row per workload, default first. Include the independent kernel and regression controls where available.

   | Operation and input | Shipped | Patched | Units | Variation or paired wins | Conclusion |
   |---|---:|---:|---|---|---|

   Keep flat and negative results. Mark missing measurements unknown. Never substitute a prediction, sample share,
   isolated variant or Rattle timing for the submitted build. For a fix, replace timings with the failing input,
   expected result, observed result and the same regression test before and after.
3. **Why this diff?** Explain the mechanism in the project's terms. Name the affected paths and the invariant they preserve.
4. **Where does it stop helping?** Give the strongest counterexample or the limits of the inputs and targets checked.
5. **What does the project inherit?** Include maintenance, portability, stack, linked size, new helpers and any behavior change.
6. **Why keep the shipped code?** Give the strongest technical objection and the simplest alternative tried.
   Use the isolated and combined results when they explain why a part survived. Record any unanswered objection.
7. **What can a reviewer check?** Give the shortest native commands, observed results and limits of coverage.
   Record which checks require a separate driver and what must accompany it.

Use this as input to a fresh draft. Keep the brief, ledger and raw profiles private.
Writing the brief never authorizes a push, PR or message.
