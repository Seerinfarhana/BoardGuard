# Host BoardGuard on Render

Add these files to the **existing repository root** (next to run.py), not a nested directory. The normal local command `python run.py` is unchanged. The hosted start command uses deploy.py, which requires a password. Only /healthz is anonymously accessible. Public sharing of real PCB photographs is not recommended. All signed-in viewers share the same hosted history; this is not an account-based or production-grade service.

## Option A — Free reference-only preview (recommended first)

1. Commit and push the added files. Do not push .venv, secrets, data/runs, local PCB uploads or ZIPs. Keep boardguard/, data/demo/, docs/ and the repository's existing requirements files.
2. Sign in to https://dashboard.render.com/ with GitHub.
3. Choose New → Web Service → connect your BoardGuard repository and select the main branch.
4. Choose the Python 3 runtime; free instance. Leave Root Directory blank if run.py is at repository root.
5. Build command: `pip install -r requirements-render.txt`
6. Start command: `python -m uvicorn deploy:app --host 0.0.0.0 --port $PORT --workers 1`
7. Advanced health check path: `/healthz`.
8. Environment variables: BOARDGUARD_DEMO_USERNAME (boardguard), BOARDGUARD_DEMO_PASSWORD (your strong private password of 16+ characters), BOARDGUARD_DATA_DIR (/tmp/boardguard-hosted). Generate a strong password, do not put it in GitHub.
9. Deploy and visit the HTTPS onrender.com link. Enter the username/password in the browser prompt. Try Demo samples → Mixed defects → Run inspection under Reference comparison.
10. The free tier does not install YOLO; choosing YOLO or Hybrid cannot run. This is intentional. The OpenCV path is the low-memory demo; test resource usage. Free instances sleep when idle and the inspection history is ephemeral.

## Option B — Full AI + reference (paid memory)

Create a separate Web Service or change runtime only if you want a full deployment and accept provider charges. Choose Docker runtime, Dockerfile path ./Dockerfile, a single replica with 2 GB RAM or preferably 4 GB if CPU inference under memory pressure. Leave custom Docker command empty. Set the same secret environment variables and /healthz. This Dockerfile installs CPU PyTorch and the project's AI dependencies. It includes the bundled synthetic demo.pt checkpoint from the repo. The normal GPU-free inference may be slower; real-world model validation remains pending. The Docker config expects the original requirements.txt and requirements-ai.txt. If a build fails with dependencies unavailable, inspect the exact Render build logs; no remote build has been executed here.

Default Docker build excludes custom checkpoints and actual PCB datasets for safer image builds; for a real-data checkpoint stored securely on authorized infrastructure, configure BOARDGUARD_MODEL appropriately. Review Ultralytics licensing before public distribution.

## Troubleshooting

- Password missing: the hosted wrapper deliberately exits if BOARDGUARD_DEMO_PASSWORD is missing or shorter than 16 characters.
- Health check fails: set /healthz and deploy again.
- No open ports: confirm app is started using deploy:app bound to 0.0.0.0, not python run.py (which binds locally).
- Memory limit/exit 137: do not install AI requirements on free; reduce input sizes or upgrade.
- Model not configured: expected for Option A. Option B requires models/demo.pt tracked in Git.
- Lost history: the free service's filesystem is ephemeral. Do not treat it as durable storage.
- The code does not isolate individual users' results, provide user registration, or implement full rate limiting; use only trusted viewers and synthetic demo data. Even with shared password, avoid proprietary or private images. A fully public uploader needs proper authorization and quotas.

Docs: https://render.com/docs/deploy-fastapi ; https://render.com/docs/free ; https://render.com/docs/docker ; https://render.com/pricing
