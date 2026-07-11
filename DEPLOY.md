# Deploying Bantay Basura

The app needs **no database and no API keys** to run — it ships with a
built-in demo dataset and a rule-based chatbot. That makes it deployable
almost anywhere that runs Python. Pick one:

## Option A — Render (free tier, easiest)

1. Push this folder to a GitHub repo.
2. Go to [render.com](https://render.com) → **New → Blueprint** → connect
   the repo. Render reads `render.yaml` automatically and configures
   everything (build command, start command, env vars).
3. Click **Apply**. First deploy takes ~2 minutes. You'll get a public URL
   like `https://bantay-basura.onrender.com`.

No `render.yaml`? Do it manually instead: **New → Web Service** → connect
repo → Build command `pip install -r requirements.txt` → Start command
`gunicorn app:app`.

## Option B — Railway

1. Push this folder to a GitHub repo.
2. [railway.app](https://railway.app) → **New Project → Deploy from GitHub
   repo**.
3. Railway auto-detects Python and reads the `Procfile` (`web: gunicorn
   app:app`). No extra config needed.

## Option C — Fly.io

```bash
fly launch    # answer prompts; it detects Python + Procfile
fly deploy
```

## Option D — Any VPS / your own server

```bash
git clone <your-repo-url>
cd bantay-basura
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # edit SECRET_KEY at minimum
gunicorn app:app -b 0.0.0.0:8000 --workers 3
```
Put Nginx or Caddy in front for TLS, or use the platform's built-in HTTPS.

## Option E — Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV FLASK_DEBUG=0
EXPOSE 8000
CMD ["gunicorn", "app:app", "-b", "0.0.0.0:8000", "--workers", "3"]
```
```bash
docker build -t bantay-basura .
docker run -p 8000:8000 --env-file .env bantay-basura
```

---

## Environment variables

Only `SECRET_KEY` matters for a basic public deploy — everything else is
optional:

| Variable | Required? | Purpose |
|---|---|---|
| `SECRET_KEY` | Recommended | Flask session signing key — set to a random string |
| `FLASK_DEBUG` | No | Leave at `0` (or unset) in production |
| `LGU_NAME`, `LGU_PROVINCE` | No | Text shown across the site — rename to your locality |
| `SUPABASE_URL` / `SUPABASE_ANON_KEY` / `SUPABASE_SERVICE_KEY` | No | Only if you want real persistent storage instead of the built-in demo dataset — see README §3. Also run `pip install -r requirements-optional.txt` |
| `ANTHROPIC_API_KEY` | No | Only if you want the chatbot to fall back to an LLM for out-of-scope questions — see README §4. Also run `pip install -r requirements-optional.txt` |

## Verifying a deploy

Once live, check:
```bash
curl -sf https://YOUR-URL/api/dashboard/summary
curl -sf https://YOUR-URL/api/predict/forecast
```
Both should return JSON with status 200.
