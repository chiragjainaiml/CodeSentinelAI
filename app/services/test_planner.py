from pathlib import Path


def build_test_plan(repository_path: str | Path) -> dict:
    root = Path(repository_path).expanduser().resolve()
    if not root.is_dir():
        raise ValueError("Repository path must be an existing directory.")

    commands = []
    if list(root.glob("pytest.ini")) or list(root.glob("pyproject.toml")) or list(root.glob("tests")):
        if list(root.rglob("*.py")):
            commands.append({
                "language": "Python",
                "command": ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                "requires_image": "codesentinel-python-runner:latest",
            })
    if (root / "package.json").is_file():
        commands.append({
            "language": "JavaScript/TypeScript",
            "command": ["npm", "test", "--", "--runInBand"],
            "requires_image": "codesentinel-node-runner:latest",
        })
    if (root / "pom.xml").is_file():
        commands.append({
            "language": "Java",
            "command": ["mvn", "test", "-B", "-o"],
            "requires_image": "codesentinel-java-runner:latest",
        })
    if (root / "Cargo.toml").is_file():
        commands.append({
            "language": "Rust",
            "command": ["cargo", "test", "--offline"],
            "requires_image": "codesentinel-rust-runner:latest",
        })

    return {
        "repository": root.name,
        "test_commands": commands,
        "execution_status": "planned_not_executed",
        "note": "Commands are suggestions. Execution requires a configured isolated runner image.",
    }
