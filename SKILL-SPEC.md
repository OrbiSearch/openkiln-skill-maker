# OpenKiln Skill Specification v1

This document is the canonical specification for OpenKiln skills. Every skill
in the directory must conform to this spec. The validation CLI checks against it.

---

## 1. File Structure

A skill is a Python package directory under `openkiln/skills/<name>/`:

```
openkiln/skills/<name>/
├── skill.toml              # REQUIRED — manifest (machine-readable metadata)
├── SKILL.md                # REQUIRED — documentation (human-readable)
├── __init__.py             # REQUIRED — version and constants
├── schema/
│   ├── 001_initial.sql     # REQUIRED — at least one migration
│   ├── 002_*.sql           # optional — additional migrations
│   └── ...
├── api.py                  # optional — API client (for skills with external APIs)
├── cli.py                  # optional — CLI commands (Typer app)
└── queries.py              # optional — database query functions
```

**Naming:** The directory name IS the skill name. It must be a valid Python
identifier: lowercase, no hyphens, underscores allowed. Examples: `crm`,
`smartlead`, `orbisearch`, `google_sheets`.

---

## 2. Manifest: skill.toml

The manifest is the machine-readable contract. It tells the framework and the
validator what this skill provides and requires.

```toml
[skill]
name = "smartlead"
version = "0.1.0"
description = "Campaign management and lead outreach via the Smartlead API."
author = "OrbiSearch"

# What this skill provides to the workflow engine
[[skill.provides]]
type = "sink"                   # source, transform, or sink
name = "smartlead.push"
description = "Push contacts to a Smartlead campaign"

# Other skills this skill depends on (for workflow composition, not Python imports)
# This is informational — skills must NEVER import other skills' Python code
[skill.requires]
skills = []                     # e.g. ["crm"] if workflows typically chain from CRM

# External configuration required
[[skill.config]]
key = "SMARTLEAD_API_KEY"
env_var = "SMARTLEAD_API_KEY"
config_path = "skills.smartlead.api_key"
required = true

# Record types this skill handles (if any)
[[skill.record_types]]
name = "contact"
dedup_key = "email"
```

### Manifest Rules

- `name` must match the directory name exactly
- `version` follows semver (MAJOR.MINOR.PATCH)
- `provides` declares workflow capabilities — must be accurate
- `requires.skills` is for documentation/validation only — skills must
  NEVER import other skills' Python modules
- `config` entries map to environment variables and config.toml paths
- `record_types` declares what types this skill handles for import/dedup

---

## 3. Documentation: SKILL.md

SKILL.md serves two purposes:

1. **Discovery marker** — a directory is only a recognized skill if SKILL.md exists
2. **User documentation** — printed by `openkiln skill info <name>`

### Required Sections

```markdown
# <Skill Name>

One-line description.

## Provides

| Type   | Name           | Description              |
|--------|----------------|--------------------------|
| sink   | skillname.push | What this does            |

## Required config

How to set up API keys / credentials.

## Example workflow usage

```yaml
sinks:
  - skill: skillname
    action: push
```
```

### Guidelines

- Document every CLI command with usage examples
- Show the exact command the user would type
- Include all flags and options
- Group commands logically (read, write, manage)
- Every command documented in SKILL.md must exist in cli.py
- Every command in cli.py must be documented in SKILL.md

---

## 4. Python Module: \_\_init\_\_.py

Exports version and skill constants. Minimal — no heavy imports.

```python
# openkiln/skills/<name>/
# <Description>

__version__ = "0.1.0"
```

### Optional Exports

If the skill handles record imports or pushes contacts:

```python
# Contact field -> API field mapping
CONTACT_TO_APINAME = {
    "email": "email",
    "first_name": "first_name",
    # ... maps OpenKiln contact fields to the external API's field names
}

# Fields that are internal metadata — never sent to external APIs
INTERNAL_FIELDS = {
    "record_id", "company_record_id", "created_at", "updated_at",
    "last_contacted_at", "lead_score", "segment", "tags",
}

# Supported record types
SUPPORTED_TYPES = ["contact"]

# Natural dedup key per record type
DEDUP_KEYS = {"contact": "email"}
```

### Rules

- `__version__` is REQUIRED — the framework reads it on install/update
- All other exports are optional
- No heavy imports at module level (no API clients, no DB connections)
- No imports from other skills

---

## 5. Schema: schema/*.sql

Numbered SQL migration files that create and evolve the skill's database.

### Naming Convention

```
001_initial.sql       # first migration — creates all initial tables
002_add_touches.sql   # subsequent migrations — one per schema change
003_engagement.sql
```

Files are sorted lexicographically and applied in order.

### Migration Rules

- Use `CREATE TABLE IF NOT EXISTS` for safety
- Use `CREATE INDEX IF NOT EXISTS` for all indexes
- All tables are in the skill's own database (e.g. `smartlead.db`)
- Reference `records.id` from core.db via `record_id INTEGER NOT NULL`
  but do NOT declare foreign key constraints (SQLite cannot enforce
  FK constraints across attached databases)
- Include a header comment describing the table's purpose and key fields
- Include `created_at` / `synced_at` timestamps where appropriate

### Table Naming

Tables belong to the skill. Name them for what they contain:
- `campaigns`, `campaign_stats` (not `smartlead_campaigns`)
- `verification_results`, `bulk_jobs` (not `orbisearch_results`)
- `contacts`, `companies` (only if this skill owns contact data)

### Column Types

SQLite types only: `TEXT`, `INTEGER`, `REAL`. Store:
- Booleans as `INTEGER` (0/1)
- Dates as `TEXT` in ISO format (`datetime('now')`)
- JSON as `TEXT` (parse in application code)
- Enums as `TEXT` (validate in application code)

---

## 6. API Client: api.py

Wraps an external API. Only needed for skills that connect to external services.

### Structure

```python
"""
<Service> API client.
API docs: <url>
"""
from __future__ import annotations
import os
import time
from typing import Any
import httpx
from openkiln import config

BASE_URL = "https://api.example.com/v1"
REQUEST_TIMEOUT = 30.0
MAX_RETRIES = 3

class <Service>Error(Exception):
    """Base error for API failures."""
    def __init__(self, message: str, status_code: int | None = None) -> None:
        self.status_code = status_code
        super().__init__(message)

class <Service>Client:
    """API client. All methods return parsed JSON."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        # ... HTTP layer with retry, rate limiting, error parsing

    # one method per API endpoint used by CLI commands
    def list_things(self) -> list[dict]: ...
    def get_thing(self, thing_id: int) -> dict: ...

def _resolve_api_key() -> str:
    """Resolve API key from env var or config."""
    key = os.environ.get("<SERVICE>_API_KEY")
    if key:
        return key
    cfg = config.get()
    key = cfg.skill_config("<name>").get("api_key", "")
    if key:
        return key
    raise <Service>Error("No API key configured. ...")

def get_client() -> <Service>Client:
    """Returns a client using the configured API key."""
    return <Service>Client(_resolve_api_key())
```

### Rules

- Use `httpx` for HTTP requests (project dependency)
- Implement rate limiting if the API has limits
- Implement retry with backoff for 429 and 5xx responses
- Parse error responses — extract human-readable messages, truncate HTML
- Every public method must have a corresponding CLI command (no unused methods)
- Factory function `get_client()` resolves API key from env var or config
- Env var takes precedence over config file
- Env var naming: `<UPPERCASE_NAME>_API_KEY`
- Config path: `[skills.<name>] api_key = ""`

---

## 7. CLI: cli.py

Typer app that gets auto-mounted as `openkiln <skillname> ...`.

### Structure

```python
from __future__ import annotations
import json
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich import print as rprint

from openkiln.skills.<name>.api import get_client, <Service>Error

app = typer.Typer(
    name="<name>",
    help="<Skill name> — short description.",
    no_args_is_help=True,
)

console = Console()
```

### Auto-Mounting

The framework discovers and mounts the CLI automatically:

1. On startup, it reads `installed_skills` from core.db
2. For each installed skill, it tries `importlib.import_module("openkiln.skills.<name>.cli")`
3. If the module has an `app` attribute that's a Typer instance, it mounts it

**The `app` variable MUST be a `typer.Typer` instance at module level.**

### Command Conventions

- All commands support `--json` flag for machine-readable output
- Destructive commands require `--yes` / `-y` to skip confirmation
- Write operations default to dry run, require `--apply` to execute
- Use Rich tables for human output, `json.dumps` for JSON output
- Handle API errors with a consistent `_handle_api_error` helper
- Use `typer.Exit(code=1)` for errors, not `sys.exit`

### API Response Handling

External APIs may return unexpected types. Always defend:

```python
# API may return strings or ints for numeric fields
def _int(val: object) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0

# API may nest data in different structures
if isinstance(data, dict):
    entries = data.get("data", [])
elif isinstance(data, list):
    entries = data
```

### Interacting with Other Skills

Skills must NEVER import other skills' Python modules. To read data
from another skill's database, use the db attach layer:

```python
from openkiln import db

# Read contacts from any skill that has a contacts table
with db.connection(attach_skills=[skill_name]) as conn:
    rows = conn.execute(f"SELECT * FROM {skill_name}.contacts WHERE ...").fetchall()

# Write touches to another skill's database
with db.transaction(attach_skills=[skill_name]) as conn:
    conn.execute(f"INSERT INTO {skill_name}.touches (...) VALUES (...)")
```

Add a `--skill` option (default "crm") when commands read from or write
to another skill's tables. This keeps the skill composable.

---

## 8. Database Queries: queries.py

Encapsulates all SQL access to the skill's own database.

### Structure

```python
from __future__ import annotations
import sqlite3
from openkiln import config

def _connection() -> sqlite3.Connection:
    """Opens a connection to <name>.db."""
    db_path = config.get().skill_db_path("<name>")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn
```

### Rules

- Every function opens and closes its own connection
- Use `conn.row_factory = sqlite3.Row` for column-name access
- Use `try/finally` to ensure connections are closed
- Use `ON CONFLICT ... DO UPDATE` for upserts
- Store JSON as TEXT, parse on read with `json.loads`

---

## 9. Provider: providers/<name>.py

Optional — implements the workflow Sink/Source/Transform interface.
Located in `openkiln/providers/<name>.py` (not inside the skill directory).

Only needed when the skill provides workflow capabilities (declared in
`skill.toml` under `[[skill.provides]]`).

```python
from openkiln.skills.<name>.api import get_client
from openkiln.skills.<name> import queries

def push(rows: list[dict], *, campaign_id: int, **kwargs) -> dict:
    """Sink: push rows to the external service."""
    # batch, dedup, push, record locally
    return {"pushed": N, "skipped": M}
```

### Rules

- Reuse the same logic as CLI commands (don't duplicate)
- Import from the skill's own modules only — never from other skills
- Accept `**kwargs` for forward compatibility

---

## 10. Config Registration

Skills that require external API keys must register a config template
in `openkiln/commands/skill.py`:

```python
config_templates: dict[str, str] = {
    "<name>": (
        "\n[skills.<name>]\n"
        "api_key = \"\"\n"
    ),
}
```

This is appended to `~/.openkiln/config.toml` on `openkiln skill install <name>`.

---

## 11. Testing

Every skill must include tests that cover:

1. **Install lifecycle** — `openkiln skill install <name>` succeeds,
   creates the database, registers in installed_skills
2. **Schema** — all expected tables exist after install
3. **Constants** — `__init__.py` exports are correct
4. **Field mapping** — contact-to-API field mapping produces correct output
5. **Queries** — upsert, dedup, and read functions work against real SQLite

Tests go in `tests/test_<name>_skill.py` in the OpenKiln CLI repo.

### Test Pattern

```python
from typer.testing import CliRunner
from openkiln.cli import app
from openkiln import db

runner = CliRunner()

def test_skill_install(openkiln_home):
    runner.invoke(app, ["init"])
    result = runner.invoke(app, ["skill", "install", "<name>"])
    assert result.exit_code == 0
    assert (openkiln_home / "skills" / "<name>.db").exists()
```

Use the `openkiln_home` fixture (from `conftest.py`) to redirect all
paths to a temp directory — tests never touch `~/.openkiln/`.

---

## 12. Absolute Rules

These rules are non-negotiable for directory acceptance:

1. **No cross-skill Python imports.** Skills interact through the db attach
   layer only. `from openkiln.skills.other_skill import ...` is forbidden.

2. **No unused code.** Every API method must have a CLI command. Every CLI
   command must be documented in SKILL.md. No orphaned functions.

3. **No silent failures.** Caught errors must surface a warning or clear
   error message. Bare `except: pass` is forbidden.

4. **No hardcoded credentials.** API keys come from env vars or config.toml.
   Never committed to code.

5. **Dry-run by default.** Any command that writes to external services must
   default to dry-run mode and require `--apply` to execute.

6. **Confirmation for destructive operations.** Delete, stop, and other
   irreversible operations must prompt for confirmation (skippable with `--yes`).

7. **No external dependencies beyond the framework.** Skills use `httpx`,
   `typer`, `rich`, and standard library only. If a skill needs additional
   packages, it must be discussed and approved.

8. **SKILL.md must be complete and accurate.** Every command, every flag,
   every example must be correct and tested.

---

## 13. Checklist

Before submitting a skill:

- [ ] `skill.toml` is valid and matches directory name
- [ ] `SKILL.md` documents every command
- [ ] `__init__.py` exports `__version__`
- [ ] `schema/001_initial.sql` creates all tables with `IF NOT EXISTS`
- [ ] Every API client method has a CLI command
- [ ] Every CLI command is documented in SKILL.md
- [ ] No imports from other skills
- [ ] No unused code
- [ ] No silent error handling
- [ ] Destructive commands require confirmation
- [ ] Write commands default to dry-run
- [ ] All commands support `--json`
- [ ] Tests cover install, schema, constants, field mapping, queries
- [ ] `openkiln-skill-maker validate ./` passes
- [ ] All existing tests still pass (`make test`)
