# BiteLab — Streamlit + Supabase

This is the same paired checkout study, packaged for independent Streamlit Community Cloud hosting. The React checkout interface, task scenarios, browser-side elapsed-time measurements, interaction counters, experience-adaptive guidance/presets, questionnaire, participant withdrawal, researcher dashboard and both CSV formats are retained. The backend stores completed and pending sessions in a private PostgreSQL schema on Supabase. There is no dependency on the previous hosting provider.

## 1. Supabase (persistent database)

1. Sign in at https://supabase.com/dashboard and create a project named **bitelab-study** in your own organization, on the free plan. Save your database password securely.
2. After provisioning, click **Connect** in the project dashboard.
3. Select the **Session pooler** connection string (URI), not the direct IPv6 connection. Copy the PostgreSQL string and replace the password placeholder with your database password. If the password has special characters, percent-encode it in the URI. Append `?sslmode=require` (or `&sslmode=require` if a query already exists).
4. No SQL setup is necessary: the app creates a separate `bitelab_private` schema and two tables on its first successful connection. Do not add that schema to Supabase's exposed API schemas.

## 2. GitHub

Create a private repository named **bitelab-streamlit** in your GitHub account. Upload the **contents** of this extracted folder, including the `.streamlit/config.toml` settings folder. Never upload a real `.streamlit/secrets.toml`, database password, study records, or researcher passphrase. The frontend bundle is already built: you do not need Node.js to deploy.

If working locally, run `git add .`, commit, and push. Alternatively, upload the files in GitHub's web interface. Confirm `streamlit_app.py`, `backend.py`, `requirements.txt` and the `frontend/` folder appear at the repository root.

## 3. Streamlit Community Cloud

1. Go to https://share.streamlit.io/ and sign in with the GitHub account holding the new repo.
2. Click **Create app**, then **Yup, I have an app**. Choose the repository, branch `main`, entry point `streamlit_app.py`.
3. Choose an available custom app URL e.g. `bitelab-checkout-study`. This is a requested name, not a reserved URL.
4. In Advanced settings / Secrets, add (replace the placeholders):

```toml
DATABASE_URL = "postgresql://postgres.PROJECT_REF:PASSWORD@POOLER_HOST:5432/postgres?sslmode=require"
RESEARCHER_PASSPHRASE = "YOUR_PRIVATE_RESEARCHER_PASSPHRASE"
```

   Keep both values private. The researcher passphrase must be at least 12 characters.
5. Set the Python version to 3.12 if offered, then deploy. Make the **app public** in Streamlit sharing settings so adult volunteers can open it without a Streamlit account. The repository can remain private.

## 4. Verify before recruitment

- Participant URL: `https://YOUR-APP.streamlit.app/`
- Practice only: `https://YOUR-APP.streamlit.app/?demo=1`
- Private researcher dashboard: `https://YOUR-APP.streamlit.app/?researcher=1` (requires your passphrase)

The new database starts with collection **closed**. Log in to the dashboard, confirm zero completed records, use practice mode to test both the less experienced and weekly-use pathways, confirm practice runs do not change the count, and only then open collection. Share **only** the main participant URL.

**Important:** the old site/database are untouched. This new app/database does not import any previous records; you indicated no participants have been invited yet. If any original responses appear before switching, export both CSVs and keep them securely; avoid splitting recruitment between hosts. After testing the new app, close data collection on the old app and update your report and recruitment invitation with the confirmed new URL. No demo runs are written into the study database.

## 5. Analysis

Export the Performance CSV and Questionnaire CSV from the authenticated dashboard. Both keep the original field names, participant code format and timing units, so the existing study analysis workbook can be used unchanged. Enrolled participants may complete after closing collection; withdrawals are only available while collection is open.

## Run locally

Install Python 3.12 and dependencies:

```bash
pip install -r requirements.txt
```

Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` and insert your database URL and researcher passphrase (never commit the new file). Run:

```bash
streamlit run streamlit_app.py
```

The app never falls back to temporary local storage. If database configuration is absent or invalid, collection cannot open or accept responses. Practice mode remains independent of the research dataset.

## Source maintenance

The pre-built frontend bundle is included. If you edit TypeScript sources, rebuild in the frontend folder using `bash build.sh` (Node.js and npm required), then commit the updated bundle. The Python backend uses parameterized SQL and server-side validation, and stores hashed withdrawal tokens instead of their plaintext. Researcher credentials are read from private Streamlit Secrets. Do not publish raw CSV exports or include personal information in interviews.

Official hosting references:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/app-settings
- https://supabase.com/docs/guides/database/connecting-to-postgres
