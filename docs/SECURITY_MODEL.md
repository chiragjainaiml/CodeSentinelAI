# Initial Security Model

1. Treat every repository, filename, source file and test configuration as untrusted input.
2. Ingestion reads archive contents only; it does not execute repository code.
3. Archive download, file count, individual file size and total extracted size are bounded.
4. ZIP paths are checked before writing files.
5. Static analysis is heuristic and can produce false positives and false negatives.
6. Patch generation is proposal-only; no source changes are applied automatically.
7. External repository tests are blocked until an isolated sandbox exists.
8. A future sandbox must use non-root execution, read-only base images, CPU/memory/PID/time limits, no host mounts, restricted networking, disposable containers and explicit allowlisted commands. Docker by itself is not a complete security boundary.