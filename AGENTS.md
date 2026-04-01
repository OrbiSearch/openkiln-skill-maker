# Building an OpenKiln Skill — Agent Instructions

You are building a skill for OpenKiln, an open-source data workflow CLI.
Follow these instructions step by step. Do not skip steps.

Read `SKILL-SPEC.md` in this repo first — it is the canonical specification.
This document tells you HOW to build. The spec tells you WHAT to build.

---

## Before You Start

### Understand the Architecture

OpenKiln has a plugin system called "skills". Each skill:

- Lives in `openkiln/skills/<name>/` inside the [OpenKiln CLI repo](https://github.com/OrbiSearch/openkiln)
- Gets its own SQLite database at `~/.openkiln/skills/<name>.db`
- Optionally provides CLI commands (e.g. `openkiln <name> campaigns`)
- Can be a Source (reads data), Transform (processes data), or Sink (writes data) in workflows
- Is installed via `openkiln skill install <name>`

### Study the Reference

The `examples/orbisearch/` directory in this repo contains a complete,
annotated skill implementation. Read every file before building your own.

### Gather API Context

Before writing any code, you need comprehensive API documentation:

1. **Check for an OpenAPI spec** — look for `openapi.json`, `swagger.json`,
   or similar at the API's domain. Try `/openapi.json`, `/docs`, `/swagger.json`.

2. **Check for LLM-friendly docs** — try `<docs-domain>/llms.txt` or
   `<docs-domain>/llms-full.txt` (Mintlify convention).

3. **Look for official SDKs** — check GitHub for official Python/JS libraries.
   These are often more accurate than docs.

4. **Look for community CLI tools** — search GitHub for `<service>-cli` or
   `<service>-mcp-server`. These enumerate all endpoints.

5. **Read the API reference** — understand authentication, rate limits, error
   format, pagination pattern, and the complete endpoint inventory.

You need to know EVERY endpoint you plan to expose. Do not start coding
until you have a complete list of methods, their paths, parameters, and
response shapes.

---

## Build Steps

Execute these in order. Verify each step before moving to the next.
Commit after each verified step.

### Step 1: Skill Skeleton

Create the minimum files for `openkiln skill install <name>` to work.

**Create these files:**

1. `openkiln/skills/<name>/__init__.py`
   - Export `__version__ = "0.1.0"`
   - Define field mapping constant: `CONTACT_TO_<APINAME>` (if the skill pushes contacts)
   - Define `SUPPORTED_TYPES`, `DEDUP_KEYS` (if applicable)
   - See SKILL-SPEC.md section 4

2. `openkiln/skills/<name>/SKILL.md`
   - Start with a basic version — you'll update it as you add commands
   - Must include: title, Provides table, Required config section
   - See SKILL-SPEC.md section 3

3. `openkiln/skills/<name>/skill.toml`
   - Fill in all required fields
   - See SKILL-SPEC.md section 2

4. `openkiln/skills/<name>/schema/001_initial.sql`
   - Design tables for data the skill needs to track locally
   - Think about: what data do we cache from the API? What state do we track?
   - Common tables: campaigns, campaign_stats, lead_pushes, sequences
   - See SKILL-SPEC.md section 5

**Verify:**
```bash
# skill appears in list
openkiln skill list

# skill installs successfully
openkiln skill install <name>

# database was created
ls ~/.openkiln/skills/<name>.db

# tests still pass
make test
```

**Commit** with message: `feat: add <name> skill skeleton`

---

### Step 2: API Client

Create `openkiln/skills/<name>/api.py`.

**Requirements:**
- One class: `<Service>Client`
- One error class: `<Service>Error`
- One factory function: `get_client()` that resolves API key from env/config
- Methods for every API endpoint you plan to expose via CLI
- Rate limiting (if API has limits)
- Retry with backoff for 429 and 5xx
- Parse error responses for human-readable messages
- See SKILL-SPEC.md section 6

**Important:** Only create methods you will expose as CLI commands.
No unused methods.

**Verify:**
```python
from openkiln.skills.<name>.api import <Service>Client, get_client
client = <Service>Client("test-key")
print("Client created")
```

**Commit** with message: `feat: add <name> API client`

---

### Step 3: CLI Commands

Create `openkiln/skills/<name>/cli.py`.

**Build commands in this order:**

1. **Read-only commands first** — list, get, stats. These are safe and let you
   verify the API client works against real data.

2. **Sync command** — pulls API data into the local database. Requires queries.py.

3. **Write commands** — create, update, delete. Add confirmation prompts.

4. **Push/sink commands** — push contacts from another skill to this service.
   Use the db attach layer (`db.connection(attach_skills=[skill])`), NOT
   Python imports from other skills.

5. **Lead management commands** — individual lead operations.

**Create `openkiln/skills/<name>/queries.py`** alongside the CLI for any
command that reads/writes the local database.

**Conventions (from SKILL-SPEC.md section 7):**
- All commands support `--json`
- Write commands default to `--dry-run`, require `--apply`
- Destructive commands require `--yes` confirmation
- Use Rich tables for human output
- Handle API errors consistently

**Verify each command** by running it against the real API (with a test
API key). Fix any issues with response parsing — APIs often return
unexpected types (strings instead of ints, nested structures, etc).

**Commit** incrementally — one commit per logical group of commands.

---

### Step 4: Workflow Interfaces (Source/Transform/Sink)

If the skill provides workflow capabilities (declared in skill.toml):

Create `openkiln/skills/<name>/workflow.py`.

Implement the appropriate interface(s) from `openkiln.core`:

- **Source** — subclass `Source`, implement `read(**config) -> Iterator[dict]`
- **Transform** — subclass `Transform`, implement `apply(row) -> dict | None`
- **Sink** — subclass `Sink`, implement `write(rows, **config) -> dict`

Register in skill.toml with `module` and `class` fields:
```toml
[[skill.provides]]
type = "sink"
name = "<name>.push"
module = "openkiln.skills.<name>.workflow"
class = "MySink"
```

See SKILL-SPEC.md section 9 for full examples.

**Verify:**
```python
from openkiln.skills.<name>.workflow import MySink
from openkiln.core import Sink
assert issubclass(MySink, Sink)
```

**Commit** with message: `feat: implement <name> workflow interfaces`

---

### Step 5: Config Registration

If the skill requires an API key:

Edit `openkiln/commands/skill.py` and add a config template entry:

```python
config_templates: dict[str, str] = {
    # ... existing entries ...
    "<name>": (
        "\n[skills.<name>]\n"
        "api_key = \"\"\n"
    ),
}
```

**Verify:** `openkiln skill install <name>` adds the section to config.toml.

**Commit** with message: `feat: add <name> config registration`

---

### Step 6: Tests

Create `tests/test_<name>_skill.py`.

**Required test coverage:**
- Skill discovery and install
- Config section creation (if applicable)
- Schema creates all expected tables
- `__init__.py` exports correct constants
- Field mapping (if applicable)
- Query functions work against real SQLite
- API client construction and missing-key error

See SKILL-SPEC.md section 11.

**Verify:**
```bash
# new tests pass
pytest tests/test_<name>_skill.py -v

# ALL tests still pass
make test
```

**Commit** with message: `test: add <name> skill test suite`

---

### Step 7: Documentation

Update `SKILL.md` to document every command.

**Checklist:**
- Every CLI command has a usage example
- Every flag is documented
- Sequence/file formats are shown with examples
- Field mappings are listed in a table
- Workflow usage example is included

**Verify:** Read SKILL.md and try every example command shown.

**Commit** with message: `docs: complete <name> SKILL.md`

---

### Step 8: Final Validation

Run through this checklist before submitting:

1. **No cross-skill Python imports:**
   ```bash
   grep -r "openkiln.skills\." openkiln/skills/<name>/ openkiln/providers/<name>.py \
     | grep -v "openkiln.skills.<name>"
   # must return nothing
   ```

2. **No unused API methods:**
   Every method in api.py must be called by cli.py or providers/<name>.py.

3. **No silent failures:**
   ```bash
   grep -n "except.*:" openkiln/skills/<name>/ -r
   # review each — none should be bare pass without a warning
   ```

4. **All tests pass:**
   ```bash
   make test
   ```

5. **Validate against spec:**
   ```bash
   python /path/to/openkiln-skill-maker/validate/validate.py openkiln/skills/<name>/
   ```

---

## Common Pitfalls

Things that will bite you if you don't watch for them:

### API Response Quirks

- **String numbers:** Many APIs return `"83"` instead of `83`. Always cast
  numeric fields with `int()` or use a safe helper.

- **Nested data:** Lead/contact lists are often `{"total": N, "data": [...]}`
  not flat arrays. Check the actual response shape.

- **camelCase vs snake_case:** APIs often return camelCase but expect
  snake_case on input (or vice versa). The duplicate/copy pattern is
  especially prone to this — data read from GET doesn't round-trip to POST.

- **CSV endpoints:** Some endpoints return CSV text, not JSON. Don't try to
  parse with `response.json()`.

- **Rate limits:** Respect them. Implement a throttle (e.g. 200ms between
  requests) and handle 429 responses with backoff.

### Database

- **No cross-DB foreign keys:** SQLite can't enforce FK constraints across
  `ATTACH`ed databases. Referential integrity is enforced in application code.

- **Use `ON CONFLICT` for upserts:** Don't SELECT-then-INSERT — use
  `INSERT ... ON CONFLICT(key) DO UPDATE SET ...`.

- **JSON in TEXT columns:** Store as `json.dumps()`, read with `json.loads()`.

### CLI

- **Typer `app` must be at module level:** The framework does
  `getattr(mod, "app", None)` — if `app` is inside a function, it won't
  be found.

- **Don't crash startup:** If your `cli.py` has an import error, it
  silently fails and your commands don't appear. Test that the module
  imports cleanly.

- **`--json` output:** Use `typer.echo(json.dumps(data, indent=2))`,
  not `console.print`. Rich formatting breaks JSON output.

### Cross-Skill Interaction

- **NEVER** `from openkiln.skills.crm import queries`
- **ALWAYS** `db.connection(attach_skills=["crm"])` then raw SQL
- Add `--skill` flag (default `"crm"`) to make it composable
- The skill name in the SQL query is the schema alias:
  `SELECT * FROM {skill}.contacts`

---

## Summary

1. Gather complete API docs
2. Build skeleton (install must work)
3. Build API client (every method will be a CLI command)
4. Build CLI commands (read first, write second, push last)
5. Build provider (workflow sink/source)
6. Register config
7. Write tests
8. Complete documentation
9. Validate and submit
