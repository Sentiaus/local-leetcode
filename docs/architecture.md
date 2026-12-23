# Architecture

## Components

- **backend**: FastAPI app. Serves the API and (later) the built React UI. Stores data in SQLite.
- **runner** (planned): a separate, locked-down Python container that executes submitted code. No network, memory and CPU limits, read-only filesystem, non-root user. One long-lived container; each submission runs as its own subprocess with a timeout.
- **llm**: Llama 3.2 3B (Q4_K_M) served by Docker Model Runner, declared under `models:` in `docker-compose.yml`.

## Decisions

- **One runner container, not one per submission.** This is a single-user local app. A container per submission gives stronger isolation but costs ~0.5-1s startup and requires mounting the Docker socket, which is root-equivalent access to the host.
- **SQLite over Postgres.** Single user, no concurrent writers, and it's just a file in a volume.
- **Docker Model Runner over a llama.cpp container.** On macOS, containers can't use the GPU. Model Runner runs the model natively on the host with Metal and exposes an OpenAI-compatible API to containers.
- **Llama 3.2 3B.** ~2GB, leaves headroom on a 16GB machine. Measured: ~5s cold first call (model load), ~0.6s warm for a short reply.
- **React + Vite + Monaco for the UI.** Bundled at image build time so the app works fully offline.

## How the backend reaches the model

Compose injects two env vars into the backend container:

- `LLM_URL` (e.g. `http://model-runner.docker.internal/engines/v1/`)
- `LLM_MODEL` (e.g. `ai/llama3.2:3B-Q4_K_M`)

`GET /api/llm/ping` sends a one-line chat completion to confirm the connection works.

## Questions

- The bank (`neenza/leetcode-problems`, pinned to commit `16c26d1`) is baked into the backend image and imported into SQLite on every startup with `INSERT OR IGNORE`, so restarts don't duplicate rows. The database lives in the `data` volume.
- 2,913 problems imported; the 152 without Python starter code (SQL, shell, etc.) are stored but hidden from the API. 2,761 visible.
- Users can add a question by uploading a JSON file in the bank's format (`POST /api/questions`). It is checked for required fields, a valid slug and difficulty, at least one example, and a Python starter that parses.
- LeetCode starter code has empty method bodies, which isn't valid Python. The validator inserts `pass` into empty bodies before parsing. Every bank starter passes this check.
- When a question is added (bank import or upload), its examples are parsed into rows in `test_cases` (`backend/parse_examples.py`). Examples that can't be parsed are skipped, and the reason is stored in `questions.skipped_examples` and returned by the API.
- Parse results on the bank: 6,542 of 6,689 examples (97.8%) become tests; 52 questions end up with no tests. Skips are mostly in-place problems (output is "2, nums = [1,2,_]"), graph problems, and scraped walkthroughs/diagrams instead of Input/Output text.
- Parsing the whole bank takes ~0.25s on first run and ~0.08s on later startups, so it runs synchronously during startup.
- Scraped text contains non-breaking spaces (`\xa0`), which JSON doesn't treat as whitespace; the parser replaces them first.
- Schema changes are not migrated yet. After changing a table, reset the database with `docker compose down -v`.

## Runner

A small HTTP server (`runner/server.py`, standard library only) on port 8001. Only the backend can reach it.

- `POST /run` with `{"code": "...", "stdin": "..."}` returns `stdout`, `stderr`, `exit_code`, `timed_out`, `duration_ms`.
- Each run is a fresh `python -I` subprocess in a temp directory, with a 2s timeout, 256MB address-space limit, and 1MB max file size. Its whole process group is killed after it finishes.
- Container limits: `internal` network (no internet), read-only filesystem except a 64MB `/tmp`, 512MB memory, 1 CPU, 64 processes, all Linux capabilities dropped, non-root user.
- `init: true` puts a tiny init process at PID 1 to reap zombie processes. Without it, a fork bomb left 60+ zombies that used up the process limit and froze the runner.

Checked against hostile code: infinite loop (killed at 2s), 1GB allocation (MemoryError), network access (no DNS), writing outside `/tmp` (read-only), 5MB file (too large), fork bomb (process limit, cleaned up), background child (killed), killing the server (container restarts).

Known limits:

- Submitted code runs as the same user as the server, so it can kill the server. `restart: unless-stopped` brings it back in a few seconds. Running code as a separate user would need the server to run as root.
- A script that leaves a background process holding stdout will hit the timeout, because the server waits for output to close.

## Running tests

`POST /api/questions/{slug}/run` with `{"code": "..."}` runs every test for the question and returns pass/fail, expected vs actual, captured `print` output, errors, and timing per test.

- **One process per test** (`backend/judge.py`). Each test starts clean, so module-level state can't leak between tests, and one slow test can't eat another's time budget. Cost: ~60ms per test.
- **Runner concurrency cap: 2 processes.** Extra requests wait for a free slot; the 2s timeout starts only once a process starts, so waiting doesn't count against you.
- **Harness** (`backend/runner_harness.py`) is a fixed script sent to the runner with the user's code and one test on stdin. It:
  - Pre-imports what LeetCode does (`typing`, `collections`, `heapq`, `math`, ...) and defines `ListNode` / `TreeNode`.
  - Runs user code as `solution.py`, so tracebacks show the user's own line numbers and hide harness frames.
  - Converts inputs/outputs based on the starter's type annotations: `ListNode`, `TreeNode`, and `List[...]` of either, using LeetCode's array format.
  - In-place problems (return type `None`) are judged on the first argument after the call.
  - Node-reference problems (e.g. Lowest Common Ancestor, `p = 5`) look up the node with that value in the first tree argument and judge returned nodes by value.
  - Captures `print` output separately from the result.
- **Comparison** (`backend/compare.py`, runs in the backend, not the sandbox): floats within `1e-5`, `True` never equals `1`, and list order is relaxed according to the question's judging tags (below).

Whole-bank check: each question's first test run against its unmodified starter code. 2,697 of 2,709 run cleanly through the harness. The 12 that don't are unsupported in v1: custom `Node` types (N-ary trees, random pointers, quad trees), `NestedInteger`, and one bank data error (Throne Inheritance writes "no arguments" as `[null]`).

## Judging tags

Each question has `judging_tags` (a column on `questions`):

- `any-order`: the outer list may be in any order; inner lists must still match exactly (Permutations: `[1,2,3]` is not `[3,2,1]`).
- `inner-any-order`: inner lists may be in any order too (3Sum: the numbers inside each triplet).

Bank questions get tags automatically (`backend/judging_tags.py`) from the description and example text. Only phrases about the answer count: "return ... in any order", "the returned array may be in any order", "the order of the output does not matter". "The order of the triplets does not matter" (any object other than the output) adds `inner-any-order`. The old check matched any "any order" in the description, which relaxed 19 questions where the phrase is about the problem, not the answer (Task Scheduler, Reveal Cards In Increasing Order, where a wrong order would have passed), and missed 3Sum, whose phrase is in an example. Now 88 Python questions get `any-order` and 1 (3Sum) gets `inner-any-order`.

Uploaded questions can set `judging_tags` themselves; an empty list means order matters. Without the field, tags are detected the same way. The Tests tab shows the rule in use.

Known limit: Group Anagrams can't be detected as `inner-any-order`; its text only says the answer can be in any order.

## Migrations

`backend/db.py` keeps an ordered `MIGRATIONS` list. On startup, `run_migrations` applies the ones past SQLite's `user_version` and bumps it after each. `create_tables` still creates the original schema and migrations bring every database (fresh or existing) to the latest, so there is one path. Before migrating a database that has questions, it is copied to `app.db.backup-v<version>` in the data volume. Shipped migrations are never edited; changes go in a new one.

1. `add_judging_tags_column`: adds `questions.judging_tags` and fills it for existing questions with automatic detection. Applied to the real database on 2026-12-23 with no row counts changed.
2. `restore_bank_superscripts`: restores lost exponents (below) in bank questions already in the database. Applied 2026-12-23; row counts and a hash of every example and test case were unchanged.
3. `add_attempt_tables`: adds `attempts`, `runs`, and `settings` for the timer and history.

## Timer and attempt history

`backend/attempts.py`, tables `attempts`, `runs`, `settings` (migration 3).

- **An attempt** starts on the first keystroke in the editor, can be paused, and ends when every test passes (solved) or the user resets the timer (unsolved). Code the app puts in the editor (Reset to starter, restoring from History) never starts it. After a solved attempt, typing doesn't start a new one; the timer shows the solve time and a "New attempt" button.
- **Times** are Unix timestamps. Elapsed = (now, or when paused) - started - total paused time. The timer survives reloads because it's stored in the database; the UI ticks locally from the elapsed time it was given.
- **Runs**: every Run tests click is saved with the code, passed/total, and the timer value. Runs with no attempt in progress (e.g. running restored code without editing) are saved with no attempt and shown as "Runs outside an attempt".
- **Modes** (Settings): stopwatch counts up; interview counts down 15 / 30 / 45 minutes for Easy / Medium / Hard and then shows overtime in red. The mode is stored on each attempt when it starts, so changing it only affects new attempts.
- **History tab**: attempts newest first with their runs; clicking a run shows its code read-only with "Restore this code" (behind a confirmation).
- Endpoints: `GET /api/questions/{slug}/attempt`, `POST .../attempt/start|pause|resume|reset`, `GET .../history`, `GET|PUT /api/settings`.
- Tested against a sandbox backend (`docker compose run -p 8101:8000 -e DB_PATH=/tmp/copy.db backend ...` on a copy of the database), so the real data wasn't touched.

## Lost exponents

The scraper dropped superscripts: `10^4` became `104`, `2^31` became `231`. `backend/superscripts.py` restores them in bank questions on import (and migration 2 fixed existing rows); uploaded questions are left as written. Stored as `10^4`, which the LLM reads too, and shown as a real superscript in the Description tab.

A survey of all 9,264 constraints in the Python bank decided where it's safe:

| Where | What looks like a lost exponent | Real numbers mixed in | Done |
| --- | --- | --- | --- |
| Constraints | 3,023 powers of 10 (`10` + one digit), 112 of 2 (`231`, `263`) | None found for these. `216` is real in Pyramid Transition (6^3) | Convert these; leave `216` |
| Descriptions | 143 `109 + 7` modulo phrases, ~20 others | Yes ("For example, 101 and 1100 are deci-binary") | Only the modulo phrase |
| Example text | 111 matches | Mostly real input values | Never changed (examples become tests) |

The conversion restores exactly 3,135 exponents in 2,873 constraints and 143 descriptions, matching the survey. Trade-off: a real constraint value from 101 to 109 would be converted wrongly (none found), and Flood Fill-style `< 216` meaning 2^16 stays as 216.

## Brute force and generated tests

The bank has no reference solutions, so expected outputs for generated tests come from a brute-force solution: slow but obviously correct.

**Flow for one question** (`backend/brute_force.py`):

1. The LLM writes a brute force from the description, examples, constraints, and starter code.
2. It is checked against the example tests. On failure, the model is shown the failing input, expected output, and what it got, and tries again: up to 3 attempts.
3. The LLM writes 10 small inputs (JSON). Inputs in the wrong shape, duplicates, and copies of examples are dropped.
4. The brute force runs on each input; its output becomes the expected value. Inputs it crashes or times out on are dropped.
5. The brute force and generated tests are saved (`brute_forces`, `test_cases` with `source = 'generated'`).

Questions with no parsed examples get one attempt, saved as `verified = false`.

**Jobs** (`backend/jobs.py`): generation runs in a SQLite `jobs` table worked by one background thread, one job at a time (the model runs on one GPU, so parallel jobs only slow each other down). Jobs left `running` by a shutdown go back to `queued` on startup. Opening a question uses priority 1; uploads and generate-all use priority 0, so an opened question jumps the queue.

**Endpoints:**

- `POST /api/questions/{slug}/brute-force/generate`: the UI calls this when a question is opened. Queues generation if there is no brute force yet. It's a POST, not part of `GET /api/questions/{slug}`, because GETs shouldn't change data (browsers and tools may send them on their own, e.g. prefetching).
- `GET /api/questions/{slug}/brute-force`: the brute force and its latest job.
- `PUT /api/questions/{slug}/brute-force` with `{"code", "confirm_changes"}`: save an edited brute force. Rejected (400, with per-test results) if it fails any example, and rejected (409) while a job is running for that question. Existing generated inputs are kept and their expected outputs recomputed with the new code. If any expected output would change (or the new code errors on an input), it is refused with 409 and a `changes` list (input, old and new expected value, or the error) unless `confirm_changes` is true. Examples are often too few to catch a wrong edit: Climbing Stairs' two examples are passed by `return n`, which would have silently rewritten all 8 generated tests. The UI shows the changed tests, each with before and after, and lets the user save anyway or cancel.
- `DELETE /api/test-cases/{id}`: delete a generated test. Example tests can't be deleted.
- `POST /api/brute-forces/generate-all`: queue every question without a brute force. Not run by default; the whole bank takes ~10.5 hours.
- `POST /api/jobs/cancel-queued`: stop a generate-all run; the running job finishes.
- `GET /api/jobs`: counts by status and the job currently running.
- Uploading a question queues its brute force automatically.

**Measured** (17 questions, Llama 3.2 3B at ~33 tokens/s): ~14s per question on average, 24s worst. 15/17 verified (13 on the first attempt). 8.9/10 inputs usable on average, but design problems are much worse (LRU Cache, Min Stack: 0-1 usable) because the model gives methods the wrong number of arguments. Adding an explicit rule about argument counts to the prompt didn't help.

**Input prompt fix (2026-12-23).** The old prompt asked for "duplicates" as an edge case, which contradicted problems whose values must be unique. The prompt now restates the constraints with "every input must satisfy ALL of these", and tells the model to respect uniqueness, minimum sizes, and guarantees in the description. Measured on Two Sum, Permutations, and Subsets (3 rounds of 10 inputs each, real model): rule-breaking inputs went from 36% to 18%; duplicates where values must be unique went from 30% to 1%; Two Sum inputs with fewer than 2 numbers went from 5 to 0. Two Sum's "exactly one answer" guarantee is still broken in about half of its inputs; the model doesn't reason about it reliably.

**Known problem:** "usable" only means the brute force didn't crash. Inputs that break the problem's guarantees still produce an expected value. In a Two Sum run, 4 of 7 generated tests were bad: 3 had no valid answer, and 1 had two valid answers. For now these are deleted by hand.

## UI

React + TypeScript + Vite, in `frontend/`. Built in a Node stage of `backend/Dockerfile` (via Compose `additional_contexts`) and served by FastAPI, so the app is still one container. Any non-API path returns `index.html` so URLs like `/questions/two-sum` work on refresh.

- **Offline Monaco.** `@monaco-editor/react` loads Monaco from a CDN by default. `frontend/src/monaco.ts` bundles the editor core and Python highlighting instead. Checked by loading the production build in headless Chrome with every non-localhost address blocked: the editor and images still render.
- **Screens.** Question list (search, difficulty and topic filters, solved/attempted markers, Settings, Upload) and a workspace (Description / Brute force / Tests tabs on the left; editor, Test results and Complexity panels on the right).
- **Drafts and progress** are stored in SQLite (`drafts`, `progress`), not browser localStorage, so they survive clearing the browser and will carry over to a desktop wrapper like Tauri, which would talk to the same backend. Drafts autosave 1s after typing stops. A question becomes `solved` when every test passes and stays solved.
- **Brute force on open.** The workspace calls `POST .../brute-force/generate` when opened and polls every 2s while the job is queued or running, then reloads the question to show the new generated tests.
- **Complexity analysis** has a UI panel that calls `POST /api/questions/{slug}/complexity`. The backend endpoint isn't built yet, so the panel says it isn't available.
- **Upload** accepts JSON files dropped anywhere on the list page or picked with the Upload button. Each file is sent separately for now and gets its own result (added + skipped examples, or validation errors).

## Example images

1,271 images referenced by the bank's examples are downloaded and converted in a Docker build stage (`backend/scripts/package_images.py`), not committed to git, so the repo stays small and LeetCode's images aren't redistributed. Docker caches the stage, so later builds don't download again.

| Approach | Size |
| --- | --- |
| Originals | 45.2 MB |
| Removing duplicate files (only 4) | 45.1 MB |
| PNG → lossless WebP, JPEG → WebP q80, GIF → animated WebP (used) | ~15 MB |
| Everything lossy WebP | ~11 MB |

PNGs are diagrams, so they stay pixel-exact; JPEGs were already lossy. Downloads retry 4 times; images that still fail are skipped instead of failing the build. 1,269 of 1,271 are packaged; the other two URLs aren't images (an error page and a draw.io file). The slim Python image doesn't know `.webp`, so `main.py` registers the MIME type.

## Tests

`backend/tests/`, run with `docker compose --profile test run --rm --build tests`. The `tests` Compose service uses a `test` stage of the backend Dockerfile that adds pytest, so pytest isn't in the app image. It joins the `sandbox` network so it can reach the runner. 48 tests, ~7s.

- **Unit tests** for upload validation, example parsing, result comparison, the harness (run directly as a subprocess, no Docker), and brute force generation.
- **Mocked LLM.** Each brute force test scripts the model's replies for one behaviour: pass first try, fail then pass (and the failure is fed back to the model), fail three times, no examples, non-JSON inputs, and filtering of bad inputs. The judge is mocked too. Model quality isn't tested here; that's for an evaluation run.
- **Sandbox tests** hit the real runner: infinite loop, 1GB allocation, network access, writing app files, fork bomb, plus Two Sum (correct and wrong), LRU Cache, and a timeout. They skip if the runner isn't reachable.
- Checked that tests can fail: removing the non-breaking-space fix or the retry loop makes exactly the matching tests fail.
- Frontend: `npm run check` (TypeScript + oxlint). No UI tests or CI yet.

## Question support (v1)

- Python only.
- `class Solution` method problems and class-design problems (e.g. LRU Cache, which use an operations list plus an arguments list).
- Linked list and binary tree inputs/outputs (LeetCode array format), and "any order" comparison.
- Problems that don't fit are flagged "examples only."
