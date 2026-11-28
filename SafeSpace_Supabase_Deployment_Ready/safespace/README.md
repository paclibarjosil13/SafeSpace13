# SafeSpace — Anti-Bullying Reporting & Response Management

Flask + HTML/CSS/Vanilla JavaScript + Supabase PostgreSQL + Supabase Auth. Browser requests go only to Flask; the Supabase service-role key is server-side only.

## 1. Supabase setup
1. Create a Supabase project.
2. Open **SQL Editor** and run `supabase/migrations/0001_initial_schema.sql`.
3. In **Authentication → Providers**, ensure Email is enabled.
4. Copy the project URL and service-role key from **Project Settings → API**. Never put the service-role key in browser code or Git.

## 2. Local setup
Python 3.11+ is recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in `.env`. For local development set `APP_ENV=development` and `COOKIE_SECURE=false`.

Create the first staff account:

```bash
python scripts/create_admin.py --email admin@school.edu --name "School Admin"
```

Run locally:

```bash
python app.py
```
Open `http://127.0.0.1:5000`.

## 3. Render deployment
1. Push this project to a **private GitHub repository**.
2. In Render, create a new Web Service from that repository (or use the Blueprint `render.yaml`).
3. Add `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` as secret environment variables in Render.
4. Deploy. Render uses Gunicorn via the configured start command.
5. Open `/api/health` and confirm it returns `{"status":"ok"}`. Then sign in at `/staff/login`.
6. Create the first admin from a trusted local environment using the same Supabase project credentials.

Required environment variables are listed in `.env.example`. Do not commit `.env` or credentials.

## 4. Data model
- `users`: staff profiles and roles, linked to Supabase Auth UUIDs.
- `bullying_reports`: report details, private reference code, status, assignment and timestamps.
- `interventions`: staff-only actions linked to reports and users.

The SQL migration enables RLS and revokes direct table access from browser roles. Flask uses the service-role key only on the server and enforces staff authorization.

## 5. Privacy and operational notes
- Public users can submit reports and use a private reference code to retrieve a limited status view.
- Staff-only endpoints require an active staff profile and a valid Supabase Auth access token in an HttpOnly, Secure (production), SameSite=Strict cookie. The default cookie lifetime is one hour to match the Supabase access-token lifetime; users can sign in again when it expires.
- Anonymous reporting does not mean the system can guarantee absolute anonymity; avoid collecting unnecessary identifying information.
- This app is not an emergency service. Follow school safeguarding and escalation procedures.

## 6. Testing
Run `python -m unittest discover -s tests -t . -v`. The automated suite uses in-memory test doubles and does not write to production data. A passing local test suite does not replace testing against your own Supabase project and deployed Render URL.

## 7. Deployment status
This repository includes deployment configuration, but it is **not live** until you connect your own Supabase and Render accounts, set secrets, deploy, and verify the live service.
