# Local CI and Playwright troubleshooting

Status: active runbook
Scope: local CI failures, especially Windows Playwright startup timeouts
Audience: contributors, maintainers, and coding agents

Use this guide before repeating a full diagnosis when a local test run fails. It records the known Windows parallel-startup failure, a fast triage procedure, and the point at which deeper investigation is required.

## Fast triage

Start from the failure text rather than rerunning the complete CI sequence:

| Symptom | First check | Likely interpretation |
|---|---|---|
| `Admin browser-test server did not start` | Run the failing E2E test with `-n 0` | Known local parallel-startup contention when it passes serially |
| `Admin browser-test server did not stop within 30s` | Check whether the preceding errors are startup timeouts | Teardown consequence of a server that never started |
| Several unrelated E2E tests fail during setup at the same time | Inspect the worker count and run with `-n 4` | Resource contention during parallel Admin server startup |
| One Playwright locator assertion fails | Rerun that test alone with `-n 0` | Treat as a potential UI timing flake until reproduced consistently |
| A focused non-browser test fails | Rerun that exact test | Do not apply the Playwright startup workaround to ordinary pytest failures |
| `test_native_count_retains_generation_while_waiting_for_encoder` times out | Check whether the hosted runner was CPU-saturated | The test barrier must tolerate runner scheduling delay; do not rerun the shard as a remedy |

On Windows, begin with:

```powershell
uv run --locked pytest e2e -n 4 -v --tb=short
```

If the failure remains, isolate the affected file or test:

```powershell
uv run --locked pytest e2e/test_admin_models.py -n 0 -v --tb=short
uv run --locked pytest "e2e/test_admin_models.py::test_name" -n 0 -v --tb=short
```

After a failed xdist run, prefer an explicit file or node ID over `--lf`; an interrupted xdist session may not have recorded every failure in pytest's last-failure cache.

## Hosted macOS scheduling delay in asynchronous API tests

Cooperative `asyncio.Event` barriers must not use short wall-clock deadlines to represent
request scheduling. On a saturated hosted runner, the event-loop task can be ready before the
deadline but cannot run until after it, producing a false timeout even though no application
deadlock exists.

`tests/api/test_native_token_count.py` therefore waits for the token-estimation barrier
without a short timeout and keeps a 30-second watchdog around the complete interaction. The
regression cases deliberately delay the barrier beyond the former two-second threshold. A
passing delayed case proves that the assertion depends on the application event rather than
host scheduling latency. Do not rerun the macOS shard to recover this failure; repair the
barrier or its watchdog when the deterministic regression case fails.

## Known Windows parallel-startup failure

### Symptoms

The local CI-equivalent Playwright command can fail on Windows with a group of unrelated setup errors:

```text
TimeoutError: Admin browser-test server did not start
```

Typical evidence includes:

- pytest created more than four workers, commonly `14/14 workers` on the affected workstation;
- numerous E2E tests fail during setup while unrelated tests pass;
- the failures cluster around the same startup window;
- the captured server log shows `Starting ModelGlot...`, followed by provider discovery or import work;
- rerunning the failed tests with `-n 0` passes;
- the complete E2E suite passes serially.

This pattern is an environment and parallelism failure, not evidence that every reported test has a separate regression. The test names are usually incidental because each test independently requests the function-scoped Admin server fixture.

The shared worker policy now prevents this pattern on Windows by capping every tree at four
workers. A run that still shows an automatic worker pool larger than four workers, or the same
startup timeouts, is a regression of that policy and must be investigated.

### Mechanism

`pyproject.toml` enables pytest-xdist globally:

```toml
addopts = "-p e2e.thread_diagnostics -n auto --dist=worksteal"
```

The Windows four-worker cap is shared by every test tree. `tests/worker_limits.py` owns the
policy, and `tests/conftest.py`, `e2e/conftest.py`, and `smoke/conftest.py` apply it through the
`pytest_xdist_auto_num_workers` hook. On Windows, `pytest e2e` therefore creates four workers
instead of one per logical CPU. On other platforms the hook returns no value and `-n auto` keeps
its default behavior.

Every E2E test that needs the Admin UI starts an isolated Uvicorn server in a thread. The fixture waits up to 30 seconds for `server.started`. Under high Windows worker concurrency, importing provider modules, loading the application, and performing provider discovery can exceed that startup budget. The fixture then reports `Admin browser-test server did not start`, even though the application can start normally with less contention.

The separate Playwright assertion timeout is ten seconds. It controls browser assertions and does not extend the 30-second Admin server startup deadline.

The fixture teardown also has its own bounded shutdown budget. A teardown interruption after a startup timeout is not an independent root cause.

### Historical confirmation

On 2026-11-27, two local Windows runs failed with the same startup pattern while different unrelated E2E tests were reported as failed. The affected tests passed when rerun serially, and the complete suite passed with:

```powershell
uv run --locked pytest e2e -n 0 -v --tb=short
```

The result was `338 passed, 1 skipped`. These counts are historical evidence, not expected counts for later versions of the suite.

## Decision procedure

Use this sequence to avoid repeating the investigation:

1. Confirm that the errors are setup errors and contain `Admin browser-test server did not start`.
2. Confirm that pytest created the automatic worker pool rather than a deliberately constrained one.
   On Windows the automatic pool is capped at four workers, so a larger pool means the shared
   worker policy was bypassed.
3. Rerun the failing file or node with `-n 0`.
4. If it passes, run the E2E suite with `-n 4` to verify behavior under controlled parallelism.
5. If both pass, record the automatic-worker failure as local resource contention and continue with the non-Playwright checks.
6. If the test still fails serially, treat it as a real regression or fixture defect and inspect that test's assertion and captured logs.
7. If only a specific test fails repeatedly, investigate it independently rather than changing the global timeout.

Do not increase the server startup deadline merely to hide this known contention pattern. A timeout change requires evidence that the server cannot start within a reasonable budget under controlled parallelism.

## Local commands

The CI-equivalent local Playwright check is:

```powershell
.\scripts\ci.ps1 -Only playwright
```

It installs Chromium and runs the E2E suite with automatic xdist workers. On Windows the shared
worker policy caps that automatic pool at four workers. For diagnosis, prefer an explicit worker
count:

```powershell
uv run --locked pytest e2e -n 4 -v --tb=short
uv run --locked pytest e2e -n 0 -v --tb=short
```

The complete local CI sequence remains:

```powershell
.\scripts\ci.ps1
```

If only its Playwright stage fails with the known pattern, retain the passing output from the other stages and report both results explicitly.

## Hosted macOS runner assignment failures

GitHub-hosted macOS runners are assigned from a capacity-limited pool. When no runner is
available, GitHub retries the assignment for about fifteen minutes and then cancels the
queued job. The cancellation is not caused by the workflow and ignores `timeout-minutes`.

Evidence of that failure mode:

- the job never starts, so it has no runner name and no executed steps;
- the job is `cancelled` roughly fifteen minutes after it was created;
- the check run carries the annotation `The job was not acquired by Runner of type hosted`,
  often followed by `Due to capacity constraints, jobs targeting macOS arm64 runners may
  experience longer queue times.`;
- the aggregate `pytest` and `playwright` checks then fail with `SHARDS_RESULT=abandoned`.

Confirm the diagnosis on the affected run:

```powershell
gh api repos/amedeo82/ModelGlot/actions/jobs/JOB_ID --jq '{runner_name, steps: (.steps | length)}'
gh api repos/amedeo82/ModelGlot/check-runs/JOB_ID/annotations --jq '.[].message'
```

An empty `runner_name`, zero steps, and the acquisition annotation mean that no code ran.

Remedies, in order of preference:

1. The CI matrix uses the `macos-15-intel` pool and requests a single macOS shard per
   suite, because the arm64 pool is the saturated one and every additional queued macOS
   job increases the chance of losing the assignment race.
2. `.github/workflows/ci-retry.yml` re-runs a CI run whose only failures are acquisition
   cancellations. The workflow is triggered by `workflow_run` and therefore only runs once
   it exists on the default branch. It checks out the helper from that same default branch,
   not from the pull-request head, because the helper carries `actions: write`. It stops
   after two re-runs so a genuine failure cannot loop.
3. Manual remedy while a pull request is blocked:

```powershell
gh run rerun 47339165341 --repo amedeo82/ModelGlot --failed
```

A raised job timeout is not a remedy. The timeout bounds the execution of a job that
already has a runner, while the assignment cancellation happens before any step runs.

## CI shard test-selection replay

GitHub Actions splits the Playwright suite into platform-specific shards. To replay a Windows shard's test selection, use the same split and group arguments shown in `.github/workflows/tests.yml`:

```powershell
uv run --locked pytest e2e -c pyproject.toml -v --tb=short `
  -o thread_dump_timeout=10 --durations=20 `
  --tracing=retain-on-failure --screenshot=only-on-failure `
  --full-page-screenshot --output=test-results `
  --splits 3 --group 1 --splitting-algorithm=least_duration
```

Change the group number to replay another shard. Add `-n 4` for a resource-controlled local run.
This command replays test selection, not the hosted timing-instrumentation lifecycle. The workflow
additionally runs `uv run --locked python -m scripts.ci_timings start` and `record`, and passes
`--store-durations --clean-durations --durations-path <working/durations.json>` with the timing
environment declared in `.github/workflows/tests.yml`. Reproduce those steps as well when diagnosing
timing collection rather than a test failure.

## Artifacts and cleanup

Failed Playwright tests retain screenshots and traces under `test-results/`. Some local failure paths can also leave a generated `untracked/` directory at the repository root. Neither location is source code.

Before reviewing or committing the final diff:

```powershell
git status --short
```

Remove generated local artifacts after confirming that no test process is still using them. Do not stage `test-results/` or `untracked/` files.

## Escalation criteria

Investigate the implementation rather than classifying the failure as contention when any of these conditions apply:

- the failing test also fails with `-n 0`;
- the same focused test fails repeatedly in isolation;
- the failure is an assertion or application error rather than a fixture startup timeout;
- the change modifies the E2E fixture, runtime startup, provider imports, or shutdown behavior;
- a hosted CI shard fails with the same test consistently;
- the error occurs with one worker and does not mention the server startup deadline.

When the underlying mechanism changes, update this runbook in the same change so later contributors and agents can reuse the diagnosis instead of rediscovering it.
