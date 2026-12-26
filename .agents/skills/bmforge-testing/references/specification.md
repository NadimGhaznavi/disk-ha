---
title: Testing from use cases
lang: en
locale: en-US
language_name: English
translation_key: bmforge-component-testing
component_id: "bmforge.testing"
spec_version: "0.3.0"
spec_status: "draft"
---

**Which observation would convince the actor that this build works?**
Design a check that can distinguish that outcome from a plausible defect.
Keep the answer with the project so a future maintainer can change the
automation without losing the reason for the test.

## Plan one iteration

The architect identifies the decision, scope and acceptable risk. The test
designer names the cases that would settle it, the environment, resources,
timing and success criteria. Agree those before running the checks. One
person or agent can perform several roles. Preserve the source of intent
and label inferred behaviour for review.

| When | Evidence to seek |
| --- | --- |
| Inception | Identify significant alternatives, costly failures and hard-to-observe requirements. Resolve ambiguities with examples. |
| Elaboration | Exercise the riskiest collaboration in a working build. Include real interfaces where substitutes would conceal the risk. |
| Construction | Test each changed unit, integrate each build and test the resulting system at iteration end. Recheck earlier behaviour affected by shared components. |
| Transition | Verify installation, configuration and acceptance on the agreed targets. Reproduce reported failures, retest fixes and evaluate regressions. |

Phase describes emphasis. Within each iteration, revisit the affected
requirements, analysis, design, implementation, deployment and tests together.

## Maintain the test model

Start with the project's scenario and the applicable version of each
component contract. Keep three things distinguishable even in a single table.

1. **Case.** Give it a stable ID. Name the goal or shared rule, initial state,
   input, relevant conditions, expected observations and what must stay
   unchanged. Derive system cases from actor paths and supplementary
   requirements. Derive integration cases from design interactions, including
   who commits, refuses or rolls back. Unit cases cover the component's
   contract, representative inputs, boundaries and critical internal paths.
2. **Procedure.** Describe how to arrange the state, act through the intended
   interface, make independent observations and release owned fixtures.
   Share a procedure where the steps really agree. A case can require
   several procedures. Manual inspection is valid when its criteria and
   observed result are explicit.
3. **Component.** Link the executable checks and fixtures implementing the
   procedure. The project owns them. Identify any substitutes and what
   remains untested. An assertion derived by calling the function under
   test again cannot establish its correctness.

Vary the data that would expose the suspected error. To check a selection
change, make each displayed value different in the two records. To check
a refusal, establish a working request first, observe the specific refusal
and check retained state. A timeout cannot prove a permission rule.

Select regressions across levels by following changed files, test code,
shared rules and dependencies back to every affected scenario. Preserve
distinct obligations. Retire a case only when its requirement was withdrawn
by decision or equivalent coverage has been demonstrated. Keep the reason.

## Review test ownership and cost

Before release, trace every test and its environment back to a current
outcome, responsible project and target. Include manual checks, fixtures,
helpers, conditional imports, data, services, CI setup and test-only
dependencies. Compare the failures that overlapping checks can detect.
Two checks at different boundaries may both be necessary. A passing test
can still exercise a withdrawn feature.

Record the decision or equivalent evidence before retirement. Verify other
callers before removing shared setup. Update cases, plans, procedures and
environment instructions together. Preserve obligations that still apply.
Rerun full discovery and coverage with only the remaining prerequisites.
Report missing evidence to its owner. An unexplained gap blocks release.

## Review required evidence

Before looking at existing tests, select a scenario or contract section.
Record each **obligation** independently of the cases. Give it a stable ID,
source with version or decision, expected result and all affected scenarios.
For a shared rule, trace every caller and relevant exception. Keep these
entries when a case disappears. Review the scope against the source whenever
intent or its implementation changes. An omitted rule is invisible to a
comparison that starts with the inventory.

For each obligation, say **where** the result must be observed and **who**
can supply it. Distinguish inspection of an artifact, exercise with a
substitute and exercise on a real target. Name the precise boundary. A real
database test can establish what the library commits. The application owner
still needs to show which writes the application puts inside that transaction.

Link cases to these required observations. A case can serve several rules on
the same target. Require every linked case for a given rule and target to
pass. Report a missing case separately from a case that could not run.
Compare each assertion with the promised result before accepting the
evidence. Neither the test level nor a target label establishes sufficiency.

## Execute and evaluate

Use a named build or working tree and identify the actual environment.
Obtain authorization for state changes. Use isolated data, local remotes
and bounded external operations. Never infer permission to access a live
system from a test plan. Keep secrets and private logs out of reports.

Compare the planned cases with actual observations. Record the following
outcomes per case. A plan requires evidence for every selected case.

| Outcome | Meaning |
| --- | --- |
| PASS | The required observations and invariants held. |
| FAIL | A check contradicted the expectation or encountered an unexpected error. |
| BLOCKED | A prerequisite, executable check or reliable result was unavailable. |
| NOT RUN | Execution is pending, including a pending manual procedure. |

A negative test passes when the specified refusal and its consequences
are observed. Record application errors separately from harness faults.
Report case counts, untested conditions, defect status and the remaining
decision. Use execution coverage and defect trends where informative.
Never infer requirement coverage from method counts.

Follow a discrepancy back through the test, environment, implementation,
design and intent. Record the first disagreement, its owner and the smallest
reproduction. After repair, repeat the case and affected regressions.
Preserve the original expectation until the decision owner changes it.

Use the project's review record or the supplied review starter. With
BMForge UP documentation, link the evaluation from the scenario's acceptance
section. A run establishes only its stated scope. Required checks without
a pass leave readiness open. The release checkpoint independently reviews
the exact clean candidate. Publication and deployment require separate evidence.

## Optional unittest command

Projects may keep their native test tools. For Python unittest projects,
copy the pinned `assets/test` to `scripts/test` and make it executable.
Adapt `assets/model.toml` as `tests/model.toml` in the same project.
Review existing files before adoption. Use the project's Python from its
root. The runner executes trusted project tests with their existing permissions.

```sh
scripts/test --list
scripts/test --use-case UC-07
scripts/test --case TC-07-02
scripts/test --plan iteration
scripts/test --integration
scripts/test --regression
scripts/test
```

### Review an inventory with the command

Adapt the pinned `assets/obligations.toml` as `tests/obligations.toml`.
The command reads this file only for `--coverage`. Ordinary discovery
answers whether the existing suite passes. Run both checks when evaluating
the declared obligations.

- Each `targets` entry names an `owner`, a `kind` (`inspection`, `substitute`
  or `real`) and a `context` describing the observation.
- Each `obligations` entry supplies `source`, `expect`, a nonempty list of
  `scenarios` and a nonempty list of target IDs in `requires`.
- In the model, link a case by adding both `target` and a nonempty list of
  `obligations`. Each named rule must require that target. Leave unrelated
  cases outside the review. Invalid links stop the review before test imports.

```sh
scripts/test --coverage --list
scripts/test --coverage SCHEDULE-REFUSE
scripts/test --coverage
```

Preview shows PLANNED or NO CASE for each required observation. Execution
runs the linked cases for one rule or all rules, sharing each method once.
Each rule and target counts once. Report FAIL before BLOCKED, then NOT RUN,
then PASS when combining case outcomes. NO CASE leaves execution incomplete
even when no linked cases remain. The scheduling example leaves the real
driver view uncovered after a refused edit. A successful simulation cannot
satisfy it. The example method IDs need project implementations.

### Select and run cases

- Each entry in `cases` supplies `goal`, `level` (unit, integration, system
  or acceptance), `given` including the action, `expect` including invariants,
  and a nonempty list `via` of procedure IDs. Reference the decision through
  the goal. Keep the expectation in one place.
- Each entry in `procedures` has either `steps` with `checks` (exact unittest
  method IDs relative to `tests/`) or a `manual` instruction. Every listed
  method must succeed. Use separate procedures when cases can fail
  independently. A shared method executes once per invocation.
- Each entry in `plans` lists required case IDs. `--regression` selects the
  plan named `regression`. Use one selector at a time. Add `--list` to
  inspect the selection without importing test code.
- Use an empty temporary bytecode cache when loading project modules.
  Same-size edits within one timestamp can otherwise reuse stale code.
  Leave the project's existing cache intact.
- With no selector, run all cases and the complete discovery suite under
  `tests/`. Report additional checks separately. Keep them during adoption
  until their obligations are understood. An incomplete or failed discovery
  run cannot pass. Full discovery names each unmapped method and each
  procedure referenced by no case, including manual procedures. These are
  review findings and leave execution status unchanged. Focused selections
  exercise their own checks only and omit this whole-suite comparison.
- Exit 0 means a valid listing or successful execution of the requested
  scope. Exit 1 indicates failure. Exit 2 indicates an invalid request,
  blocked verification or pending work. Failure takes precedence over gaps.
  Manual evidence belongs in the evaluation. The command cannot certify it
  or judge whether an assertion is sufficient.

## Approved runtime modules

None in the application. The optional standalone development command uses
Python 3.11+ with argparse, pathlib, subprocess, sys, tempfile, tomllib and unittest,
and local Git for revision evidence in a checkout. Fixtures and test tools
remain project decisions. The skill requires no running BMForge service.

## Acceptance checks

- Leave a passing unmapped method and an unused manual procedure. Verify
  full discovery names both, ignores a shared procedure still in use and
  clears the findings after cleanup. Check a focused run separately.
- Derive a success and an exception independently. Give a reviewer a passing
  check with indistinguishable inputs. Identify the missing observation and
  demonstrate a check that detects the defect.
- Exercise case, goal, level, regression and plan selection. Trace each result
  back to the case and procedure. Run a shared check once. Include an
  additional failing test in discovery and verify the full run fails.
- Withhold a prerequisite, remove a method, skip a subtest and leave a manual
  step pending. None may produce a successful execution. Reject empty or
  unknown selections. Show that listing imports no project tests.
- Introduce a known failure while retaining the prior file size, timestamp
  and cached bytecode. Trace its affected cases, repair it and rerun.
  Preserve the initial expectations and show the revision and environment.
- In disposable projects, verify offline delivery and independent attachment.
  Preserve existing tests, instructions and release tooling. Verify edits to
  project copies leave pin integrity intact and edits to pins are detected.
- Start with two obligations in one contract. Inspect one, simulate the
  other and exercise only one in an application. Identify the missing
  observation, its owner and every affected scenario. Remove the final case
  and its check. Show that discovery can pass while review still reports
  the missing evidence. A pending second case must prevent a target pass.
