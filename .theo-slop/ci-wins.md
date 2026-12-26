# CI execution time

CI_WINS = 0. Verified savings are 0 execution seconds per run, excluding queue time.

The sole workflow, `.github/workflows/ci.yml`, tests Python 3.11, 3.14 and 3.15.
Each job runs one standard-library suite. The local 3.12.14 median is 2.150874 s
per suite, including process startup. Hosted runner times are unmeasured.
The direct help check exercises executable permissions and the shebang.
The unittest help check invokes Python explicitly and checks option text.

There are no dependency installs, Nix or Cargo builds, compiled tools,
duplicate builds or single-job flags. Per-ref cancellation covers PRs and
each job has a 15-minute timeout. Checkout v7.0.1 and setup-python v7.1.0
match actions.lock. WORKFLOW_ACTIONS_LOCK_NEEDED = no.
