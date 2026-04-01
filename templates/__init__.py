# openkiln/skills/<name>/
# <Description> — <what this skill connects to>
# API: <url>

__version__ = "0.1.0"

# ── Field Mapping ───────────────────────────────────────────
# Maps contact fields from OpenKiln's schema to the external API's
# field names. Used when pushing contacts to the service.
#
# Left side: OpenKiln contact column names (from any skill with a
#            contacts table — typically CRM)
# Right side: field names the external API expects
#
# Only include fields the API actually accepts.
# Unmapped fields are automatically sent as custom_fields (if the
# API supports them).

CONTACT_TO_<APINAME> = {
    "email": "email",
    "first_name": "first_name",
    "last_name": "last_name",
    "company_name": "company_name",
    # "phone": "phone_number",      # uncomment and map as needed
    # "linkedin_url": "linkedin",
    # "city": "location",
}

# Fields that are internal metadata — never sent to external APIs.
# These are excluded from custom_fields automatically.
INTERNAL_FIELDS = {
    "record_id", "company_record_id", "created_at", "updated_at",
    "last_contacted_at", "lead_score", "segment", "tags",
}

# Supported record types for this skill
SUPPORTED_TYPES = ["contact"]

# Natural dedup key per record type
DEDUP_KEYS = {"contact": "email"}
