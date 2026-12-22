"""Controlled mutation experiment for the bookstore project.

Run from the project root (the directory containing requirements.txt):

    python mutation_experiment.py --label run1

How it works
  1. The project is copied to a temporary directory. The real files are
     never modified, so no active mutant can be committed by accident.
  2. Both suites must pass on the unmutated code, otherwise the run aborts.
  3. Each mutant changes exactly one expression. After every mutant the
     original file content is restored in the temporary copy.
  4. Results are written to evidence/mutation_<label>.csv (table) and
     evidence/mutation_<label>.log (full log with pytest output).

Suites
  starter  : tests/test_starter.py only
  expanded : every test in tests/ (including the starter tests)
"""
import argparse
import csv
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TIMEOUT_SECONDS = 60
SUITES = {'starter': ['tests/test_starter.py'], 'expanded': ['tests']}

P = 'bookstore/pricing.py'
O = 'bookstore/orders.py'

# (ID, operator type, file, line, original expression, mutated expression)
MUTANTS = [
    ('M01', 'relational', P, 2, 'subtotal < 0', 'subtotal <= 0'),
    ('M02', 'relational', P, 4, 'subtotal >= 10000', 'subtotal > 10000'),
    ('M03', 'boolean', P, 4, 'premium and subtotal', 'premium or subtotal'),
    ('M04', 'constant', P, 5, 'return 15', 'return 14'),
    ('M05', 'constant', P, 9, 'return 5', 'return 6'),
    ('M06', 'relational', P, 14, 'subtotal < 0', 'subtotal <= 0'),
    ('M07', 'relational', P, 16, 'subtotal >= 15000', 'subtotal > 15000'),
    ('M08', 'constant', P, 19, 'return 500', 'return 501'),
    ('M09', 'arithmetic', P, 26, '// 100', '/ 100'),
    ('M10', 'arithmetic', P, 27, 'subtotal - discount', 'subtotal + discount'),
    ('M11', 'arithmetic', P, 27, '+ shipping_fee', '- shipping_fee'),
    ('M12', 'constant', O, 8, 'premium=False', 'premium=True'),
    ('M13', 'constant', O, 9, 'coupon=False', 'coupon=True'),
    ('M14', 'constant', O, 9, 'express=False', 'express=True'),
    ('M15', 'relational', O, 12, 'quantity <= 0', 'quantity < 0'),
    ('M16', 'boolean', O, 12, 'or unit_price', 'and unit_price'),
    ('M17', 'relational', O, 12, 'unit_price <= 0', 'unit_price < 0'),
    ('M18', 'relational', O, 14, 'quantity > self', 'quantity >= self'),
    ('M19', 'arithmetic', O, 17, '-= quantity', '+= quantity'),
    ('M20', 'relational', O, 24, "!= 'PLACED'", "== 'PLACED'"),
    ('M21', 'relational', O, 30, "!= 'PLACED'", "== 'PLACED'"),
    ('M22', 'arithmetic', O, 32, "+= order", "-= order"),
]

# If you can PROVE that a surviving mutant behaves like the original for every
# in-scope input, add it here with the reason, e.g. {'M99': 'because ...'}.
# Survival alone is not a proof.
EQUIVALENT = {}


def read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def mutate(text, line_no, old, new):
    lines = text.splitlines(keepends=True)
    if line_no > len(lines) or lines[line_no - 1].count(old) != 1:
        found = lines[line_no - 1].strip() if line_no <= len(lines) else '(no line)'
        raise SystemExit(f'ERROR: expected exactly one {old!r} on line {line_no}, '
                         f'found: {found}')
    lines[line_no - 1] = lines[line_no - 1].replace(old, new)
    return ''.join(lines)


def run_suite(workdir, targets):
    """Return (outcome, killing_tests, passed_count, output)."""
    report = workdir / 'report.xml'
    report.unlink(missing_ok=True)
    # No bytecode files: a same-size mutant could otherwise run stale code.
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
    cmd = [sys.executable, '-m', 'pytest', *targets, '-q', '--tb=line',
           '-p', 'no:cacheprovider', f'--junitxml={report}']
    try:
        done = subprocess.run(cmd, cwd=workdir, env=env, capture_output=True,
                              text=True, encoding='utf-8', errors='replace',
                              timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return 'timeout', [], 0, f'Timed out after {TIMEOUT_SECONDS} s'
    output = done.stdout + done.stderr
    if done.returncode not in (0, 1) or not report.exists():
        return 'invalid', [], 0, output
    cases = list(ET.parse(report).getroot().iter('testcase'))
    failed = [f"{c.get('classname')}::{c.get('name')}" for c in cases
              if c.find('failure') is not None or c.find('error') is not None]
    outcome = 'survived' if done.returncode == 0 else 'killed'
    return outcome, failed, len(cases) - len(failed), output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--label', default='run1', help='name used in output files')
    label = parser.parse_args().label

    log_lines = []

    def log(text='', screen=True):
        log_lines.append(text)
        if screen:
            print(text, flush=True)

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / 'project'
        work.mkdir()
        skip = shutil.ignore_patterns('__pycache__', '*.pyc')
        for name in ('bookstore', 'tests'):
            shutil.copytree(ROOT / name, work / name, ignore=skip)

        log(f'Mutation experiment: {label}')
        log(f'Python {platform.python_version()} on {platform.system()}')
        log(f'Mutants: {len(MUTANTS)}')
        log()
        for suite, targets in SUITES.items():
            outcome, failed, passed, output = run_suite(work, targets)
            log(f'Baseline, {suite} suite: {passed} passed, {len(failed)} failed')
            log(output, screen=False)
            if outcome != 'survived':
                print(output)
                raise SystemExit('ERROR: the baseline must pass before mutating. '
                                 'Are all three defects fixed?')
        log()

        for mid, kind, file, line, old, new in MUTANTS:
            target = work / file
            original = read(target)
            write(target, mutate(original, line, old, new))
            row = {'id': mid, 'operator': kind, 'file': file, 'line': line,
                   'original': old, 'mutated': new}
            log('=' * 70, screen=False)
            log(f'{mid} {file}:{line}  {old}  ->  {new}', screen=False)
            for suite, targets in SUITES.items():
                outcome, failed, passed, output = run_suite(work, targets)
                if outcome == 'survived' and mid in EQUIVALENT:
                    outcome = 'equivalent'
                row[f'{suite}_result'] = outcome
                row[f'{suite}_failed_count'] = len(failed)
                row[f'{suite}_killed_by'] = '; '.join(failed)
                log(f'--- {suite}: {outcome}', screen=False)
                log(output, screen=False)
            write(target, original)
            assert read(target) == original
            rows.append(row)
            log(f"{mid}  {file}:{line:<3} {old:>22} -> {new:<22} "
                f"starter={row['starter_result']:<9} "
                f"expanded={row['expanded_result']} "
                f"({row['expanded_failed_count']} failing tests)")

    log()
    log('SUMMARY')
    for suite in SUITES:
        results = [r[f'{suite}_result'] for r in rows]
        n = {k: results.count(k) for k in
             ('killed', 'survived', 'equivalent', 'invalid', 'timeout')}
        scored = n['killed'] + n['survived']
        score = 100 * n['killed'] / scored if scored else 0
        log(f'{suite:<9}' + ', '.join(f'{k}={v}' for k, v in n.items()))
        log(f"         mutation score = {n['killed']} / {scored} = {score:.1f}%")
    alive = [r['id'] for r in rows if r['expanded_result'] == 'survived']
    log('Survivors of the expanded suite: ' + (', '.join(alive) or 'none'))
    if EQUIVALENT:
        log('Equivalent (justified): ' + str(EQUIVALENT))

    evidence = ROOT / 'evidence'
    evidence.mkdir(exist_ok=True)
    csv_path = evidence / f'mutation_{label}.csv'
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    log_path = evidence / f'mutation_{label}.log'
    log_path.write_text('\n'.join(log_lines), encoding='utf-8')
    print(f'\nSaved: evidence/{csv_path.name} and evidence/{log_path.name}')


if __name__ == '__main__':
    main()
