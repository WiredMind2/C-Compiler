#!/usr/bin/env python3
"""Measure what the optimizer actually does.

For every C file given (files, or directories searched recursively) the script
compiles the program with `ifcc` with all passes enabled and with --nooptim,
counts the instructions in each generated assembly file, checks that both
executables behave like the GCC reference (same stdout and exit status), and
optionally times the executables.  With --ablate it also disables the passes
one at a time to show what each one contributes on its own.

Instruction count = non-empty assembly lines that are not directives (start
with '.'), not labels (end with ':'), after stripping '#' comments.
Memory instructions = instructions with a memory operand, i.e. a '(' in the line.
Frame bytes = sum of the `subq $N, %rsp` stack reservations in the function prologues.

Only the x86-64 backend can be run on a Linux/x86-64 host.

Examples:
  python3 tools/bench-optim.py bench
  python3 tools/bench-optim.py --runs 7 bench
  python3 tools/bench-optim.py --ablate testfiles/99_full_tests bench
  python3 tools/bench-optim.py --static-only testfiles
"""
import argparse
import math
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PASSES = [
    "stack-layout",
    "store-load-stack-fold",
    "store-load-to-register",
    "constant-propagation",
    "dead-reg-def-elim",
    "copy-reg-chain-prop",
    "unused-variable-elim",
]
RUN_TIMEOUT = 20
COMPILE_TIMEOUT = 60


def collect(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for dirpath, _, names in os.walk(p):
                files += [os.path.join(dirpath, n) for n in names if n.endswith(".c")]
        elif p.endswith(".c"):
            files.append(p)
    return sorted(files)


FRAME_RE = re.compile(r"^subq \$(\d+), %rsp$")


def count_instructions(asm):
    """Return (instructions, memory-operand instructions, frame bytes)."""
    total = mem = frame = 0
    for line in asm.splitlines():
        line = line.split("#")[0].strip()
        if not line or line.startswith(".") or line.endswith(":"):
            continue
        total += 1
        if "(" in line:
            mem += 1
        m = FRAME_RE.match(line)
        if m:
            frame += int(m.group(1))
    return total, mem, frame


def run_exe(exe, runs=1):
    """Return (stdout, exit status, median seconds) or None on timeout."""
    times = []
    out = None
    for _ in range(runs):
        t0 = time.perf_counter()
        try:
            r = subprocess.run([exe], stdin=subprocess.DEVNULL, capture_output=True, timeout=RUN_TIMEOUT)
        except subprocess.TimeoutExpired:
            return None
        times.append(time.perf_counter() - t0)
        out = (r.stdout, r.returncode)
    return out[0], out[1], statistics.median(times)


def run_compiler(cmd):
    """Return the compiler's stdout, or None if it fails or hangs."""
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=COMPILE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None
    return r.stdout if r.returncode == 0 else None


def compile_ifcc(ifcc, src, extra):
    return run_compiler([ifcc] + extra + [src])


def build(asm, exe):
    with open(exe + ".s", "w") as f:
        f.write(asm)
    return run_compiler(["gcc", "-o", exe, exe + ".s"]) is not None


def positive_int(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def fewer(before, after):
    return f"{100.0 * (before - after) / before if before else 0.0:.1f}% fewer"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--ifcc", default=os.path.join(ROOT, "compiler", "ifcc"))
    ap.add_argument("--runs", type=positive_int, default=5, help="timed runs per executable (median is reported)")
    ap.add_argument("--static-only", action="store_true", help="do not run or time executables")
    ap.add_argument("--ablate", action="store_true", help="also disable each pass alone and report instruction counts")
    ap.add_argument("--quiet", action="store_true", help="only print the totals")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="ifcc-bench-") as work:
        return bench(args, work)


def bench(args, work):
    files = collect(args.paths)
    rows, skipped, wrong = [], [], []
    ablate_failed = {p: 0 for p in PASSES}

    for src in files:
        name = os.path.relpath(src, ROOT) if src.startswith(ROOT) else src
        base = os.path.join(work, name.replace(os.sep, "_").replace("/", "_")[:-2])
        # GCC reference
        ref_exe = base + ".gcc"
        if run_compiler(["gcc", "-w", "-o", ref_exe, src]) is None:
            skipped.append((name, "gcc rejects"))
            continue
        ref = None
        if not args.static_only:
            ref = run_exe(ref_exe)
            if ref is None:
                skipped.append((name, "timeout/needs stdin"))
                continue
        asm_opt = compile_ifcc(args.ifcc, src, [])
        asm_no = compile_ifcc(args.ifcc, src, ["--nooptim"])
        if asm_opt is None or asm_no is None:
            skipped.append((name, "ifcc rejects"))
            continue
        row = {"name": name, "opt": count_instructions(asm_opt), "no": count_instructions(asm_no)}
        if not args.static_only:
            ok = True
            for tag, asm in (("opt", asm_opt), ("no", asm_no)):
                exe = base + "." + tag
                if not build(asm, exe):
                    ok = False
                    wrong.append((name, tag + ": assembly does not link"))
                    continue
                res = run_exe(exe, args.runs)
                if res is None or (res[0], res[1]) != (ref[0], ref[1]):
                    ok = False
                    wrong.append((name, tag + ": output differs from gcc"))
                else:
                    row["t_" + tag] = res[2]
            if not ok:
                continue
        if args.ablate:
            for p in PASSES:
                asm = compile_ifcc(args.ifcc, src, ["--disable-pass", p])
                if asm is None:
                    ablate_failed[p] += 1
                    row.setdefault("abl", {})[p] = None
                else:
                    n = count_instructions(asm)
                    row.setdefault("abl", {})[p] = n
        rows.append(row)

    if not rows:
        print("no program could be measured")
        return 1

    timed = [r for r in rows if "t_opt" in r]
    if not args.quiet:
        hdr = f"{'program':<58}{'instr noopt':>12}{'instr opt':>10}{'mem noopt':>10}{'mem opt':>9}{'frame noopt':>12}{'frame opt':>10}"
        if timed:
            hdr += f"{'t noopt s':>11}{'t opt s':>9}{'speedup':>9}"
        print(hdr)
        for r in rows:
            line = f"{r['name']:<58}{r['no'][0]:>12}{r['opt'][0]:>10}{r['no'][1]:>10}{r['opt'][1]:>9}{r['no'][2]:>12}{r['opt'][2]:>10}"
            if "t_opt" in r:
                line += f"{r['t_no']:>11.3f}{r['t_opt']:>9.3f}{r['t_no'] / r['t_opt']:>8.2f}x"
            print(line)

    n_no = sum(r["no"][0] for r in rows)
    n_opt = sum(r["opt"][0] for r in rows)
    m_no = sum(r["no"][1] for r in rows)
    m_opt = sum(r["opt"][1] for r in rows)
    f_no = sum(r["no"][2] for r in rows)
    f_opt = sum(r["opt"][2] for r in rows)
    gm = math.exp(statistics.mean(math.log(r["opt"][0] / r["no"][0]) for r in rows))
    print()
    print(f"programs measured: {len(rows)}   skipped: {len(skipped)}   miscompiled: {len(wrong)}")
    print(f"total instructions: noopt={n_no} opt={n_opt} ({fewer(n_no, n_opt)})")
    print(f"total memory-operand instructions: noopt={m_no} opt={m_opt} ({fewer(m_no, m_opt)})")
    print(f"total stack frame bytes (sum of subq $N, %rsp): noopt={f_no} opt={f_opt} ({fewer(f_no, f_opt)})")
    print(f"geometric mean of per-program opt/noopt instruction ratio: {gm:.3f}")
    if timed:
        t_no = sum(r["t_no"] for r in timed)
        t_opt = sum(r["t_opt"] for r in timed)
        sp = math.exp(statistics.mean(math.log(r["t_no"] / r["t_opt"]) for r in timed))
        print(f"runtime over {len(timed)} programs (median of {args.runs} runs each): noopt={t_no:.3f}s opt={t_opt:.3f}s "
              f"total speedup={t_no / t_opt:.2f}x geometric-mean speedup={sp:.2f}x")
    if args.ablate:
        print()
        print(f"ablation: ONE pass disabled, all others on; all passes on = {n_opt} instructions, {f_opt} frame bytes")
        for p in PASSES:
            ok_rows = [r for r in rows if r.get("abl", {}).get(p) is not None]
            tot = sum(r["abl"][p][0] for r in ok_rows)
            ref_tot = sum(r["opt"][0] for r in ok_rows)
            ftot = sum(r["abl"][p][2] for r in ok_rows)
            fref = sum(r["opt"][2] for r in ok_rows)
            print(f"  without {p:<24} instr +{tot - ref_tot:<6} frame bytes +{ftot - fref:<6}"
                  f" ({len(ok_rows)} programs; {ablate_failed[p]} no longer compile)")
    for name, why in wrong:
        print("MISCOMPILED:", name, why)
    if skipped and not args.quiet:
        from collections import Counter
        print("skipped reasons:", dict(Counter(w for _, w in skipped)))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
