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
