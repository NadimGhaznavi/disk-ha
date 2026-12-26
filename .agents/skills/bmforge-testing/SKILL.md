---
name: bmforge-testing
description: Design, run and evaluate USDP tests from use cases, design interactions and component contracts. Use for iteration plans, missing evidence, coverage reviews, regression selection and assessing what a passing or failed test establishes.
---

# Decide what the build must demonstrate

Apply [our Unified Process](references/usdp.md).
Use [testing](references/usdp/testing.md) to separate the [case](references/usdp/testing.md#test-case), [procedure](references/usdp/testing.md#test-procedure) and [evidence](references/usdp/testing.md#evidence).

Read the affected project scenario and the relevant sections of
`references/specification.md`. In BMForge itself use
`pages/component-testing.md`. Keep test design and observations separate.
Start where the question arises.

- **Plan.** Identify the actor, decision source, riskiest uncertainty,
  build and environment. Set criteria before running tests. Use
  [the review starter](assets/review.md) if the project lacks a record.
- **Review coverage.** Start with the source of each obligation. Check
  [the inventory](assets/obligations.toml) pattern against the project's
  own scope. Trace every affected scenario. Identify who must observe
  what on each target. Separate inspection, substitutes and real execution.
  Name any obligation with no case, including when all tests passed.
- **Design.** Before reading assertions, derive a success and a consequential
  exception. State what changes and what must survive. Walk the design for
  failure points. Name one plausible wrong implementation per important
  observation and explain how the procedure distinguishes it.
- **Implement or run.** Respect the authorized scope and existing tools.
  Reuse procedures and controlled fixtures. For unittest projects the
  optional command and [worked model](assets/model.toml) are described in
  the specification. In a pin the command is `assets/test`. Leave pins
  intact. For read-only review of an adopted model, use
  `scripts/test --coverage --list`. Run `--coverage` only when authorized.
- **Review the test environment.** Trace passing checks, fixtures, helpers,
  CI setup and dependencies to current outcomes and owners. Investigate
  unmapped methods and unused procedures. Record withdrawn requirements
  or equivalent coverage before retirement. Retest without retired inputs.
- **Evaluate.** Compare the plan with the actual run. Distinguish PASS,
  FAIL, BLOCKED and NOT RUN. For each gap, follow the evidence back to
  the earliest disagreement, including a faulty assertion or fixture.
  Keep NO CASE distinct from blocked execution. Record what a passing
  check still leaves unproven. Name the next check and owner for each
  gap. Preserve approved intent. Recheck shared callers.

Return the scope, revision, environment, case evidence, remaining uncertainty
and decision owner. Link the project evaluation from the scenario when
authorized. Where installed, use `bmforge-up-docs` for the wider iteration
and `bmforge-checkpoint` for release review. Never record a release pass
from a test run alone.
