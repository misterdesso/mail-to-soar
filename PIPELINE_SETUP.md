# Pipeline Setup Guide

Complete setup instructions for deploying the vendor email triage pipeline on a Google SecOps SOAR instance using a personal Gmail account.

---

## Prerequisites

- A Gmail account with:
  - 2-Step Verification enabled
  - A 16-digit App Password generated (Google Account -> Security -> 2-Step Verification -> App Passwords)
  - IMAP enabled (Gmail -> Settings -> See all settings -> Forwarding and POP/IMAP -> Enable IMAP)
  - A Gmail label/folder created for processed emails (e.g. `Development`)
- Access to a Google SecOps SOAR instance
- EmailV2 integration installed from Content Hub
- Custom integration to move cases between environments (for "Ingest Case In Other Environment" action) (WIP)

### Credential Configuration

All credentials to be configured directly on SOAR, to be elaborated on in their respective steps:

| Credential | Where to configure |
|-----------|-------------------|
| Gmail address + App Password | Settings -> Integrations -> EmailV2 instance |
| Gmail address + App Password | Settings -> Connectors -> Generic IMAP Email Connector |
| FQID Environment Map (JSON) | Settings -> Integrations -> M2S Tools instance |
| Assigned User UUID | Playbook step: Assign Case |

---

## 1. Create SOAR Environments

Create the following environments on the SOAR instance (Settings -> Environments -> Add Environment):

| Environment | Purpose |
|-------------|---------|
| `DEV` | Landing zone for all connector-ingested cases |
| `DEV_ACME` | Test target for FQID `ACME.HQ.IT.PROJ001` |
| `DEV_GLOBEX` | Test target for FQID `GLOBEX.NYC.SEC.PROJ042` |
| `DEV_INITECH` | Test target for FQID `INITECH.HQ.INFRA.PROJ010` |
| `DEV_WAYNE` | Test target for FQID `WAYNE.RND.CYBER.PROJ003` |
| `DEV_STARK` | Test target for FQID `STARK.HQ.SOC.PROJ007` |
| `UNMAPPED` | Fallback for FQIDs not in the map or failed parses |

`DEV` is where the connector deposits all incoming cases. The playbook's Resolve Environment step determines the real target environment from the email's FQID.

---

## 2. Configure EmailV2 Integration Instance

Go to **Settings -> Integrations** (or Response -> Integrations Setup). Find **EmailV2** and add an instance to `DEV`:

| Field | Value |
|-------|-------|
| `Sender's Address` | Your Gmail address |
| `Sender's Display Name` | `M2S Pipeline Dev` (or any descriptive name) |
| `SMTP Server Address` | `smtp.gmail.com` |
| `SMTP Port` | `465` |
| `IMAP Server Address` | `imap.gmail.com` |
| `IMAP Port` | `993` |
| `Username` | Your Gmail address |
| `Password` | Your 16-digit App Password |
| `IMAP - Use SSL` | True |
| `SMTP - Use Authentication` | True |

**Verify:** Run the **Ping** action (via the Test/Save & Test button on the instance config page). Both IMAP and SMTP should succeed.

> **Troubleshooting:** If you get `[SSL: WRONG_VERSION_NUMBER]` on SMTP, you're using port 587. Change to 465.

---

## 3. Configure the Generic IMAP Email Connector

Go to **Settings -> Connectors**. Add a new instance of the **Generic IMAP Email Connector**. Give it a distinct name (e.g. `M2S-EmailV2-Dev`).

| Parameter | Value |
|-----------|-------|
| `Default Environment` | `DEV` |
| `Run Every` | `00:00:10:00` (10 minutes) |
| `Product Field Name` | `Product Name` |
| `Event Field Name` | `event_name_mail_type` |
| `Script Timeout (Seconds)` | `60` |
| `IMAP Server Address` | `imap.gmail.com` |
| `IMAP Port` | `993` |
| `Username` | Your Gmail address |
| `Password` | Your 16-digit App Password |
| `Folder to check for emails` | `Inbox` |
| `Server Time Zone` | `UTC` |
| `IMAP USE SSL` | True |
| `Unread Emails Only` | True |
| `Mark Emails as Read` | True |
| `Attach Original EML` | True |
| `Offset Time In Days` | `5` |
| `Max Emails Per Cycle` | `10` |
| `Original Received Mail Prefix` | `orig` |
| `Attached Mail File Prefix` | `attach` |
| `Create a Separate Siemplify Alert per Attached Mail File?` | False |

Leave `Exclusion Subject Regex`, `Exclusion Body Regex`, and `Environment Regex Pattern` blank.

**Verify:** Send a test email to your Gmail from another account. Wait up to 10 minutes. A case should appear in `DEV`.

---

## 4. Create the M2S Tools Integration

Go to **Response -> IDE**. Click **Create New Item -> Integration**.

| Field | Value |
|-------|-------|
| **Name** | `M2S Tools` |
| **Libraries** | (leave empty - uses only Python stdlib) |
| **Script Dependencies** | (leave empty) |

**Add one Parameter:**

| Name | Type | Mandatory | Default Value |
|------|------|-----------|---------------|
| `FQID Environment Map` | String | Yes | (paste JSON below) |

```json
{"ACME.HQ.IT.PROJ001": "DEV_ACME", "GLOBEX.NYC.SEC.PROJ042": "DEV_GLOBEX", "INITECH.HQ.INFRA.PROJ010": "DEV_INITECH", "WAYNE.RND.CYBER.PROJ003": "DEV_WAYNE", "STARK.HQ.SOC.PROJ007": "DEV_STARK"}
```

Click **Save**.

> **Important:** The parameter name must be exactly `FQID Environment Map` (case-sensitive, with spaces). The Resolve Environment action reads it by this exact name.

---

## 5. Create M2S Tools Integration Instance

Go to **Settings -> Integrations** (same place as EmailV2). Find **M2S Tools** and add an instance to `DEV`:

| Field | Value |
|-------|-------|
| `FQID Environment Map` | Same JSON string as above |

Save.

> **Why this is needed:** The IDE integration definition sets the default parameter value. The integration *instance* is what the playbook actually reads at runtime. Without an instance in the case's environment, actions will fail or use defaults.

---

## 6. Create Actions

In **Response -> IDE**, for each action: **Create New Item -> Action** -> Integration: `M2S Tools`.

### Action: Parse Email

| Field | Value |
|-------|-------|
| **Name** | `Parse Email` |
| **Action Type** | Sync |
| **Script** | Paste contents of `scripts/soar_actions/parse_email_action.py` |
| **Include JSON Result** | Enabled (ON) |

**Add one Parameter:**

| Name | Type | Mandatory | Default Value |
|------|------|-----------|---------------|
| `Email Body` | String | Yes | `No email body provided` |

Toggle the action to **Enabled**. Save.

---

### Action: Resolve Environment

| Field | Value |
|-------|-------|
| **Name** | `Resolve Environment` |
| **Action Type** | Sync |
| **Script** | Paste contents of `scripts/soar_actions/resolve_environment_action.py` |
| **Include JSON Result** | Enabled (ON) |

**Add one Parameter:**

| Name | Type | Mandatory | Default Value |
|------|------|-----------|---------------|
| `FQID` | String | Yes | `No FQID provided` |

Toggle the action to **Enabled**. Save.

---

## 7. Test Actions via Playbook

The IDE Testing tab requires a test case and integration instance to be selected. Due to UI limitations, testing via a throwaway playbook is more reliable:

1. Create a new playbook in **Response -> Playbooks**
2. Set trigger: **Custom Trigger** with two conditions (AND):
   - `[Event.device_product]` Equals `Mail`
   - `[Event.event_name_mail_type]` Equals `Email Received in Monitoring Mailbox`
3. Add two steps:
   - **Step 1:** M2S Tools -> Parse Email
     - Parameter `Email Body` = `[Event.orig_body]`
   - **Step 2:** M2S Tools -> Resolve Environment
     - Parameter `FQID` = `[Parse Email.JsonResult|fqid]`
4. Enable the playbook and send a test email to trigger the connector
5. Check the case's playbook execution log for results

**Expected output:**
```
Parse Email -> Parse success. FQID: GLOBEX.NYC.SEC.PROJ042, Severity: Critical, IoCs found: 6
Resolve Environment -> FQID 'GLOBEX.NYC.SEC.PROJ042' resolved to environment: DEV_GLOBEX
```

> **Troubleshooting:**
> - If Parse Email returns "FQID not found" - verify the `Email Body` parameter is set to `[Event.orig_body]` (not left as the default text). Use the dynamic placeholder selector in the playbook editor.
> - If Resolve Environment returns "Vendor-Unmapped" for a known FQID - verify the `FQID Environment Map` parameter name on the integration instance **exactly** matches `FQID Environment Map` (the script reads by this key; a typo like "FQID Environment Mapping" will silently fail).
> - If no integration instance appears in test dropdowns - ensure the M2S Tools instance is added to the same environment as the test case (step 5 above).

---

## 8. Wire the Full Playbook

Once both actions pass testing, build the full **M2S Email Triage** playbook.

**Trigger:** Custom Trigger (AND)
- `[Event.device_product]` Equals `Mail`
- `[Event.event_name_mail_type]` Equals `Email Received in Monitoring Mailbox`

**Steps:**

| # | Step Instance Name | Action | Integration | Key Parameters |
|---|-------------------|--------|-------------|----------------|
| 1 | Parse Email Body | Parse Email | M2S Tools | `Email Body` = `[Event.orig_body]` |
| 2 | Resolve FQID to Environment | Resolve Environment | M2S Tools | `FQID` = `[Parse Email Body.JsonResult\|fqid]` |
| 3 | Change Case Name | Change Case Name | Tools | `New Name` = `M2S: [Parse Email Body.JsonResult\|alert_title]` |
| 4 | Case Tag | Case Tag | Siemplify | `Tag` = `vendor-email,auto-ingested` / Delimiter: `,` |
| 5 | Severity Check | Condition | Flow | Branch on `[Parse Email Body.JsonResult\|severity]`: Critical / High / Medium / Low (default) |
| 5.1 | Set Priority Critical | Change Priority | Siemplify | `Priority` = Critical |
| 5.2 | Set Priority High | Change Priority | Siemplify | `Priority` = High |
| 5.3 | Set Priority Medium | Change Priority | Siemplify | `Priority` = Medium |
| 5.4 | Set Priority Low (default) | Change Priority | Siemplify | `Priority` = Low |
| 6 | Parse Check | Condition | Flow | Branch on `[Parse Email Body.JsonResult\|parse_success]` Equals `true` |
| 6.1 | _(Success branch)_ | | | Continues to step 7 |
| 6.2 | Fail Tag | Case Tag | Siemplify | `Tag` = `parse-failed` |
| 7 | Save Attachments to Case | Save Email Attachments To Case | EmailV2 | `Folder Name` = `Inbox`, `Message ID` = `[Event.orig_message_id]` |
| 8 | Move to Label | Move Email To Folder | EmailV2 | `Source Folder Name` = `Inbox`, `Destination Folder Name` = `Processed`, `Message IDs` = `[Event.orig_message_id]` |
| 9 | IoC Placeholder | Case Comment | Siemplify | `Comment` = `IoC enrichment placeholder` |
| 10 | Case Summary | Case Comment | Siemplify | `Comment` = (see template below) |
| 11 | Move Case to Environment | Ingest Case In Other Environment | WIP | `Environment Name` = `[Resolve FQID to Environment.JsonResult\|environment]`, `Should Close Old Case` = `true`. **autoSkipOnFailure: true** |
| 12 | Assign Case | Assign Case | Siemplify | `Assigned User` = your SOAR user UUID |

> **Important:** The "Step Instance Name" column is what you name each step in the playbook editor. SOAR resolves dynamic placeholders like `[Parse Email Body.JsonResult|fqid]` by matching against these exact instance names. A mismatch causes the literal placeholder text to appear instead of the resolved value.

**Summary template (step 10):**
```
M2S Email Triage Summary

Source: Vendor ([Event.orig_from])
FQID: [Parse Email Body.JsonResult|fqid]
Severity: [Parse Email Body.JsonResult|severity]
Alert Title: [Parse Email Body.JsonResult|alert_title]
Environment: [Resolve FQID to Environment.JsonResult|environment]
Mapped: [Resolve FQID to Environment.JsonResult|mapped]
Parse Success: [Parse Email Body.JsonResult|parse_success]
```

**Notes:**
- Steps 7 and 8 (Save Attachments, Move Email) should have **autoSkipOnFailure** enabled - they're non-critical and shouldn't halt the playbook
- Step 8 moves email AFTER saving attachments (otherwise the email won't be in Inbox for step 7)
- The condition at step 6 branches: Success -> continues normally, Failed -> tags `parse-failed` then converges back to step 7
- Step 11 creates a NEW case in the target environment and closes the original in DEV. For unmapped FQIDs, it routes to `UNMAPPED`. **Requires admin permissions** - if your account lacks the `IngestCaseInOtherEnvironment` API permission, this step will return HTTP 400. Set `autoSkipOnFailure: true` so the playbook continues regardless. Contact your SOAR admin to enable this permission for production use
- Instance of an integration to move cases between environments must exist in `DEV` for step 11 to work (WIP)
- Step 5 is a condition block that branches on severity value. Each branch has a Change Priority step with the corresponding dropdown value selected. The default branch (Low) catches null/unknown severity. "Informative" maps to the Low branch since SOAR's Change Priority dropdown doesn't include it
- The parser normalizes severity to: Critical, High, Medium, Low, Informative. The condition block matches on these exact strings

---

## 9. End-to-End Validation

Send a test email from another account to your Gmail:

**Subject:** `[VENDOR-ALERT] Brute Force SSH Login - GLOBEX.NYC.SEC.PROJ042`

**Body:**
```
FQID: GLOBEX.NYC.SEC.PROJ042
Severity: Critical
Alert Title: Brute Force SSH Login Detected

Indicators of Compromise:
- IP: 203.0.113.99
- IP: 198.51.100.200
- Domain: bruteforce-c2.example.com
- URL: https://bruteforce-c2.example.com/keys/exfil.sh
- Hash (SHA256): 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08
- Hash (MD5): 098f6bcd4621d373cade4e832627b4f6

Description: Multiple failed SSH login attempts from external IP followed by successful authentication. Credential exfiltration script downloaded post-compromise.
```

**Expected results after connector ingests (up to 10 min):**
- [ ] Case appears in `DEV` initially
- [ ] Case renamed to `M2S: Brute Force SSH Login Detected`
- [ ] Tags applied (your chosen tags)
- [ ] Priority set to `Critical`
- [ ] Triage summary comment shows resolved values (FQID, severity, environment)
- [ ] Case ingested into `DEV_GLOBEX` (original in DEV is closed)
- [ ] Email moved to Gmail "Processed" (or your chosen label)
- [ ] Case assigned to you

**Edge case test - send an email without FQID:**

**Subject:** `[VENDOR-ALERT] Anomalous Activity`

**Body:**
```
Severity: Medium
Alert Title: Anomalous Network Activity

Indicators of Compromise:
- IP: 203.0.113.50
- Domain: suspicious.example.com

Description: Unusual outbound traffic pattern detected. No project identifier available.
```

**Expected:**
- [ ] `parse_success` = false
- [ ] Tag `parse-failed` added
- [ ] Priority set to `Medium`
- [ ] Case ingested into `UNMAPPED`
- [ ] Resolve Environment output: "No FQID provided (parse failure)..."
- [ ] Playbook still completes (doesn't halt)

---

## Action Output Reference

### Parse Email - JSON Result

```json
{
  "parse_success": true,
  "fqid": "ACME.HQ.IT.PROJ001",
  "severity": "High",
  "alert_title": "Suspicious Outbound C2 Traffic",
  "description": "Outbound traffic matching known C2 beacon pattern...",
  "iocs": {
    "ipv4": ["203.0.113.45", "198.51.100.12"],
    "ipv6": [],
    "domains": ["malware-c2.example.com", "exfil-drop.example.net"],
    "urls": ["https://malware-c2.example.com/beacon/config.bin"],
    "md5": ["d41d8cd98f00b204e9800998ecf8427e"],
    "sha1": [],
    "sha256": ["e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"]
  }
}
```

**Script result:** `"true"` if FQID found, `"false"` otherwise

**Severity values returned:** `Critical`, `High`, `Medium`, `Low`, `Informative` (normalized to match SOAR priority dropdown; "Informational" in emails becomes "Informative")

### Resolve Environment - JSON Result

Mapped FQID:
```json
{
  "fqid": "GLOBEX.NYC.SEC.PROJ042",
  "environment": "DEV_GLOBEX",
  "mapped": true
}
```

Unknown FQID (not in map):
```json
{
  "fqid": "UNKNOWN.AGENCY.SUB.PROJ999",
  "environment": "UNMAPPED",
  "mapped": false
}
```

No FQID provided (parse failed):
```json
{
  "fqid": null,
  "environment": "UNMAPPED",
  "mapped": false
}
```

**Script result:** resolved environment name string

**Output messages:**
- Mapped: `FQID 'X' resolved to environment: Y`
- Unmapped: `FQID 'X' not found in environment map. Default to: UNMAPPED`
- No FQID: `Missing FQID. Default to: UNMAPPED`
