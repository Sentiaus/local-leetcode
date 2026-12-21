# local-leetcode

An offline LeetCode-style practice app. Write Python solutions, run them against test cases in a sandboxed runner, and get complexity analysis from a local Llama model served by Docker Model Runner.

## Requirements

- Docker Desktop with Model Runner enabled
- Docker Compose 2.38+

## Run

```sh
docker compose up --build
```

The app is served at http://localhost:8000.

## Tests

Backend unit tests and sandbox tests (the sandbox tests run hostile code and a few sample questions against the real runner container):

```sh
docker compose --profile test run --rm --build tests
```

The LLM is mocked in tests, so no model is needed. Sandbox tests skip themselves if the runner can't be reached.

Frontend type checking and linting:

```sh
cd frontend && npm run check
```
