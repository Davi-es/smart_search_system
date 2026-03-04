# Deploy To Render

## 1) Push Project To GitHub
- Create a GitHub repo.
- Push this project (without `venv/` and local SQLite DB).

## 2) Create Render Web Service
- In Render dashboard: `New +` -> `Web Service`.
- Connect your GitHub repo.
- Render should auto-detect settings from `render.yaml`.

If you configure manually, use:
- Build Command: `pip install -r requirements.txt`
- Start Command: `bash ./start.sh`

## 3) Add Environment Variables
In Render -> Service -> `Environment`:
- `SECRET_KEY` = any strong random string
- `DATABASE_URL` = your managed PostgreSQL connection URL

Note:
- `config.py` already converts `postgres://` to `postgresql://` for SQLAlchemy.

## 4) Database Migration
Migrations are now automatic on every start via `start.sh`:

```bash
flask --app app:create_app db upgrade
```

So you usually do not need to run manual migration commands in Render Shell.
Only use shell manually if troubleshooting.

## 5) Uploads Warning
This app writes uploads to `static/uploads/`.
On free hosting, local disk is ephemeral, so uploaded files may be lost after restart/redeploy.

For persistent files, move uploads to object storage (e.g., Cloudinary, S3, Supabase Storage).

## 6) Open Your Live URL
- Render will provide a `https://...onrender.com` URL once deployment succeeds.
