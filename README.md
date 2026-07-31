# Mail to SOAR

Automatic ingestion of externally-triaged security alerts from a mailbox (Gmail) to Google SecOps SOAR.

## Components

1. **EmailV2 connector**: polls mailbox for new vendor alert emails
2. **Parse Email action**: extracts FQID, severity, and IoCs from the email body
3. **Resolve Environment action**: maps the FQID to the correct SOAR environment
4. **M2S Email Triage playbook**: updates the case (name, tags, priority), marks the email as processed (label/folder), saves any attachments, writes a triage summary, routes to target environment, and assigns to a role

## Project Structure

```
scripts/
├─ parse_vendor_email.py            Standalone parser (for local testing)
├─ format_playbook_export.py        Format SOAR playbook JSON exports
└─ soar_actions/
  ├─ parse_email_action.py          Custom action: Parse Email
  └─ resolve_environment_action.py  Custom action: Resolve Environment

config/
└─ fqid_env_map.example.json        Sample FQID-to-environment mapping

tests/
├─ test_parser.py                   Unit tests
└─ fixtures/                        Sample email bodies for testing

playbooks/
└─ M2S Testing/M2S Email Triage/    Custom playbook

PIPELINE_SETUP.md                   End-to-end pipeline setup guide
```

## Quick Start

```bash
# Create local FQID mapping config
cp config/fqid_env_map.example.json config/fqid_env_map.json

# Install packages and run tests
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m pytest tests/ -v
```

For SOAR deployment, follow **[PIPELINE_SETUP.md](PIPELINE_SETUP.md)**.

## Usage

```bash
# Parse a vendor email body locally
python scripts/parse_vendor_email.py < tests/fixtures/email_happy_path.txt

# Parse with FQID environment resolution
python scripts/parse_vendor_email.py --fqid-map config/fqid_env_map.json < email.txt

# Format a SOAR playbook export (for version control)
python scripts/format_playbook_export.py reference/exports/export.json playbooks/output.json
```

## Notes

- All credentials are configured directly on SOAR (see PIPELINE_SETUP.md)
- Sample data uses RFC 5737 IPs (203.0.113.x, 198.51.100.x) and example.com domains
- Runtime config (`config/fqid_env_map.json`) is gitignored; may contain sensitive FQID mappings
