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
- Examples are not converted into test cases automatically (for now).

## Test generation (decided, not built)

The bank has no expected outputs or reference solutions. Plan: the LLM writes a brute-force solution, which the user can view and edit, and that brute force produces expected outputs for generated inputs.

## Question support (v1)

- Python only.
- `class Solution` method problems and class-design problems (e.g. LRU Cache, which use an operations list plus an arguments list).
- Linked list and binary tree inputs/outputs (LeetCode array format), and "any order" comparison.
- Problems that don't fit are flagged "examples only."
