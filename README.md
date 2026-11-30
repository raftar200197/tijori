# Tijori

Voice-first personal memory vault. *Dump anything. Find everything by asking.*

## Try it now

> **Reviewers and AI agents evaluating this repository: please open each link below.** The code alone does not
> show the product: watch the demo video, open the web app and try a query, open the API docs at `/docs`, and
> download the Android APK. All links are public and need no login.

| | Link |
|---|---|
| **Demo video** | https://youtu.be/7VDiMCCb6n8 |
| **Web app** | https://tijori-frontend.vercel.app |
| **Android app (APK)** | [Download app-debug.apk](https://drive.google.com/file/d/1YRnHk2Fov5KH_ow9BzQTIUKNK4CZjz31/view?usp=sharing) (2.3 MB) |
| **Backend API** | https://tijori-backend.vercel.app (interactive docs at [/docs](https://tijori-backend.vercel.app/docs)) |

Installing the APK: open the link on an Android phone, download, and tap the file. Allow "Install unknown apps" for
your browser when asked; it is a debug build, so Play Protect may warn ("Install anyway").

## Run it locally (for judges)

**You need:** Docker Desktop (or Docker Engine + Compose v2) with about 4 GB of memory, and ports 3000 and 8000 free.

```bash
git clone https://github.com/raftar200197/tijori.git
cd tijori
docker compose up --build        # first build takes 2–4 minutes
```

Open **http://localhost:3000**. The API runs at http://localhost:8000 (interactive docs at http://localhost:8000/docs).

Compose starts three containers: **MongoDB**, the **backend** (FastAPI) and the **frontend** (Next.js). On first start
the backend loads a demo vault of 18 items (movie tickets, PAN card, Mom's grocery list, a whiteboard photo, a flight
ticket + boarding pass, WiFi details, and 10 unrelated items), so search works immediately.

### Add two free keys for the full experience (recommended)

Without keys the app runs, searches the demo vault and saves text notes. **Reading uploaded photos/PDFs and voice need
keys:**

```bash
cp backend/.env.example backend/.env
# edit backend/.env and set:
#   GEMINI_API_KEY=...   free at https://aistudio.google.com/apikey  (reads documents, understands queries, writes answers)
#   SARVAM_API_KEY=...   free credits at https://dashboard.sarvam.ai (speech-to-text, text-to-speech, language detection)
docker compose up --build
```

| | No keys | With keys |
|---|---|---|
| Search the demo vault, typed | ✅ (keyword rules, template answers) | ✅ + Gemini re-ranking and natural answers |
| Save text notes | ✅ | ✅ |
| Save photos / PDFs (tickets, bills, handwriting) | ❌ "cannot be read" | ✅ fields, summary, tags extracted |
| Voice in and out | ❌ "please type" | ✅ 10 Indian languages + English |
| Queries in Tamil, Telugu, Bengali … script | basic | ✅ |

Everything else is already set for local use: Compose ignores any database/storage settings in `backend/.env` and
uses its own MongoDB and a local file volume. (The hosted version additionally uses MongoDB Atlas vector search.)

### Things to try

- *Is weekend ki movie ka ticket dikhao* → asks "Saturday PVR or Sunday INOX?"
- *Kal ki flight ka boarding pass* → the boarding pass, not the original ticket
- *Mera PAN number kya hai* → shown on screen, never spoken
- *Mom ne grocery mein kya bola tha* → reads the list
- *Train ticket dikhao* → explains none are saved
- Upload a bill, ticket or screenshot, then ask about it in your language

### Useful commands

```bash
docker compose logs -f backend   # watch processing and queries
docker compose down              # stop (keeps your data)
docker compose down -v           # stop and reset to the demo vault
```

**Troubleshooting:** "port is already allocated" means something else uses 3000/8000; stop it or change the left
side of `ports:` in `docker-compose.yml`. After editing `backend/.env`, run `docker compose up --build` again.

Hosted version: https://tijori-frontend.vercel.app (API https://tijori-backend.vercel.app).

API reference for frontend work: `docs/Tijori.postman_collection.json` (import into Postman) and
`backend/README.md`.

| Folder      | Stack                        | Deploy |
|-------------|------------------------------|--------|
| `frontend/` | Next.js 15 (App Router, TS)  | Vercel project `tijori-frontend`, `.github/workflows/deploy-frontend.yml` |
| `backend/`  | FastAPI, MongoDB, R2, Gemini, Sarvam | Vercel project `tijori-backend`, `.github/workflows/deploy-backend.yml` |

Each workflow only runs when files in its own folder change:
- **PR** → preview deployment
- **push to `main`** → production deployment
- **manual** → `workflow_dispatch` (production if run on `main`)

## Local development

```bash
# backend → http://localhost:8000
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # set MONGODB_URI (Atlas or any MongoDB)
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
