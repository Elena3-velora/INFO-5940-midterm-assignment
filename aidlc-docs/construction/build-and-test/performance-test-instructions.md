# Performance Test Instructions

## Purpose and scope
Storywell runs on one laptop for one user, bound to `127.0.0.1`, with one worker process and no
database. Load, stress, throughput and scaling tests **do not apply**:
- There are no concurrent users to load-test.
- A second worker is forbidden by design (sessions live in one process's memory, NFR-201,
  tech-env §4).
- The rate of requests is set by a person clicking, not by traffic.

What does apply is **how long one user waits for each LLM step**, because those calls take seconds.

## Performance requirements

| ID | Requirement | How it is checked |
|---|---|---|
| NFR-404 | Each LLM-backed request completes or fails within 120 s; the client waits up to 150 s | Server-side deadline tested with the fake client (unit tests); real durations measured below |
| NFR-405 | One LLM call per user action (no hidden second call) | Unit tests count calls on `FakeLLMClient` |
| Vision §4 | Upload to export in about 10 minutes | Not measured with a stopwatch; see the summary's "not tested" list |

## Run
The real durations come from the opt-in checks, which print milliseconds per call. From the
repository folder, with the key in `backend/.env`:
```bash
cd backend
uv run pytest -m eval -s tests/eval/test_truthfulness_eval.py
cd ..
```
This prints the seconds each of the 8 pairs took for the whole pipeline: parse, requirements,
matching, questions, suggestions, cover letter. The smoke checks
(`uv run pytest -m eval -s -k smoke`) print the time per call for single steps.

## Analyze
Compare each step against the 120 s deadline. A whole pair takes six model calls in a row, so
its time is the sum of those calls, not one request. If a step comes close to the deadline,
setting `LLM_MODEL=claude-sonnet-5-5` is the documented lever (NFR-402).
