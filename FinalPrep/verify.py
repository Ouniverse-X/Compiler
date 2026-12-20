"""Run the local exam drills with the course MARS jar and a source ZIP or directory."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE_PACKAGES = ("frontend", "ir", "backend")
COMPILER_FILES = (
    "mips.txt", "ir.txt", "mips_before.txt", "mips_after.txt",
    "ir_before.txt", "ir_after.txt",
)
COMPARISON_FILES = COMPILER_FILES[2:]


def run(command, cwd, *, data="", timeout=30):
    result = subprocess.run(
        command, cwd=cwd, input=data, text=True, encoding="utf-8",
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
    )
    if result.returncode:
        message = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"{command[0]} exited {result.returncode}\n{message[-3600:]}")
    return result.stdout


def compile_sources(source, work, classes):
    if source.is_dir():
        directory = source
    else:
        directory = work / "source"
        with zipfile.ZipFile(source) as archive:
            archive.extractall(directory)
    if not (directory / "Compiler.java").is_file():
        raise RuntimeError("Compiler.java must be at the source directory or ZIP root")
    files = [directory / "Compiler.java"]
    for package in SOURCE_PACKAGES:
        files.extend(sorted((directory / package).rglob("*.java")))
    run(
        ["javac", "--release", "17", "-encoding", "UTF-8", "-d", str(classes),
         *map(str, files)],
        work, timeout=90,
    )


def mars(jar, cwd, asm, stdin):
    filename = f"{asm}.json"
    jar_options = [
        "--no-copyright", "--messages-to-stderr", "--assemble-error-exit-code=1",
        "--simulate-error-exit-code=2", f"--instruction-statistics={filename}",
    ]
    out = run(["java", "-jar", str(jar), *jar_options, asm], cwd, data=stdin)
    cycles = json.loads((cwd / filename).read_text(encoding="utf-8"))["finalCycles"]
    return out, cycles


def verify_case(case, source_text, directory, classes, jar):
    directory.mkdir()
    (directory / "testfile.txt").write_text(source_text, encoding="utf-8")
    # Seed stale files to test both branches of the driver. MARS parses only fresh output.
    for name in (*COMPILER_FILES, "error.txt"):
        (directory / name).write_text("stale\n", encoding="utf-8")
    run(["java", "-Dcompiler.emitComparison=true", "-cp", str(classes), "Compiler"], directory)
    error_path = directory / "error.txt"
    expected = case["expected"]
    if case.get("diagnostic"):
        found = error_path.read_text(encoding="utf-8") if error_path.is_file() else None
        if found != expected:
            raise RuntimeError(f"diagnostics expected {expected!r}, read {found!r}")
        leftovers = [name for name in COMPILER_FILES if (directory / name).exists()]
        if leftovers:
            raise RuntimeError(f"diagnostics left stale outputs: {leftovers}")
        return "diagnostics match"
    if error_path.exists():
        raise RuntimeError(f"unexpected diagnostics: {error_path.read_text(encoding='utf-8').strip()}")
    for name in ("mips.txt", *COMPARISON_FILES):
        path = directory / name
        if not path.is_file() or path.read_text(encoding="utf-8") == "stale\n":
            raise RuntimeError(f"missing fresh {name}")
    cycles = []
    for name in ("mips_before.txt", "mips_after.txt"):
        actual, cost = mars(jar, directory, name, case.get("stdin", ""))
        if actual != expected:
            raise RuntimeError(f"{name} expected {expected!r}, read {actual!r}")
        cycles.append(cost)
    off, on = cycles
    return f"MARS stdout matches, FinalCycles {off:g} -> {on:g}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="root of Java source or a source ZIP")
    parser.add_argument("--suite", choices=("baseline", "a", "b", "mock", "all"), default="baseline")
    parser.add_argument("--case", help="run one case by ID, overriding --suite")
    parser.add_argument("--keep", action="store_true", help="keep outputs in a new results directory")
    parser.add_argument("--mars", type=Path, default=ROOT / "Ref" / "mars-2026-BUAA.jar")
    parser.add_argument("--oracle", action="store_true",
                        help="run equivalent base-language programs for drills")
    args = parser.parse_args()
    source, jar = args.source.resolve(), args.mars.resolve()
    if not source.exists() or not jar.is_file():
        parser.error("source pack/directory and MARS jar must exist")
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    if args.case:
        cases = [case for case in cases if args.case == case["id"]]
        if not cases:
            parser.error("unknown case ID")
    else:
        cases = [case for case in cases if args.suite in (case["suite"], "all")]
    results = None
    if args.keep:
        (HERE / "results").mkdir(exist_ok=True)
        results = Path(tempfile.mkdtemp(prefix="run-", dir=HERE / "results"))
        print(f"Results: {results}", flush=True)
    failed, passed, skipped = 0, 0, 0
    with tempfile.TemporaryDirectory(prefix="compiler-final-") as scratch:
        work = Path(scratch)
        classes = work / "classes"
        try:
            compile_sources(source, work, classes)
        except (RuntimeError, OSError, subprocess.TimeoutExpired, zipfile.BadZipFile) as error:
            print(f"Compilation failed: {error}", file=sys.stderr)
            return 1
        for case in cases:
            source_text = case["source"]
            if args.oracle and case["suite"] != "baseline":
                source_text = case.get("oracle")
                if source_text is None:
                    print(f"SKIP {case['id']}: only defined for the expanded grammar")
                    skipped += 1
                    continue
            try:
                message = verify_case(case, source_text, (results or work) / case["id"], classes, jar)
                print(f"PASS {case['id']}: {message}")
                passed += 1
            except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError, KeyError) as error:
                print(f"FAIL {case['id']}: {error}")
                failed += 1
    print(f"{passed} passed, {failed} failed, {skipped} skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
