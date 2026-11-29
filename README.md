# Tijori

Voice-first personal memory vault. *Dump anything. Find everything by asking.*

Monorepo with two independently deployed Vercel projects:

| Folder      | Stack                        | Vercel project      | Workflow                                  |
|-------------|------------------------------|---------------------|-------------------------------------------|
| `frontend/` | Next.js 15 (App Router, TS)  | `tijori-frontend`   | `.github/workflows/deploy-frontend.yml`   |
| `backend/`  | FastAPI (Vercel Python)      | `tijori-backend`    | `.github/workflows/deploy-backend.yml`    |

Each workflow only runs when files in its own folder change:
- **PR** → preview deployment
- **push to `main`** → production deployment
- **manual** → `workflow_dispatch` (production if run on `main`)

## Local development

```bash
# backend → http://localhost:8000
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000

# frontend → http://localhost:3000
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

## Vercel linking (one-time setup)

Frontend and backend are **two separate Vercel projects** deployed from the same repo.
GitHub Actions does the deploying; Vercel's own Git integration is turned off.

### 1. Install the Vercel CLI and log in

```bash
npm install --global vercel
vercel login
```

### 2. Link the frontend project

```bash
cd frontend
vercel link
```

Answer the prompts:

| Prompt                                      | Answer                         |
|---------------------------------------------|--------------------------------|
| Set up "…/tijori/frontend"?                 | `yes`                          |
| Which scope?                                | your team / personal account   |
| Link to existing project?                   | `no` (first time)              |
| Project name?                               | `tijori-frontend`              |
| In which directory is your code located?    | `./`                           |
| Modify settings?                            | `no` (Next.js auto-detected)   |

This creates `frontend/.vercel/project.json`:

```json
{ "orgId": "team_xxxxxxxx", "projectId": "prj_aaaaaaaa" }
```

### 3. Link the backend project

```bash
cd ../backend
vercel link
```

Same prompts, but name it `tijori-backend`. When asked about settings, the framework
should be **Other** — no build command, no output directory (the Python function in
`api/index.py` is picked up automatically).

This creates `backend/.vercel/project.json` with a **different** `projectId`
(same `orgId`).

> `.vercel/` is gitignored — never commit it.

### 4. Create a Vercel access token

Go to **https://vercel.com/account/tokens** → *Create Token*. Scope it to the same
team as the projects. Copy it; it is shown only once.

### 5. Add GitHub Actions secrets

In GitHub: **Repo → Settings → Secrets and variables → Actions → New repository secret**

| Secret                        | Where to get it                                   |
|-------------------------------|---------------------------------------------------|
| `VERCEL_TOKEN`                | token from step 4                                 |
| `VERCEL_ORG_ID`               | `orgId` in either `.vercel/project.json`          |
| `VERCEL_FRONTEND_PROJECT_ID`  | `projectId` in `frontend/.vercel/project.json`    |
| `VERCEL_BACKEND_PROJECT_ID`   | `projectId` in `backend/.vercel/project.json`     |

Or with the GitHub CLI:

```bash
gh secret set VERCEL_TOKEN
gh secret set VERCEL_ORG_ID              --body "$(jq -r .orgId     frontend/.vercel/project.json)"
gh secret set VERCEL_FRONTEND_PROJECT_ID --body "$(jq -r .projectId frontend/.vercel/project.json)"
gh secret set VERCEL_BACKEND_PROJECT_ID  --body "$(jq -r .projectId backend/.vercel/project.json)"
```

### 6. Set environment variables in Vercel

Vercel dashboard → project → **Settings → Environment Variables**
(or `vercel env add <NAME> <environment>` from inside the folder):

| Project            | Variable              | Example value                          |
|--------------------|-----------------------|----------------------------------------|
| `tijori-frontend`  | `NEXT_PUBLIC_API_URL` | `https://tijori-backend.vercel.app`    |
| `tijori-backend`   | `CORS_ORIGINS`        | `https://tijori-frontend.vercel.app`   |

Set them for both **Production** and **Preview**. `CORS_ORIGINS` accepts a
comma-separated list. `vercel pull` in the workflow fetches these at build time.

### 7. Disconnect Vercel's Git integration (recommended)

`vercel.json` already sets `"git": { "deploymentEnabled": false }`. If you connected
the GitHub repo inside the Vercel dashboard, you can also disconnect it under
**Project → Settings → Git** so only GitHub Actions deploys.

### 8. Verify

```bash
# manual deploy from your machine (preview)
cd frontend && vercel deploy
cd ../backend && vercel deploy
curl https://<backend-preview-url>/api/health   # → {"status":"ok"}
```

Then push to `main` (or run the workflow from the **Actions** tab) — each workflow
writes its deployment URL to the job summary.

### Troubleshooting

| Symptom                                            | Fix                                                                 |
|----------------------------------------------------|---------------------------------------------------------------------|
| `Error: Project not found`                         | `VERCEL_ORG_ID` / project ID mismatch, or token scoped to wrong team |
| `The specified token is not valid`                 | Regenerate token, update `VERCEL_TOKEN` secret                      |
| Frontend shows `Backend: unreachable`              | Wrong `NEXT_PUBLIC_API_URL`, or redeploy frontend after setting it   |
| Browser CORS error                                 | Add the frontend URL to `CORS_ORIGINS` on the backend project       |
| Preview deploys require login (401)                | Disable *Deployment Protection* for previews, or use a bypass token  |
| Workflow didn't run                                | It only runs when files in its own folder (or its workflow) change  |
