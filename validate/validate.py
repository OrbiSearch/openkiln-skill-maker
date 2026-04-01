#!/usr/bin/env python3
"""
OpenKiln Skill Validator

Validates a skill directory against the OpenKiln Skill Specification.
Run: python validate/validate.py /path/to/openkiln/skills/<name>/

Exit code 0 = all checks pass
Exit code 1 = one or more checks failed
"""
from __future__ import annotations

import ast
import json
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

# ── Config ───────────────────────────────────────────────────

SCHEMA_PATH = Path(__file__).parent.parent / "skill.schema.json"

REQUIRED_FILES = ["__init__.py", "SKILL.md", "skill.toml"]
INTERNAL_MODULES = {"openkiln.skills.crm", "openkiln.skills.orbisearch", "openkiln.skills.smartlead"}


# ── Validation Results ───────────────────────────────────────

class Result:
    def __init__(self) -> None:
        self.passed: list[str] = []
        self.failed: list[str] = []
        self.warned: list[str] = []

    def ok(self, msg: str) -> None:
        self.passed.append(msg)

    def fail(self, msg: str) -> None:
        self.failed.append(msg)

    def warn(self, msg: str) -> None:
        self.warned.append(msg)

    def print_summary(self) -> None:
        for msg in self.passed:
            print(f"  \033[32m\u2713\033[0m {msg}")
        for msg in self.warned:
            print(f"  \033[33m\u26a0\033[0m {msg}")
        for msg in self.failed:
            print(f"  \033[31m\u2717\033[0m {msg}")

        total = len(self.passed) + len(self.failed)
        print(f"\n  {len(self.passed)}/{total} checks passed", end="")
        if self.warned:
            print(f", {len(self.warned)} warnings", end="")
        print()

    @property
    def success(self) -> bool:
        return len(self.failed) == 0


# ── Checks ───────────────────────────────────────────────────


def check_required_files(skill_dir: Path, result: Result) -> None:
    """Check all required files exist."""
    for fname in REQUIRED_FILES:
        if (skill_dir / fname).exists():
            result.ok(f"{fname} exists")
        else:
            result.fail(f"{fname} is missing")

    schema_dir = skill_dir / "schema"
    if schema_dir.exists():
        sql_files = sorted(schema_dir.glob("*.sql"))
        if sql_files:
            result.ok(f"schema/ has {len(sql_files)} migration(s)")
        else:
            result.fail("schema/ exists but has no .sql files")
    else:
        result.fail("schema/ directory is missing")


def check_init_py(skill_dir: Path, result: Result) -> None:
    """Check __init__.py exports __version__."""
    init_path = skill_dir / "__init__.py"
    if not init_path.exists():
        return

    content = init_path.read_text()

    if "__version__" in content:
        result.ok("__init__.py exports __version__")
    else:
        result.fail("__init__.py missing __version__")


def check_manifest(skill_dir: Path, result: Result) -> str | None:
    """Validate skill.toml against schema. Returns skill name or None."""
    toml_path = skill_dir / "skill.toml"
    if not toml_path.exists():
        return None

    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib  # type: ignore[no-redef]
        except ImportError:
            result.warn("Cannot validate skill.toml — tomllib/tomli not available")
            return None

    try:
        with open(toml_path, "rb") as f:
            manifest = tomllib.load(f)
    except Exception as e:
        result.fail(f"skill.toml parse error: {e}")
        return None

    skill = manifest.get("skill", {})

    # check required fields
    name = skill.get("name")
    if name:
        result.ok(f"skill.toml name: {name}")
        # check name matches directory
        if name == skill_dir.name:
            result.ok("skill.toml name matches directory")
        else:
            result.fail(
                f"skill.toml name '{name}' does not match "
                f"directory '{skill_dir.name}'"
            )
        # check name format
        if re.match(r"^[a-z][a-z0-9_]*$", name):
            result.ok("skill name format valid")
        else:
            result.fail(
                f"skill name '{name}' must be lowercase with "
                "no hyphens (use underscores)"
            )
    else:
        result.fail("skill.toml missing name")

    if skill.get("version"):
        version = skill["version"]
        if re.match(r"^\d+\.\d+\.\d+$", version):
            result.ok(f"skill.toml version: {version}")
        else:
            result.fail(f"version '{version}' is not valid semver")
    else:
        result.fail("skill.toml missing version")

    if skill.get("description"):
        result.ok("skill.toml has description")
    else:
        result.fail("skill.toml missing description")

    return name


def check_schema_sql(skill_dir: Path, result: Result) -> None:
    """Check SQL migrations parse and execute cleanly."""
    schema_dir = skill_dir / "schema"
    if not schema_dir.exists():
        return

    sql_files = sorted(schema_dir.glob("*.sql"))
    if not sql_files:
        return

    # try applying all migrations to an in-memory db
    try:
        conn = sqlite3.connect(":memory:")
        for sql_file in sql_files:
            sql = sql_file.read_text()
            conn.executescript(sql)

        tables = [
            row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            if row[0] != "sqlite_sequence"
        ]
        conn.close()

        if tables:
            result.ok(f"schema creates tables: {', '.join(tables)}")
        else:
            result.warn("schema migrations created no tables")
    except Exception as e:
        result.fail(f"schema SQL error: {e}")


def check_cli_py(skill_dir: Path, result: Result) -> None:
    """Check cli.py has a Typer app at module level."""
    cli_path = skill_dir / "cli.py"
    if not cli_path.exists():
        result.ok("cli.py not present (optional)")
        return

    content = cli_path.read_text()

    # check for app = typer.Typer(...)
    if "app = typer.Typer(" in content or "app=typer.Typer(" in content:
        result.ok("cli.py defines app = typer.Typer()")
    else:
        result.fail("cli.py missing 'app = typer.Typer(...)' at module level")

    # check --json support
    if '"--json"' in content:
        result.ok("cli.py uses --json flag")
    else:
        result.warn("cli.py has no --json flags — all commands should support JSON output")


def check_no_cross_skill_imports(skill_dir: Path, skill_name: str | None, result: Result) -> None:
    """Check no Python imports from other skills."""
    if skill_name is None:
        return

    own_module = f"openkiln.skills.{skill_name}"

    for py_file in skill_dir.glob("*.py"):
        content = py_file.read_text()
        for line in content.split("\n"):
            line = line.strip()
            if not line.startswith(("import ", "from ")):
                continue
            # check for imports from other skills
            if "openkiln.skills." in line and own_module not in line:
                result.fail(
                    f"{py_file.name}: imports from another skill: {line}"
                )

    # also check providers file
    provider_path = skill_dir.parent.parent / "providers" / f"{skill_name}.py"
    if provider_path.exists():
        content = provider_path.read_text()
        for line in content.split("\n"):
            line = line.strip()
            if not line.startswith(("import ", "from ")):
                continue
            if "openkiln.skills." in line and own_module not in line:
                result.fail(
                    f"providers/{skill_name}.py: imports from another skill: {line}"
                )

    if not result.failed or not any("imports from another skill" in f for f in result.failed):
        result.ok("no cross-skill Python imports")


def check_no_silent_failures(skill_dir: Path, result: Result) -> None:
    """Check for bare except: pass patterns."""
    issues = []
    for py_file in skill_dir.glob("*.py"):
        lines = py_file.read_text().split("\n")
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped == "pass" and i > 1:
                prev = lines[i - 2].strip()
                if prev.startswith("except") and ":" in prev:
                    # check if there's something between except and pass
                    # bare except: pass is bad
                    if prev.endswith(":"):
                        issues.append(f"{py_file.name}:{i}: bare except/pass")

    if issues:
        for issue in issues:
            result.warn(f"possible silent failure: {issue}")
    else:
        result.ok("no bare except/pass patterns")


def check_skill_md(skill_dir: Path, result: Result) -> None:
    """Check SKILL.md has required sections."""
    md_path = skill_dir / "SKILL.md"
    if not md_path.exists():
        return

    content = md_path.read_text()

    if "## Provides" in content or "## provides" in content.lower():
        result.ok("SKILL.md has Provides section")
    else:
        result.fail("SKILL.md missing '## Provides' section")

    # check CLI commands are documented (if cli.py exists)
    cli_path = skill_dir / "cli.py"
    if cli_path.exists():
        cli_content = cli_path.read_text()
        # extract command names from @app.command("name") patterns
        commands = re.findall(r'\.command\("([^"]+)"\)', cli_content)
        undocumented = []
        for cmd in commands:
            # check if command name appears in SKILL.md
            if cmd not in content:
                undocumented.append(cmd)
        if undocumented:
            result.warn(
                f"SKILL.md may be missing docs for: {', '.join(undocumented)}"
            )
        else:
            result.ok("SKILL.md references all CLI commands")


# ── Main ─────────────────────────────────────────────────────


def validate(skill_dir: Path) -> Result:
    """Run all validation checks on a skill directory."""
    result = Result()

    print(f"\nValidating: {skill_dir}\n")

    check_required_files(skill_dir, result)
    check_init_py(skill_dir, result)
    skill_name = check_manifest(skill_dir, result)
    check_schema_sql(skill_dir, result)
    check_cli_py(skill_dir, result)
    check_skill_md(skill_dir, result)
    check_no_cross_skill_imports(skill_dir, skill_name, result)
    check_no_silent_failures(skill_dir, result)

    result.print_summary()
    return result


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python validate.py /path/to/skill/directory/")
        sys.exit(1)

    skill_dir = Path(sys.argv[1]).resolve()
    if not skill_dir.is_dir():
        print(f"Error: {skill_dir} is not a directory")
        sys.exit(1)

    result = validate(skill_dir)
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
