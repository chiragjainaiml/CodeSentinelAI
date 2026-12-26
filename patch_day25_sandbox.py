from pathlib import Path

path = Path("app/services/docker_sandbox.py")
source = path.read_text(encoding="utf-8")

old_tmpfs = '"--tmpfs", "/tmp:rw,nosuid,size=128m",'
new_tmpfs = '"--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=128m,mode=1777",'

old_copy = 'mkdir -p /tmp/work && cp -a /src/. /tmp/work/ && python -m pytest -q -p no:cacheprovider'
new_copy = 'mkdir -p /tmp/work && cp -R /src/. /tmp/work/ && python -m pytest -q -p no:cacheprovider'

if old_tmpfs not in source:
    raise SystemExit("Could not find expected tmpfs configuration. No patch applied.")

if old_copy not in source:
    raise SystemExit("Could not find expected copy command. No patch applied.")

source = source.replace(old_tmpfs, new_tmpfs, 1)
source = source.replace(old_copy, new_copy, 1)
path.write_text(source, encoding="utf-8")

print("PATCH PASS: tmpfs permissions updated to mode=1777")
print("PATCH PASS: cp -a replaced with cp -R")
