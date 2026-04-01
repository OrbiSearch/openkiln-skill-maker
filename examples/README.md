# Examples

## orbisearch/

A real skill from the OpenKiln directory. Provides an email verification
transform via the OrbiSearch API. Demonstrates:

- Transform capability (not a source or sink)
- API-dependent skill with config requirements
- Detailed schema mapping API response fields to SQLite columns
- Comprehensive SKILL.md with input/output field documentation

## minimal/

The bare minimum valid skill package. Three files:

- `__init__.py` with `__version__`
- `SKILL.md` with title and Provides section
- `schema/001_initial.sql` with one table

Use this as a starting point if you're building a data-only skill
with no API and no CLI.
