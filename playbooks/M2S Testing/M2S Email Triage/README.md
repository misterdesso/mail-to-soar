# M2S Email Triage

Test playbook for email-based triaging, currently using EmailV2 integration with a Gmail mailbox.

**Enabled:** True

**Version:** 0

**Type:** Playbook

**Priority:** 2

**Environment:** DEV


### Playbook Trigger
**Trigger Type:** Custom Trigger

**Conditions Operator:** And

##### Conditions
|Key|Operator|Value|
|---|--------|-----|
|[Event.device_product]|Equals|Mail|
|[Event.event_name_mail_type]|Equals|Email Received in Monitoring Mailbox|


### Involved Steps (execution order)
|#|Step Instance Name|Action|Integration|autoSkipOnFailure|
|-|-----------------|------|-----------|-----------------|
|1|Parse Email Body|M2S Tools_Parse Email|M2S Tools|false|
|2|Resolve FQID to Environment|M2S Tools_Resolve Environment|M2S Tools|false|
|3|Change Case Name|Tools_Change Case Name|Tools|false|
|4|Case Tag|Siemplify_Case Tag|Siemplify|false|
|5|Severity Check|IfFlowCondition|Flow|false|
|5.1|Set Priority Critical|Siemplify_Change Priority|Siemplify|false|
|5.2|Set Priority High|Siemplify_Change Alert Priority|Siemplify|false|
|5.3|Set Priority Medium|Siemplify_Change Priority|Siemplify|false|
|5.4|Set Priority Low (default)|Siemplify_Change Priority|Siemplify|false|
|6|Parse Check|IfFlowCondition|Flow|false|
|6.1|_(Parse Success branch)_ -> Save Attachments to Case|EmailV2_Save Email Attachments To Case|EmailV2|true|
|6.2|Fail Tag|Siemplify_Case Tag|Siemplify|false|
|7|Move to Label|EmailV2_Move Email To Folder|EmailV2|true|
|8|IoC Placeholder|Siemplify_Case Comment|Siemplify|false|
|9|Case Summary|Siemplify_Case Comment|Siemplify|false|
|10|Move Case to Environment|Ingest Case In Other Environment|WIP|true|
|11|Assign Case|Siemplify_Assign Case|Siemplify|false|


### Key Parameters
|Step|Parameter|Value|
|----|---------|-----|
|Parse Email Body|Email Body|`[Event.orig_body]`|
|Resolve FQID to Environment|FQID|`[Parse Email Body.JsonResult\|fqid]`|
|Change Case Name|New Name|`M2S: [Parse Email Body.JsonResult\|alert_title]`|
|Case Tag|Tag|`vendor-email,auto-ingested`|
|Save Attachments to Case|Folder Name / Message ID|`Inbox` / `[Event.orig_message_id]`|
|Move to Label|Source / Destination / Message IDs|`Inbox` / `Processed` / `[Event.orig_message_id]`|
|Move Case to Environment|Environment Name / Should Close Old Case|`[Resolve FQID to Environment.JsonResult\|environment]` / `true`|


### Case Summary Comment Template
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


### Dependencies
|Integration|Required Actions|
|-----------|----------------|
|M2S Tools|Parse Email, Resolve Environment|
|EmailV2|Move Email To Folder, Save Email Attachments To Case|
|Siemplify|Case Tag, Case Comment, Change Priority, Change Alert Priority, Assign Case|
|Tools|Change Case Name|
|WIP|Ingest Case In Other Environment|


### Notes
- Step instance names matter: SOAR resolves `[StepName.JsonResult|key]` by matching exactly against the instance name in the editor.
- "Set Priority High" uses `Change Alert Priority` (not `Change Priority`) due to how it was configured on the instance.
- Severity Check branches: 1=Critical, 2=High, 3=Medium, 4=Low (default).
- Parse Check branches: 1=Parse Success (continues to Save Attachments), 2=default (Fail Tag). Both converge at Move to Label.
- Steps with `autoSkipOnFailure: true`: Save Attachments, Move to Label, Move Case to Environment. These are non-critical.
- Move Case to Environment requires admin permissions (HTTP 400 if lacking). Currently skips on failure for dev testing.
- Gmail destination folder is `Processed` (your dev label).
- IoC Placeholder is a stub - replace with threat intel actions when available.
