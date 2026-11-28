"""Backend: starts H agent cancel sessions and exposes live progress to the UI.

Run:  .venv/bin/uvicorn server:app --reload --port 8000

A background thread per job polls H every few seconds and keeps the state in
memory, so the UI can poll *us* as often as it likes without eating H's
rate limit (free tier is small).
"""
import os
import re
import threading
import time

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from hai_agents import Client
from pydantic import BaseModel

load_dotenv()

SITE = "https://justcancel-gym.vercel.app"
AGENT = "h/web-surfer-pro"
POLL_SECONDS = 5
FINAL_STATUSES = {"completed", "failed", "timed_out", "interrupted"}

# service id -> display info + the credentials the agent should use.
# (A real product would keep logins in H Vaults, never in plain text.)
SERVICES = {
    "ironpulse": {
        "name": "IronPulse Gym",
        "url": SITE,
        "email": "demo@ironpulse.test",
        "password": "gym1234",
    }
}


def build_task(svc: dict) -> str:
    return f"""Cancel my {svc['name']} membership.

Go to {svc['url']} and log in with email {svc['email']} and password {svc['password']}.
The site uses dark patterns to make cancelling hard: the cancel option is hidden
behind small, low-contrast links, and it offers discounts and big "keep" buttons.
Do NOT accept any discount offer and do NOT click any "keep my membership" button.
Find the small link that actually ends the membership, answer any survey with any
reason, and confirm the cancellation. Stop once you see the final confirmation page.
End your answer with a line of exactly this form: REFERENCE: <the cancellation reference shown>"""


app = FastAPI(title="Just Cancel It")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
client = Client()
jobs: dict[str, dict] = {}


class CancelRequest(BaseModel):
    service: str = "ironpulse"


def _new_job(session_id: str, service: str) -> dict:
    return {
        "id": session_id,
        "service": service,
        "status": "running",
        "steps": 0,
        "feed": [],  # [{"kind": "thought"|"action", "text": str}]
        "screenshots": [],  # H image URLs, newest last
        "answer": None,
        "reference": None,
        "cancelled": False,
        "error": None,
        "started_at": time.time(),
    }


def _ingest(job: dict, events: list, seen: int) -> int:
    """Turn raw H events into UI-friendly fields. Returns the new 'seen' count."""
    for e in events[seen:]:
        d = e.model_dump().get("data") or {}
        kind = d.get("kind")
        if kind == "policy_event":
            text = (d.get("content") or d.get("reasoning_content") or "").strip()
            if text:
                job["feed"].append({"kind": "thought", "text": text[:400]})
        elif kind == "tool_result":
            req = d.get("tool_req") or {}
            name = req.get("tool_name")
            if name and name not in ("answer",):
                job["feed"].append({"kind": "action", "text": f"{name} {req.get('args') or ''}"[:200]})
        elif kind == "observation_event":
            img = d.get("image") or {}
            if img.get("source"):
                job["screenshots"].append(img["source"])
        elif kind == "answer_event":
            job["answer"] = d.get("answer")
    return len(events)


def _watch(job: dict) -> None:
    """Background poller for one job."""
    seen = 0
    while True:
        try:
            st = client.sessions.get_session_status(job["id"])
            events = client.sessions.list_session_events(job["id"], size=100, sort="timestamp").items
            seen = _ingest(job, events, seen)
            job["steps"] = st.steps or 0
            if st.status in FINAL_STATUSES:
                answer = job["answer"] or ""
                m = re.search(r"\bCXL-[A-Z0-9]{4,}\b", answer)
                job["reference"] = m.group(0) if m else None
                job["cancelled"] = bool(m) and st.status == "completed"
                job["status"] = "done" if job["cancelled"] else "failed"
                if not job["cancelled"]:
                    job["error"] = (answer or "Agent finished without a cancellation reference")[:500]
                return
        except Exception as exc:  # rate limit, network blip: back off and keep going
            job["error"] = f"poll error (retrying): {exc}"[:200]
            time.sleep(POLL_SECONDS * 2)
        time.sleep(POLL_SECONDS)


@app.post("/cancel")
def start_cancel(req: CancelRequest):
    svc = SERVICES.get(req.service)
    if not svc:
        raise HTTPException(404, f"unknown service {req.service!r}")
    session = client.sessions.create_session(agent=AGENT, messages=build_task(svc))
    job = _new_job(session.id, req.service)
    jobs[session.id] = job
    threading.Thread(target=_watch, args=(job,), daemon=True).start()
    return {"id": session.id}


@app.get("/cancel/{job_id}")
def get_cancel(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "unknown job")
    return {
        **{k: v for k, v in job.items() if k != "screenshots"},
        "screenshot_count": len(job["screenshots"]),
        "elapsed": round(time.time() - job["started_at"]),
    }


@app.get("/cancel/{job_id}/screenshot")
def latest_screenshot(job_id: str, n: int = -1):
    """Proxy a screenshot: H's image URLs need our API key, so the browser can't fetch them directly."""
    job = jobs.get(job_id)
    if not job or not job["screenshots"]:
        raise HTTPException(404, "no screenshot yet")
    try:
        url = job["screenshots"][n]
    except IndexError:
        raise HTTPException(404, "no such screenshot")
    r = httpx.get(url, headers={"Authorization": f"Bearer {os.environ['HAI_API_KEY']}"}, timeout=20, follow_redirects=True)
    if r.status_code != 200:
        raise HTTPException(502, f"screenshot fetch failed: {r.status_code}")
    return Response(r.content, media_type=r.headers.get("content-type", "image/png"))


@app.get("/")
def root():
    return {"ok": True, "services": {k: v["name"] for k, v in SERVICES.items()}}
