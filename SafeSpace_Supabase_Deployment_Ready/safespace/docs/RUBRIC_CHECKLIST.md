# SafeSpace instructor rubric checklist

This checklist maps the instructor's Final Practical Activity to the implementation. Items marked **Account verification required** cannot be completed in this offline build environment.

| Requirement | Implementation | Status |
|---|---|---|
| HTML/CSS/JavaScript frontend | Existing responsive templates and vanilla JS retained | Implemented in source |
| Flask backend | Flask routes and service layer retained | Implemented in source |
| Cloud database | Supabase PostgreSQL migration at `supabase/migrations/0001_initial_schema.sql` | SQL prepared; run in project |
| Three tables | `users`, `bullying_reports`, `interventions` | SQL prepared |
| Create | Public report submission and staff intervention/staff creation APIs | Implemented in source; live DB test required |
| Read | Staff report list/detail, intervention list, public reference status | Implemented in source; live DB test required |
| Search/filter | Report filters for status, category, urgency, date and reference code | Implemented in source |
| Update | Report, intervention, profile and staff update APIs | Implemented in source; live DB test required |
| Delete | Admin report delete with linked intervention cleanup; intervention delete | Implemented in source; live DB test required |
| Authentication and authorization | Supabase Auth access tokens; active staff profile and role checks | Implemented in source; live Auth test required |
| Deployment | Render Blueprint, Gunicorn, requirements, `.env.example` | Prepared; account setup required |
| Private GitHub submission | Not performed | User account action required |
| Live Render URL | Not deployed | User account action required |

## Verification limitations

The build container did not have Flask installed and outbound package installation was unavailable. Therefore automated tests could not execute here. No real Supabase credentials or Render account were supplied, so database connectivity, Supabase Auth, and live deployment remain unverified. Do not treat this checklist as a passing test report.
