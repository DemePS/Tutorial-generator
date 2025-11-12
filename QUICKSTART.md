# Quick Start Guide

## Local Development

1. **Run setup script:**
   ```bash
   ./setup.sh
   ```

2. **Edit `.env` file:**
   ```bash
   # Add your API keys
   ANTHROPIC_API_KEY=sk-ant-your-key-here
   GITHUB_TOKEN=ghp_your-token-here
   ```

3. **Start services:**
   ```bash
   # Terminal 1: FastAPI
   source .venv/bin/activate
   uvicorn app.main:app --reload

   # Terminal 2: Celery Worker
   source .venv/bin/activate
   celery -A app.celery_app worker --loglevel=info
   ```

4. **Test:**
   ```bash
   curl http://localhost:8000/health
   ```

## Generate a Tutorial

```bash
curl -X POST http://localhost:8000/api/v1/generate \
  -H "Content-Type: application/json" \
  -d '{"technology": "FastAPI", "max_repos": 3}'
```

## Check Job Status

```bash
# Replace {job_id} with the ID from the generate response
curl http://localhost:8000/api/v1/jobs/{job_id}
```

## Get Result

```bash
curl http://localhost:8000/api/v1/jobs/{job_id}/result
```

## Deployment to Render

1. Push code to GitHub
2. Go to Render.com → New → Blueprint
3. Connect repository
4. Add environment variables:
   - `ANTHROPIC_API_KEY`
   - `GITHUB_TOKEN`
5. Deploy!

See README.md for detailed instructions.

