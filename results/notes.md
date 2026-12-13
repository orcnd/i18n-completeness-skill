# Notes on the eval runs

- Iteration 1 ran all 3 cases with and without the skill (Sonnet, executor cost 1.22 USD).
- The usage limit was hit while the last run (ci-check-github-actions, without skill) was finishing:
  its work was complete, but its final message and its grading were cut off. It was graded by hand
  from the artifacts: the workflow runs a repo-local Node checker (own package.json and lockfile,
  installed by `npm ci` in the job); `npm ci && npm run check` exits 1 and names all three gaps;
  de.json was not padded with English. 4/4. After the limit reset it was re-graded by Sonnet
  (`--grade-only`), which also gave 4/4. Its 4200 s wall time includes the wait on the limit.
- No iteration 2: with skill was already 4/4 on every case. The script change made after iteration 1
  (bare `t('k')` without a namespace declaration is reported as "cannot verify" when some namespace
  has the key) is covered by the unit tests in `tests/`, not by a new Sonnet run.
- The ground truth for case 1 is in `evals/nextintl-gaps-before-deploy/ground-truth.json` and in the
  grader statements, not in `files/.grader/`: files under `files/` are copied into the agent's
  working directory, where the agent could read the answers.
- Cases 2 and 3 do not discriminate with Sonnet: plain Sonnet also avoided the false alarms and also
  wrote a working CI check (its own Node script with two npm dependencies). The skill's gain there is
  speed and a zero-dependency check (76 s average with skill), not pass rate.
