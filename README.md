# Online Bookstore testing project
Read the separate student project brief for the authoritative requirements. Run commands from this directory using Python 3.12.

## Run the final tests

    python -m pip install -r requirements.txt
    python -m pytest -v
    python -m pytest --cov=bookstore --cov-branch --cov-report=term-missing --cov-report=xml

Expected result: 78 passed, 50/50 statements and 26/26 branches covered.

## Repeat the experiments

    python mutation_experiment.py --label run2
    python demo_flaky/run_demo.py

- `mutation_experiment.py` applies 22 single-change mutants to a temporary copy and never changes the project files. Results go to `evidence/mutation_<label>.csv` and `.log`.
- `demo_flaky/` contains an intentionally order-dependent test and its repaired version. It is not part of the final suite, and neither pytest nor CI collects it by default.

## Contents

| Path | Content |
|---|---|
| `bookstore/` | Corrected application |
| `tests/` | Final suite: starter, pricing and order tests |
| `evidence/` | Test outputs, coverage reports, mutation log, CI evidence, flaky-test results |
| `.github/workflows/tests.yml` | CI workflow |

The original, uncorrected code is preserved in Git under the tag `baseline`.
