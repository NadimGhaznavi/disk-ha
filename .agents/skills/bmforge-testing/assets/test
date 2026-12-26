#!/usr/bin/env python3
"""Evaluate a project-owned test model from the project root."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
import unittest


BMFORGE_COMPONENT = {"id": "bmforge.testing", "spec_version": "0.3.0"}
LEVELS = ("unit", "integration", "system", "acceptance")


def names(values, label):
    if not isinstance(values, list) or not values or not all(
            isinstance(value, str) and value.strip() for value in values):
        raise ValueError(f"{label} requires a nonempty list of names")
    if len(set(values)) != len(values):
        raise ValueError(f"{label} contains duplicate names")
    return values


def fields(record, label, required, *arrays):
    expected = set(required).union(arrays)
    if not isinstance(record, dict) or set(record) != expected:
        raise ValueError(f"{label} requires exactly {', '.join(sorted(expected))}")
    for key in required:
        if not isinstance(record[key], str) or not record[key].strip():
            raise ValueError(f"{label} requires text for {key}")
    for array in arrays:
        names(record[array], f"{label}.{array}")


def tables(filename, sections):
    with Path("tests", filename).open("rb") as stream:
        model = tomllib.load(stream)
    if set(model) != set(sections):
        raise ValueError(f"Expected {', '.join(sections)} in tests/{filename}")
    for section, table in model.items():
        if not isinstance(table, dict) or not table or not all(key.strip() for key in table):
            raise ValueError(f"Expected named entries in {section}")
    return tuple(model[key] for key in sections)


def read_model():
    cases, procedures, plans = tables("model.toml", ("cases", "procedures", "plans"))
    for key, procedure in procedures.items():
        if isinstance(procedure, dict) and "manual" in procedure:
            fields(procedure, key, ["manual"])
        else:
            fields(procedure, key, ["steps"], "checks")
            for method in procedure["checks"]:
                parts = method.split(".")
                if (len(parts) < 3 or not all(part.isidentifier() for part in parts)
                        or not parts[-3].startswith("test") or not parts[-1].startswith("test")):
                    raise ValueError(f"{key} needs an exact unittest method ID, got {method}")
    for key, case in cases.items():
        text = ["goal", "level", "given", "expect"]
        lists = ["via"]
        if isinstance(case, dict) and ("target" in case or "obligations" in case):
            text.append("target")
            lists.append("obligations")
        fields(case, key, text, *lists)
        if case["level"] not in LEVELS:
            raise ValueError(f"{key} has unknown level {case['level']}")
        for name in case["via"]:
            if name not in procedures:
                raise ValueError(f"{key} references unknown procedure {name}")
    for key, plan in plans.items():
        for name in names(plan, key):
            if name not in cases:
                raise ValueError(f"{key} references unknown case {name}")
    return cases, procedures, plans


def read_obligations(cases, requested):
    """Start from the required observations, even if no case names them."""
    targets, obligations = tables("obligations.toml", ("targets", "obligations"))
    for name, target in targets.items():
        fields(target, name, ["owner", "kind", "context"])
        if target["kind"] not in ("inspection", "substitute", "real"):
            raise ValueError(f"{name} has unknown evidence kind {target['kind']}")
    for key, rule in obligations.items():
        fields(rule, key, ["source", "expect"], "requires", "scenarios")
        for target in rule["requires"]:
            if target not in targets:
                raise ValueError(f"{key} requires unknown target {target}")
    for case_id, case in cases.items():
        for key in case.get("obligations", ()):
            if key not in obligations:
                raise ValueError(f"{case_id} references unknown obligation {key}")
            if case["target"] not in obligations[key]["requires"]:
                raise ValueError(f"{case_id} names unrequested target {case['target']} for {key}")
    if requested is not True:
        if requested not in obligations:
            raise ValueError(f"Unknown obligation {requested}")
        obligations = {requested: obligations[requested]}
    return targets, obligations


def report_coverage(review, cases, outcomes=None):
    targets, obligations = review
    total = passed = missing = 0
    for key, rule in obligations.items():
        print(f"{key}  {rule['source']}")
        print("  Affects", ", ".join(rule["scenarios"]))
        print("  Expect", rule["expect"])
        for name in rule["requires"]:
            total += 1
            target = targets[name]
            linked = [case_id for case_id, case in cases.items()
                      if case.get("target") == name and key in case["obligations"]]
            if not linked:
                status = "NO CASE"
                missing += 1
            elif outcomes is None:
                status = "PLANNED"
            else:
                observed = {outcomes[case_id] for case_id in linked}
                status = next(s for s in ("FAIL", "BLOCKED", "NOT RUN", "PASS") if s in observed)
                passed += status == "PASS"
            print(f"  {status}  {name} [{target['kind']}] {target['owner']} — {target['context']}")
            if linked:
                print("    Cases", ", ".join(linked))
    summary = f"Required observations: {total}, {missing} without a case"
    print(summary if outcomes is None else f"{summary}, {passed} passed")
    return passed == total


def select(args, cases, plans):
    if args.plan is not None:
        if args.plan not in plans:
            raise ValueError(f"Unknown plan {args.plan}")
        return {key: cases[key] for key in plans[args.plan]}
    if args.case is not None:
        return {key: case for key, case in cases.items() if key == args.case}
    if args.use_case is not None:
        return {key: case for key, case in cases.items() if case["goal"] == args.use_case}
    if args.level:
        return {key: case for key, case in cases.items() if case["level"] == args.level}
    return cases


def list_cases(selected, procedures):
    for key, case in selected.items():
        print(key, case["goal"], case["level"])
        print("  Given", case["given"])
        print("  Expect", case["expect"])
        for name in case["via"]:
            procedure = procedures[name]
            if "manual" in procedure:
                print(" ", name, "MANUAL", procedure["manual"])
            else:
                print(" ", name, procedure["steps"])
                for check in procedure["checks"]:
                    print("   ", check)


def revision():
    if not Path(".git").exists():
        return "unversioned working tree"
    status = subprocess.check_output(
        ["git", "--no-optional-locks", "status", "--porcelain=v2", "--branch"], text=True)
    lines = status.splitlines()
    head = next(line.removeprefix("# branch.oid ") for line in lines if line.startswith("# branch.oid "))
    return head + (" + working changes" if any(not line.startswith("#") for line in lines) else " clean")


def methods(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from methods(test)
        else:
            yield test


class Observations(unittest.TestResult):
    """Only a positive success event establishes a passing check."""

    def __init__(self):
        super().__init__()
        self.passed = set()

    def addSuccess(self, test):
        self.passed.add(test.id())
        super().addSuccess(test)


def discover(required, full):
    sys.path[:0] = [str(Path.cwd()), str(Path("tests").resolve())]
    loader = unittest.TestLoader()
    if full:
        return loader.discover("tests")
    # Use the same discovery and module skip semantics in both modes.
    loader.testNamePatterns = sorted(required)
    files = {method.split(".")[-3] + ".py" for method in required}
    return unittest.TestSuite(loader.discover("tests", pattern=name) for name in sorted(files))


def report_problems(result):
    failed = set()
    for test, detail in result.failures + result.errors:
        failed.add(getattr(test, "test_case", test).id())
        print(detail, file=sys.stderr)
        print("FAIL ", test.id())
    for test in result.unexpectedSuccesses:
        failed.add(test.id())
        print("FAIL  Unexpected success", test.id())
    for test, reason in result.skipped:
        print("BLOCKED ", test.id(), reason)
    for test, _ in result.expectedFailures:
        print("BLOCKED  Expected failure", test.id())
    return failed


def execute(selected, procedures, full, review):
    checks = {key: {method for name in case["via"]
                    for method in procedures[name].get("checks", [])}
              for key, case in selected.items()}
    required = set().union(*checks.values())
    suite = discover(required, full)
    inventory = {test.id() for test in methods(suite)}
    if len(inventory) != suite.countTestCases():
        raise ValueError("Duplicate unittest method IDs")
    for method in sorted(required - inventory):
        print("BLOCKED  Missing check", method)

    if full:
        used = {name for case in selected.values() for name in case["via"]}
        for name in sorted(procedures.keys() - used):
            print("REVIEW  Unused procedure", name)
        for method in sorted(inventory - required):
            print("REVIEW  Unmapped method", method)

    result = Observations()
    suite.run(result)
    failed = report_problems(result)
    counts = dict.fromkeys(("PASS", "FAIL", "BLOCKED", "NOT RUN"), 0)
    outcomes = {}
    for key, case in selected.items():
        pending = [name for name in case["via"] if "manual" in procedures[name]]
        if checks[key] & failed:
            outcome = "FAIL"
        elif checks[key] - result.passed:
            outcome = "BLOCKED"
        elif pending:
            outcome = "NOT RUN"
        else:
            outcome = "PASS"
        counts[outcome] += 1
        outcomes[key] = outcome
        print(f"{outcome:<8} {key}  {case['goal']}  via {', '.join(case['via'])}")
        if outcome != "PASS":
            print("  Expected", case["expect"])
        for method in sorted(checks[key] - result.passed):
            print("  Check", method)
        for name in pending:
            print("  Manual", name, procedures[name]["manual"])

    print("Cases:", ", ".join(f"{count} {status}" for status, count in counts.items()))
    print(f"Methods: {result.testsRun} run, {len(inventory - required)} outside the model")
    complete = review is None or report_coverage(review, selected, outcomes)
    if not result.wasSuccessful():
        print("Execution: FAIL")
        return 1
    if not complete or counts["PASS"] != len(selected) or inventory != result.passed or result.skipped:
        print("Execution: INCOMPLETE")
        return 2
    print("Execution: PASS")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--list", action="store_true", help="show cases without importing tests")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--case")
    scope.add_argument("--use-case")
    scope.add_argument("--plan")
    scope.add_argument("--coverage", nargs="?", const=True, metavar="OBLIGATION",
                       help="check required evidence for all declared obligations or one ID")
    scope.add_argument("--regression", dest="plan", action="store_const", const="regression")
    for level in LEVELS:
        scope.add_argument("--" + level, dest="level", action="store_const", const=level)
    args = parser.parse_args()
    try:
        cases, procedures, plans = read_model()
        review = None
        if args.coverage is not None:
            review = read_obligations(cases, args.coverage)
            obligations = review[1]
            selected = {key: case for key, case in cases.items()
                        if any(name in obligations for name in case.get("obligations", ()))}
        else:
            selected = select(args, cases, plans)
            if not selected:
                raise ValueError("No cases match this selection")
        if args.list:
            if review:
                report_coverage(review, selected)
            list_cases(selected, procedures)
            return 0
        full = not any((review, args.plan, args.case, args.use_case, args.level))
        print("Build:", revision(), sys.platform, sys.version.split()[0], flush=True)
        print("Scope:", "full discovery" if full else " ".join(sys.argv[1:]), flush=True)
        # -B suppresses writes but can still read stale timestamp-based bytecode.
        with TemporaryDirectory(prefix="test-cache-") as cache:
            sys.pycache_prefix = cache
            return execute(selected, procedures, full, review)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
