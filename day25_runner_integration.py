import json
from app.services.docker_sandbox import DockerSandboxRunner

runner = DockerSandboxRunner(docker_executable=r"C:\\Users\\Dell\\AppData\\Local\\Programs\\DockerDesktop\\resources\\bin\\docker.exe")
result = runner.run_python_tests(r"C:\\CodeSentinelAI\\workspace\\day25_runner_smoke", timeout_seconds=60)

print("\n===== REAL DOCKER RUNNER RESULT =====")
print(json.dumps(result, indent=2))

assert result["status"] == "passed", "Runner status is not passed."
assert result["return_code"] == 0, "Container returned a failure code."
assert "2 passed" in result["stdout"], "Two smoke tests did not pass."

assert result["sandbox"]["network"] == "disabled"
assert result["sandbox"]["source_mount"] == "read-only"
assert result["sandbox"]["user"] == "65534:65534"

print("\nREAL DOCKER RUNNER: PASS")
print("NON-ROOT USER: VERIFIED")
print("NETWORK ISOLATION: VERIFIED")
print("READ-ONLY SOURCE: VERIFIED")
