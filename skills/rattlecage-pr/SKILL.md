---
name: rattlecage-pr
description: Rattlecage pull requests. Use before drafting, opening, updating or replying on a PR or issue when the repo has `.rt` files, the patch came from Rattle work, or a downstream package or consumer picks up code we optimized with Rattle.
---

# rattlecage-pr

Every rattlecage PR is **assessed** privately, then **staged**: opened on our own fork, read there as a diff, and sent to the real repo only after the user approves it. Pass this skill to any agent that drafts one for you.

In December 2026 we sent 84 issues and PRs to 44 projects at once, mostly before reading their rules and with no AI disclosure. Several were closed for that, and maintainers disproved two bit-exact claims. The steps below exist to prevent a repeat.

If the defect came from a bug-bounty engagement, stop here. Staging it on a public fork would disclose it. Keep the fix and every mention of it out of public repos until the program's owner has given written permission and the user tells you so.

## Which PR is this?

| Kind | Example | Who the benefit is for | What the proof covers |
|---|---|---|---|
| **Upstream** | A C patch to `wavelib` | People who call the library | Our separate Rattle kernel |
| **Downstream** | A `nixpkgs` bump, or an app that vendors `wavelib` | Users of that package, measured in its own build | Our separate Rattle kernel. Link the merged upstream PR |
| **Rattle source** | `.rt` files in `rattlecage` or another repo | People who call the kernel | The `.rt` kernels in the diff |

A repo we own needs no fork. Open its PR as a draft, use it as the staged diff in step 5, and ask before merging.

## 1. Read the project's rules

Read `CONTRIBUTING`, the templates in `.github/`, the README's contribution section, the repo and target-file licenses (`LICENSE*`, `COPYING*`, file headers), and any AI policy. If the target repo is copyleft (GPL, LGPL, AGPL, MPL), mixed-license, or unclear — **or** if this PR adds proofs/code to `rattlecage` itself — follow [rattlecage-copyleft](../rattlecage-copyleft/SKILL.md) before proceeding. Record in the fork's `rattle_opt/FLOW_LEDGER.md` (`LEGACY_FLOW_LEDGER.md` in older forks):

- the effective license (repo root and touched files) and whether `rattle-opt` must stay private
- the AI policy, quoted
- whether the project's own rules ask for an issue or go-ahead first
- the base branch and the template
- the tests, changelog entries or hardware results required
- open and recently merged PRs that touch the same files, and how this one fits with them

Then choose what may be sent:

- **The project declines AI-written work, or we cannot meet a rule** (a flight log, a Cortex-M measurement): send nothing and tell the user.
- **Post the PR directly where the user says.** Do **not** open an issue/ticket to the authors first unless the user asks for one. If the project's own rules explicitly require an issue or go-ahead first, flag that to the user before posting and let them decide whether to open an issue or post the PR where they asked.
- **Bug fix:** keep it in its own PR separate from any speedup, with a reproducer and a regression test that you saw fail on unmodified upstream.
- **Speedup:** send one topic per PR, and take a no as final.

**Done when** all six items are in the ledger and this PR is allowed under them (or the user has explicitly decided how to handle an issue-first rule).

## 2. Assess it before the first push

A public fork exposes the patch, and deleting the fork may not remove its commits. Finish this step before pushing any of our changes. It decides whether to ask for someone's review time, so our interest in collecting a proof does not count as a reason to send.

Write a short assessment in `~/.local/share/rattlecage/assessments/<owner>-<repo>/`. Keep it out of every repository, PR and ledger that gets pushed. Give a dated source for each answer, and write "unknown" where the evidence is thin:

- **Need:** who runs this code, on what hardware and workload, and what shows that its speed or correctness matters to them. An upstream issue asking for it is the strongest evidence.
- **Cost to the project:** the code, branches, tests and platform support they would inherit, and which costs they have accepted or declined before.
- **Reviewer:** who will probably review it, and how they handled comparable outside work, especially work with disclosed AI authorship. Describe what they did. Do not guess at motives or predict their next message.
- **Our open proposals:** search every repo that person reviews. Keep one unsolicited proposal per reviewer open at a time, unless they invited more. Seven long PRs opened together on `rubato` made its maintainer expect a huge review job, although all six bug reports were right.
- **Case for the shipped code:** the strongest argument from [`BACKPORT.md`](../rattlecage/BACKPORT.md) §4, and the evidence that answers it.

Then recommend one:

| Recommendation | When |
|---|---|
| **Contribute** | The need is real, the technical work is ready and there is evidence the project welcomes work like this |
| **Revise** | A named check or change would remove the obstacle |
| **Deferred** | The work is ready but the timing is wrong, such as another proposal of ours waiting on the same reviewer |
| **Hold** | The user has to judge it |
| **Keep private** | Project policy, a credible risk of abuse, or no plausible benefit to the project |

A reasoned decline of earlier work is not a mark against a project. A reviewer who tested our work before declining it is a good person to approach again, within any limits they set.

**Done when** the assessment is saved and its recommendation is **Contribute**, or the user has seen another recommendation and chosen to go ahead.

## 3. Write for the maintainer and the fork

For a native change, read or reconstruct the [private writing brief](BRIEF.md). Check the base and head against the diff. Start a fresh draft from the brief, the native diff and the project's template and conventions. Use the full ledger to check facts and write the appendix. Keep the two drafts in separate local files outside the checkout. Never publish the brief, assessment, raw profiles, ledger or local paths.

### Maintainer description

Use the project's template and required disclosures. Choose the opening from the result. In the first two sentences, tell readers who benefits, what changes and under what conditions. When several rows apply, include the tradeoff alongside the gain.

| Result | Lead with |
|---|---|
| Public operation improves | The operation, workload and measured before and after against shipped code |
| Only the kernel improves | The real caller and kernel measurement, alongside the flat or unknown public result |
| Gain depends on a build or input | Name the condition up front. Give the default result first, even if flat |
| Mixed results | The gain and the regression or cost together |
| Correctness fix | The observed failure, expected behavior and regression test that fails before the fix and passes after |

For an ordinary native PR, aim for 150–250 words of visible prose, excluding tables, commands and required template text. Use less when it suffices. Keep material caveats even if it takes more.

- Give the backend, compiler, flags, CPU, workload and units with performance numbers. Prefer a small table for multiple cases. Separate public and kernel results. For downstream work, measure the package's own build and link the merged upstream PR.
- Explain how the change works, which callers reach it, why it preserves the contract and what it costs. Address the strongest technical objection. Say where the gain disappears or give the range checked. Include material changes in output, portability, memory or code size.
- Give the native test result and shortest rerun instructions for the claim. Include the benchmark command or a small driver in a collapsible block if needed. Label any separate harness. A reviewer must be able to check the patch without Rattle.
- Keep the AI disclosure visible. End with **one link to the fork PR** for supporting work and a short scope statement. Reserve the URL locally until step 5. For example, `[Benchmarks and proof notes](<fork-pr-url>). The proof covers only the separate x86-64 Linux Rattle kernel.` Adapt the label to the actual evidence. Put proof commands and branch links in the appendix alone.

### Fork PR as technical appendix

Identify the change and pin the tested native base and head SHAs. Use the fork body for the evidence a reviewer might want to inspect in depth.

- For a speedup, give full before/after results, setup, repeated measurements and uncertainty, controls, isolated and combined variants, rejected alternatives and costs. Include linked size, stack, runtime helpers and added code. Distinguish the selected build from experiments.
- Give reproduction commands, suites, sanitizers, parity and the target matrix (run, emulated, compiled only or untested). Show at least one native mutation and the failing cases it triggered. For a fix include the failing baseline. Quantify any output changes and compare with the independent reference.
- For a separate proof, state the property, domain, axiom count, limits and any boundary cases it supplied to native tests. Use the verdict from the exact checked revision. Keep Rattle and Bazel files off the native branch.

| Proof status | Maintainer footer | Appendix |
|---|---|---|
| Published | Link to the fork PR and scope the proof to the separate x86-64 Linux kernel | Pin `<fork>/tree/<sha>/rattle_opt` and give setup and `bazel test` commands for that checkout |
| Private | Link to the fork PR for native evidence. Say the separate proof is unpublished and the native patch contains no Rattle or Bazel files | Repeat that disclosure. Omit private links, paths and proof commands |
| None | Link to the fork PR for native evidence. Say “no Rattle proof covers this change.” | Omit the proof section |

On a permissive repo, ask before staging or sending whether the user wants to publish a still-local `rattle-opt` branch. Staging the native patch does not authorize publishing proofs. Follow [rattlecage-copyleft](../rattlecage-copyleft/SKILL.md) for copyleft work. Keep proofs private by default. Never offer or push `rattle-opt` for `GPL-2.0-only`.

### Disclosures and exceptions

- **Disclose AI use in every PR and issue, including the fork.** `**AI disclosure:** AI agents wrote this patch, its tests and this description, working under my direction.` Adapt only to reflect who did what. Claim human authorship or review only if the user confirmed it.
- **Scope exactness claims.** `**Parity scope:** Our tests found no differences on <machines> with <compilers and flags>.` Identify relevant untested configurations and FP contraction limits. Keep exactness and “formally verified” out of titles. Reserve “verified” for the specified Rattle kernels.
- **For Rattle source**, keep proof scope, evidence and check commands in the main description. Name the kernels covered and exclude native ports. For `rattlecage` or `proofs/dsp_core/`, state the origin of every kernel, spec, lemma, constant and test vector (original math, textbook, IEEE-754 or named permissive license). Confirm no copyleft code, constants, comments or translated `rattle_opt/` files entered the diff.
- **Without a separate fork PR**, use one self-contained description, as for an owned repo or standalone issue. Keep the applicable disclosures and put extra evidence in a collapsible section if needed. Never invent a link or link a PR to itself.

## 4. Review coherence, then lint

Read the maintainer description with the appendix closed. Can a reviewer explain the benefit, mechanism, tradeoff and native check? Can they tell who sees no change? Remove unexplained terms, repeated caveats and the history of the investigation. Restore any missing condition or objection before polishing the prose.

Check both texts against the diff and the ledger. Match every number, unit, build, revision and test to the evidence. Missing records mean “unknown”. Reserve “untested” for confirmed omissions. Resolve contradictions, distinguish observations from explanations and remove unsupported claims. Keep any qualification that changes the headline in the main text.

Run Untificate on each public draft separately. Read `get_writing_rules` in `strict` mode. Score the title and body with `lint_prose` in `strict` mode, passing `previous_per100w` on subsequent passes. Use `lint_pr_text` for the title checks (20 words, no marketing adjectives or contractions). Revise until `next_step` says stop and the title checks pass. Preserve disclosures, template text, code and quotes. If the tools are unavailable, use the `untificate` skill in strict mode. If both are missing, tell the user you skipped linting.

**Done when** the maintainer description stands alone and both drafts still match the evidence after rewriting.

## 5. Stage it on the fork

Stage the **appendix** on the fork. Keep the maintainer draft local. In the appendix, put `owner/repo#123` references, closing keywords and @mentions in backticks before posting to avoid notifying the real project. In a fork, `gh pr create` targets the parent by default. Always pass `--repo`.

```sh
git fetch upstream
git push origin upstream/<base>:refs/heads/upstream-<base>   # exact copy of the real base
git push origin <topic>
gh pr create --repo <us>/<fork> --base upstream-<base> --head <topic> --draft --title "..." --body-file <appendix-file>
gh pr diff <n> --repo <us>/<fork>
```

Read the whole diff as the maintainer would:

- Every hunk serves the one topic, and the body explains it.
- Nothing leaked from `rattle-opt`: no `rattle_opt/`, `.rt`, Bazel files, ledgers or local paths. Rattle source PRs keep their `.rt` files and must pass the provenance check in [rattlecage-copyleft](../rattlecage-copyleft/SKILL.md) (zero copyleft code, constants, or comments in MIT `proofs/dsp_core/`).
- The style matches the surrounding code, and the project's formatter reports no changes.
- The project's tests pass on this exact head commit.
- With other PRs of ours open on the same project, the complete series passes on current upstream ([`BACKPORT.md`](../rattlecage/BACKPORT.md) §5).

After any change, retest the topic, refresh the brief and both texts, and read the diff again.

Insert the actual fork PR URL in the local maintainer draft. For public links, check the destination logged out (`curl -sIL -o /dev/null -w '%{http_code}' <url>` must print `200`). Confirm the appendix identifies the tested revisions. If the fork is inaccessible or the project disallows external links, use the self-contained format from step 3. Never expose private material to make a link work.

**Done when** every hunk is accounted for, the staged head matches the tested commit and the final text passes step 4 with no placeholders.

## 6. Get approval, then send

Show the user the assessment's recommendation, fork appendix link, final maintainer title and body, target repo and base, any issue-first rule, proof publication status and anything unchecked. **Send only after an explicit yes for this PR.** A request to prepare a PR covers staging and stops here.

After approval, confirm the head and base still match staging. If either moved, rebase as needed, rerun checks, refresh both descriptions and stage again for approval. Otherwise open the PR with the approved **maintainer** text and its live references.

```sh
gh pr create --repo <target> --base <base> --head <us>:<topic> --title "..." --body-file <maintainer-file>
```

Check that the diff matches staging. Close the fork draft unless it was the target. Preserve its evidence and recheck the link after closing. Add upstream PRs to `docs/announcement/UPSTREAM.md` in the rattlecage checkout. Link claims in announcements, READMEs and web pages to a public PR.

**Done when** the user has the real PR link and its diff matches the staged one.

## Updating a PR that is already open

A push to `<topic>` changes the real PR at once. Stage follow-ups on `<topic>-next` against `<topic>` on the fork. Apply steps 3–6 to the revision. Measure the full proposed head against the upstream base. Distinguish that comparison from the incremental staging diff. After approval, push to `<topic>` and update the existing PR. Keep one appendix link pointing to the evidence for the new head and preserve earlier results with their SHAs.

## Replying to a review

Maintainers want to talk to a person, so give the user each reply as a draft and post it only once they approve the text.

**Check first for a request that a person write or do something:** a description in the contributor's own words, a human author, or a question about who is behind the work and why. Stop there. Quote the request to the user and leave the thread to them. Draft nothing for it, because an agent's rewrite cannot meet it. On `refactoring.nvim` we answered the profiling and code requests in full, missed this one, and it was the only reason the reviewer gave when asked why the PR was closed.

Otherwise, list every condition in the review before drafting:

| Condition (quoted) | Raised by | Kind | What would satisfy it | Our evidence | Met? |
|---|---|---|---|---|---|

- **Kind** is technical, practical need, project rule or personal request. Mark which are requirements and which are suggestions or questions.
- **Answering is not the same as satisfying.** "No production bottleneck prompted this" answers "what is the use case?" honestly and still leaves the need unmet. Mark it unmet.
- **Wait for something concrete.** Send an interim reply only when a clarification would save real work.
- **Make it quick to check:** the exact commit, the shortest command that reproduces the result, the numbers, and what is still open.
- If a maintainer disproves a claim, correct the title, body and linked appendix as well as replying.

Give the user the table with the draft, unmet conditions first.

**After a decision, stop.** Post no unsolicited video, thank-you campaign, further argument or renewed offer. If they named a condition for reopening, record it, and ask the user before acting on it. After a hostile rejection, save the findings and make no further contact.

**Done when** every condition is marked met or is named as unmet in the draft, and the user has the draft and the table.
