# Gold Coast Gmail Test (Phase 1)

Automated ingestion of vendor-triaged security alerts from email into Google SecOps SOAR.

## What it does

1. **EmailV2 connector** polls a Gmail mailbox for vendor alert emails
2. **Parser** extracts FQID, severity, and IoCs (IPs, domains, URLs, hashes) from the email body
3. **Environment resolver** maps the FQID to the correct SOAR environment
4. **Triggered playbook** updates the case, moves the email, saves attachments, triggers enrichment, and assigns to L1 SOC

## Prerequisites

- Python 3.11+
- A Gmail account with IMAP enabled and a 16-digit App Password
- Access to a Google SecOps SOAR dev instance with EmailV2 installed

## Setup

```bash
# Clone the repo
git clone <repo-url> && cd gold-coast

# Create your environment and config files
cp .env.example .env
cp config/fqid_env_map.example.json config/fqid_env_map.json
# Edit .env with your credentials
# Edit fqid_env_map.json with your real FQID→environment mappings

# Create virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run tests
python -m pytest tests/ -v
```

## Project Structure

```
scripts/          Custom action scripts (parser, resolver)
config/           Configuration files (FQID→environment mapping)
tests/            Test suite and fixtures
tests/fixtures/   Sample email bodies for testing
playbooks/        SOAR playbook definitions (YAML)
reference/        Integration documentation (gitignored)
```

## Usage

### Parse a vendor email body

```bash
python scripts/parse_vendor_email.py < tests/fixtures/email_happy_path.txt
```

### Run with a custom FQID map

```bash
python scripts/parse_vendor_email.py --fqid-map config/fqid_env_map.json < email.txt
```

## Security

- All credentials live in `.env` (gitignored)
- No secrets are committed to this repo
- Sample data uses RFC 5737 IPs and example.com domains only
