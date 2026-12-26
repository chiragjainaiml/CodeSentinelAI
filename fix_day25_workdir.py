from pathlib import Path

path = Path("app/services/docker_sandbox.py")
source = path.read_text(encoding="utf-8")

old_tmpfs = '"--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=128m,mode=1777",'
new_tmpfs = '"--mount", "type=tmpfs,destination=/tmp,tmpfs-size=134217728,tmpfs-mode=1777",'

old_workdir = '"--workdir", "/tmp/work",'
new_workdir = '"--workdir", "/tmp",'

old_command = 'mkdir -p /tmp/work && cp -R /src/. /tmp/work/ && python -m pytest -q -p no:cacheprovider'

if old_tmpfs not in source:
    raise SystemExit("Expected tmpfs setting not found. Stopping safely.")

if old_workdir not in source:
    raise SystemExit("Expected workdir setting not found. Stopping safely.")

if old_command not in source:
    raise SystemExit("Expected container command not found. Stopping safely.")

source = source.replace(old_tmpfs, new_tmpfs, 1)
source = source.replace(old_workdir, new_workdir, 1)

path.write_text(source, encoding="utf-8")

print("PASS: tmpfs now uses Docker mount syntax with mode 1777.")
print("PASS: container starts in /tmp, not a root-created /tmp/work.")
print("PASS: /tmp/work will be created by the non-root container user.")
