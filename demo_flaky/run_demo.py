"""Run the flaky demo 10 times before and 10 times after the repair.

    python demo_flaky/run_demo.py

Each run uses a different test order. The order comes from a fixed seed (the
run number), so the results are repeatable, and 'before' and 'after' are
executed with exactly the same orders. Output: evidence/flaky_demo.txt
"""
import platform
import random
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = 10
TESTS = ['test_place_reduces_stock', 'test_ship_placed_order',
         'test_second_order_uses_remaining_stock']
SHORT = dict(zip(TESTS, ['place', 'ship', 'second']))

lines = [f'Python {platform.python_version()} on {platform.system()}',
         'place  = ' + TESTS[0], 'ship   = ' + TESTS[1], 'second = ' + TESTS[2]]
for name in ('flaky_before', 'flaky_after'):
    lines += ['', f'=== {name}.py ===']
    passed_runs = 0
    for run in range(1, RUNS + 1):
        order = TESTS[:]
        random.Random(run).shuffle(order)
        cmd = [sys.executable, '-m', 'pytest', '-v', '--tb=no',
               '-p', 'no:cacheprovider',
               *[f'demo_flaky/{name}.py::{t}' for t in order]]
        done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        results = re.findall(r'::(\w+) (PASSED|FAILED|ERROR)', done.stdout)
        if [t for t, _ in results] != order:
            sys.exit('ERROR: unexpected pytest output\n' + done.stdout + done.stderr)
        ok = done.returncode == 0
        passed_runs += ok
        detail = ' -> '.join(f'{SHORT[t]}:{r}' for t, r in results)
        lines.append(f"run {run:2} (seed {run:2}): {'PASS' if ok else 'FAIL'}   {detail}")
    lines.append(f'{name}: {passed_runs}/{RUNS} runs passed')

text = '\n'.join(lines) + '\n'
print(text)
out = ROOT / 'evidence' / 'flaky_demo.txt'
out.parent.mkdir(exist_ok=True)
out.write_text(text, encoding='utf-8')
print('Saved: evidence/flaky_demo.txt')
