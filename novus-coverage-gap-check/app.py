"""
Novus Group - The Coverage Gap Check
Flask wrapper around the single file build in static/index.html.

Leads land in three places on purpose so none of them is a single point of failure:
  1. a LEAD line in the Render log  (survives the free plan, always works)
  2. data/leads.json                (permanent only with a Render disk + DATA_DIR)
  3. email via Resend               (only if RESEND_API_KEY is set)

The page asks /api/config what is switched on before it claims anything.
"""

import json
import os
import threading
from datetime import datetime, timezone

import requests
from flask import Flask, Response, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static", static_url_path="")

ADMIN_KEY = os.environ.get("ADMIN_KEY", "")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
LEAD_TO = os.environ.get("LEAD_TO", "info@navvai.com")
LEAD_FROM = os.environ.get("LEAD_FROM", "Navvai <info@navvai.com>")
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
LEADS_PATH = os.path.join(DATA_DIR, "leads.json")

FIELDS = [
    "date", "first", "last", "email", "company", "lane", "seat",
    "verdict", "weakest", "weakest_score", "overall", "gaps",
    "channels_uncovered", "cost_year", "hours_year", "currency",
    "supplier", "markets", "sponsorship", "volume_month", "goal", "first_move", "fit",
]


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_leads():
    try:
        with open(LEADS_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return []


def _write_lead(lead):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        leads = _read_leads()
        leads.append(lead)
        with open(LEADS_PATH, "w", encoding="utf-8") as fh:
            json.dump(leads, fh, ensure_ascii=False, indent=1)
    except Exception as exc:  # storage is best effort, never block the page
        print("LEAD-STORE-FAILED " + str(exc), flush=True)


def _email_lead(lead):
    if not RESEND_API_KEY:
        return
    rows = "".join(
        "<tr><td style='padding:4px 10px 4px 0;color:#61708F'>%s</td>"
        "<td style='padding:4px 0'><b>%s</b></td></tr>" % (k, lead.get(k, ""))
        for k in FIELDS
    )
    html = (
        "<div style='font-family:Segoe UI,Arial,sans-serif;color:#0C1F4B'>"
        "<h2 style='margin:0 0 4px'>Coverage Gap Check completed</h2>"
        "<p style='color:#61708F;margin:0 0 14px'>%s at %s</p>"
        "<table style='font-size:14px'>%s</table></div>"
        % (lead.get("first", "") + " " + lead.get("last", ""), lead.get("company", ""), rows)
    )
    try:
        requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": "Bearer " + RESEND_API_KEY,
                     "Content-Type": "application/json"},
            json={"from": LEAD_FROM, "to": [LEAD_TO],
                  "subject": "Coverage Gap Check - %s (%s)" % (lead.get("company", ""), lead.get("verdict", "")),
                  "html": html},
            timeout=15,
        )
    except Exception as exc:
        print("LEAD-EMAIL-FAILED " + str(exc), flush=True)


@app.route("/")
def home():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/healthz")
def healthz():
    return "ok", 200


@app.route("/api/config")
def config():
    """The page asks this before it says anything about what happens to the data."""
    return jsonify({
        "live": True,
        "email": bool(RESEND_API_KEY),
        "stored": True,
    })


@app.route("/api/lead", methods=["POST"])
def lead():
    data = request.get_json(silent=True) or {}
    lead = {k: data.get(k, "") for k in FIELDS}
    lead["date"] = _now()
    lead["ua"] = request.headers.get("User-Agent", "")[:180]
    print("LEAD " + json.dumps(lead, ensure_ascii=False), flush=True)
    _write_lead(lead)
    threading.Thread(target=_email_lead, args=(lead,), daemon=True).start()
    return jsonify({"ok": True})


def _authed():
    return ADMIN_KEY and request.args.get("key") == ADMIN_KEY


@app.route("/api/leads.json")
def leads_json():
    if not _authed():
        return jsonify({"error": "key required"}), 401
    return jsonify(_read_leads())


@app.route("/api/leads.csv")
def leads_csv():
    if not _authed():
        return Response("key required", status=401, mimetype="text/plain")
    rows = [",".join(FIELDS)]
    for lead in _read_leads():
        rows.append(",".join('"%s"' % str(lead.get(k, "")).replace('"', "'") for k in FIELDS))
    return Response("\n".join(rows), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=coverage-gap-check-leads.csv"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
