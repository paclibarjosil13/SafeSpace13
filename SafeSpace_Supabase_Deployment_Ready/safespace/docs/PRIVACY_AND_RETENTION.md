# Privacy notice & retention/deletion policy — DRAFT FOR SCHOOL REVIEW

> This is a **placeholder**. It describes what the software does. The school (administration, guidance office,
> data-protection officer / legal adviser) must review, complete and adopt its own policy. This project does not
> claim compliance with any law or regulation.

## What the software stores
| Collection | Contains | Visible to |
|---|---|---|
| `bullying_reports` | report content, reporter type, optional name/contact, status, assignment | authorised staff only |
| `interventions` | staff follow-up actions and notes | authorised staff only |
| `users` | staff display name, email, role, active flag (no passwords) | admins (full), staff (names only) |

## Anonymous reporting — what it does and does not mean
* Name is **never stored** when "anonymous" is chosen; contact details are optional and stored only if typed in.
* Not a guarantee of anonymity: the content of a report can identify someone; any contact detail typed in is visible to staff.
* IP addresses are held in server memory only for rate-limiting and are not stored with reports. The hosting provider
  (Render) and Google (Supabase Auth) may keep their own standard logs.
* A one-time random submission key is stored only as a SHA-256 hash to block accidental duplicates.

## Retention & deletion (school to complete)
* Retention period for open/closed/resolved reports: **[school to define]**
* Who may approve deletion: **[school to define]**
* How a data-access/deletion request is handled: **[school to define]**
* Software behaviour: only an **admin** can delete a report (hard delete, including its interventions). Setting the
  status to `closed` keeps the record and is the recommended default.
* Supabase PostgreSQL backups / exports and provider logs are outside this application — the school must decide how long they persist.

## Access control summary
* Public: submit a report; look up a limited status with a private code (rate-limited). No listing, no search, no details.
* Guidance staff: read/update reports, manage their own follow-up actions, dashboards, minimised exports.
* Admin: everything above plus deleting reports, managing any follow-up action, and managing staff accounts.
