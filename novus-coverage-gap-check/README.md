# Novus Group - The Coverage Gap Check

Single file lead magnet app with a small Flask wrapper so it can run as a real
service rather than as a file on a laptop.

## Deploy on Render

Build command:

    pip install -r requirements.txt

Start command:

    gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 60

Health check path: `/healthz`
Root directory: leave blank if this folder is the repo root.

If you connect the repo with `render.yaml` in it, Render reads both commands
from the blueprint and you do not type them at all.

## Environment variables

| Key | Needed | What it does |
| --- | --- | --- |
| `ADMIN_KEY` | yes | Guards the lead exports. Let Render generate it. |
| `RESEND_API_KEY` | optional | Turns on lead emails. Without it the page says nothing is emailed. |
| `LEAD_TO` | optional | Where lead notifications go. Defaults to info@navvai.com. |
| `DATA_DIR` | optional | Set to `/var/data` and add a Render disk mounted there to keep leads across deploys. |

## Where the leads land

1. A `LEAD` line in the Render log. Works on the free plan, always.
2. `data/leads.json`. Permanent only with a disk mounted at `DATA_DIR`.
3. Email via Resend, on a background thread, only if the key is set.

## Getting the leads out

    https://YOUR-APP.onrender.com/api/leads.csv?key=ADMIN_KEY
    https://YOUR-APP.onrender.com/api/leads.json?key=ADMIN_KEY

## Run it locally

    pip install -r requirements.txt
    python app.py
    # http://localhost:5000

## Honesty switch

The page calls `/api/config` on load. Served by this app it reads Live build and
says the details reached the team. Opened as a bare file it reads Demo preview
and says nothing was sent anywhere. Same file either way, no edit between them.
