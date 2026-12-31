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

## 3. Write the body

Lead with an operation someone actually runs, and what the user of the software gets from it. Fill in the project's template if it has one, and fit these parts into it. Otherwise use:

```markdown
> **AI disclosure:** AI agents wrote this patch, its tests and this description, working under my direction.

<One or two sentences: the operation someone runs, who is affected, what gets better for them, and the measured result on a named workload.>

## What users get
<Before and after for real workloads, against the code as shipped. Name the backend, compiler, flags and CPU. Give the default configuration first, then any option or input pattern where the result differs. Include a realistic case where the gain disappears or reverses, or state the range you checked without finding one. Then say who sees no change, and the cost in linked code size, stack, runtime helpers and added code.>

## What changed
<By file. Name the callers that reach this code. If only tests call it, say so.>

## Testing
> **Parity scope:** "bit-exact", "0 ULP", "0 LSB" and similar wording here means our tests found no differences on <machines>, with the compilers and flags we used. We have not tested other architectures.

<Suites, sanitizers, parity checks and the commands to rerun them. List the configurations covered, and mark each target as run, compiled only or not tested. For a fix, show the test failing without it. Summarize at least one native planted-bug check (the mutation made to the patch and the failing cases/mismatches it triggered) so reviewers see the PR's own tests catch regressions without Rattle. If any output changed, say how many, by how much, and whether each moved closer to the independent reference.>

## Proof
> **Proof scope:** the proofs cover our separate Rattle kernels, not this patch.

<Compact summary of the separate Rattle kernel: the universal property proved across the input domain (and any boundary cases it derived for the native tests), the axiom count, and either a pinned commit link + check command on the published `rattle-opt` branch, or a plain statement that the proof is unpublished and no Rattle/Bazel files are in this PR.>
```

**Disclosures** keep this exact wording in every PR and issue. Change a line only where it would be false:

- **AI disclosure:** always present. Match it to who did what. Say that a person reviewed the code or wrote the text only if the user told you so.
- **Parity scope:** present whenever the text claims exactness. Compilers may fuse multiply-adds by default on ARM64, which changes results.
- **Proof scope:** always present. For Rattle source, write "the proofs cover the Rattle kernels listed here, not any C, C++ or Rust port." If nothing was proved, write "no Rattle proof covers this change." and drop the rest of the section.
- **Provenance (required for Rattle source PRs targeting `rattlecage` / `proofs/dsp_core/`):** state where every added kernel, spec, lemma, and test vector came from (original math / textbook / IEEE-754 / permissive source with license) and confirm that no copyleft code, constants, comments, or translated `rattle_opt/` files were copied into the diff (see [rattlecage-copyleft](../rattlecage-copyleft/SKILL.md)).

**Proof information** comes from the ledger and `rattle_opt/`. Keep `## Proof` compact and clear about what it adds beyond `## Testing`: the proof checks a universal property over the full input domain on the separate Rattle model (and derives boundary inputs for the native tests), whereas the native suite tests the actual patch directly. Handle published vs. unpublished proofs distinctly:

- **Published `rattle-opt` (permissive repos, when approved):** take the verdict from a check run on the linked commit, verify the URL logged out (`curl -sIL -o /dev/null -w '%{http_code}' <url>` must print `200`), include the `bazel test` command, and state explicitly that those Bazel targets live on `<fork>/tree/<sha>/rattle_opt` rather than in the PR branch.
- **Unpublished `rattle-opt` (copyleft repos, or local-only by choice):** summarize the proved property, universal bound, and axiom count in plain prose, **omit** local `bazel test //...` target commands (reviewers and verification harnesses try commands printed in the body against the PR tree), and state plainly that the proof is unpublished and the PR branch contains no Rattle or Bazel files.
- **Asking to publish:** most `rattle-opt` branches exist only on this machine. On a permissive repo, ask the user before staging or sending whether to push `rattle-opt` to the fork so reviewers can inspect the proof. On a copyleft repo, follow [rattlecage-copyleft](../rattlecage-copyleft/SKILL.md): keep `rattle-opt` private by default, **never** push `rattle-opt` for `GPL-2.0-only`, and state plainly that the proof is not published.

**Claims** stay inside what was measured. Keep exactness and "formally verified" out of titles, and reserve "verified" for Rattle kernels. Check every number against the ledger, then put the measurement and its setup in the PR itself. Ledgers are private working notes, so public text never links to or cites one. Announcements, READMEs and web pages link their claims to a public PR.

Account for every significant change in the diff, and cut anything the reviewer does not need to decide or to check the claim. Then compare the body with the ledger: include any result we already have that answers an obvious question.

**Done when** a reader who stops after the first two sentences knows who benefits and by how much, the body names where the gain ends, all applicable disclosures are present, and every number and link has been checked.

## 4. Untificate the text

Read `get_writing_rules` (mode `strict`). Score the title and body with `lint_prose` in mode `strict` (passing `previous_per100w` on each pass), and check the title with `lint_pr_text` for the 20-word cap, marketing adjectives, and contractions (since `lint_pr_text` scores body prose in `flavored` mode, use `lint_prose` with `mode: "strict"` for the strict verdict). Rewrite what the findings name and score again until `next_step` says stop and the `lint_pr_text` title checks are clean. Leave the disclosures, the project's template text, code and quoted material as they are. If the untificate tools are unavailable, use the `untificate` skill in `strict` mode. If that is missing too, tell the user this step was skipped.

Then compare the text with the step 3 checks, because a rewrite can drop a condition that made a claim true.

**Done when** `lint_prose` (mode `strict`) says stop, the `lint_pr_text` title checks are clean, and the claims still match the ledger.

## 5. Stage it on the fork

In a fork, `gh pr create` targets the parent project by default. Always pass `--repo`.

```sh
git fetch upstream
git push origin upstream/<base>:refs/heads/upstream-<base>   # exact copy of the real base
git push origin <topic>
gh pr create --repo <us>/<fork> --base upstream-<base> --head <topic> --draft --title "..." --body-file <file>
gh pr diff <n> --repo <us>/<fork>
```

Put `owner/repo#123` references, closing keywords and @mentions in backticks while staged. GitHub notifies people and links back from the real project even when the PR is on a fork.

Read the whole diff as the maintainer would:

- Every hunk serves the one topic, and the body explains it.
- Nothing leaked from `rattle-opt`: no `rattle_opt/`, `.rt`, Bazel files, ledgers or local paths. Rattle source PRs keep their `.rt` files and must pass the provenance check in [rattlecage-copyleft](../rattlecage-copyleft/SKILL.md) (zero copyleft code, constants, or comments in MIT `proofs/dsp_core/`).
- The style matches the surrounding code, and the project's formatter reports no changes.
- The project's tests pass on this exact head commit.
- With other PRs of ours open on the same project, the complete series passes on current upstream ([`BACKPORT.md`](../rattlecage/BACKPORT.md) §5).

Fix problems on the topic branch and read the diff again.

**Done when** every hunk is accounted for and the staged head is the commit that was tested.

## 6. Get approval, then send

Show the user the assessment's recommendation, the fork PR link, the final title and body, the target repo and base, any project rule asking for an issue first, whether `rattle-opt` should be pushed on a permissive repo (when still local), and anything you could not check. **Send only after an explicit yes for this PR.** A request to prepare a PR covers staging and stops here.

After the yes, confirm that the head and base have not moved since staging. If the base moved, rebase, rerun the checks, and ask again with what changed. Restore the references from backticks, then open the PR where the user directed with `gh pr create --repo <target> --base <base> --head <us>:<topic>`. Check that its diff matches the staged diff, close the fork PR (unless the fork was the target), and add upstream PRs to `docs/announcement/UPSTREAM.md` in the rattlecage checkout.

**Done when** the user has the real PR link and its diff matches the staged one.

## Updating a PR that is already open

A push to `<topic>` now changes the real PR at once. Commit follow-ups to `<topic>-next`, stage that branch on the fork against `<topic>`, and push it to `<topic>` after approval. Steps 3 to 6 apply to the changed parts.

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
- If a maintainer disproves a claim, correct the title and body as well as replying.

Give the user the table with the draft, unmet conditions first.

**After a decision, stop.** Post no unsolicited video, thank-you campaign, further argument or renewed offer. If they named a condition for reopening, record it, and ask the user before acting on it. After a hostile rejection, save the findings and make no further contact.

**Done when** every condition is marked met or is named as unmet in the draft, and the user has the draft and the table.
