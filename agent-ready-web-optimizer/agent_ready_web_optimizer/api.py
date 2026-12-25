"""FastAPI app: interactive Web UI, audit/generate APIs, Agent Dual Interface."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from agent_ready_web_optimizer.agent_interface import AgentExecuteRequest, AgentHost
from agent_ready_web_optimizer.auditor import audit_site
from agent_ready_web_optimizer.fetch import fixture_payload
from agent_ready_web_optimizer.generator import generate_artifacts
from agent_ready_web_optimizer.models import AuditInput, GenerateRequestMeta

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
STATIC = ROOT / "static"
SAMPLES = {
    "dental": "good_site",
    "agency": "agency_site",
    "poor": "poor_site",
}

app = FastAPI(
    title="Agent-Ready Web Optimizer",
    version="0.1.0",
    description=(
        "Audit Agent-Native readiness for small-business websites and demonstrate "
        "scoped Agent Identity & Permissions."
    ),
)
agent_host = AgentHost()


class AuditBody(BaseModel):
    html: str = ""
    robots_txt: str = ""
    llms_txt: str = ""
    llms_full_txt: str = ""
    sitemap_xml: str = ""
    url: str | None = None
    base_url: str = "https://example.com"
    sample: str | None = Field(
        default=None,
        description="Load a built-in sample: dental | agency | poor",
    )
    fetch_live: bool = False


class GenerateBody(BaseModel):
    html: str = ""
    sample: str | None = None
    site_name: str = "Example Site"
    site_url: str = "https://example.com"
    description: str = ""
    contact_email: str = "hello@example.com"
    optional_sections: list[str] = Field(default_factory=list)


def _load_sample(name: str) -> AuditInput:
    key = SAMPLES.get(name, name)
    if not (FIXTURES / key).is_dir():
        raise HTTPException(status_code=404, detail=f"Unknown sample '{name}'.")
    return fixture_payload(key, FIXTURES)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "agent-ready-web-optimizer",
        "samples": list(SAMPLES.keys()),
        "provenance_entries": len(agent_host.provenance),
    }


@app.get("/", response_class=HTMLResponse)
def ui() -> FileResponse:
    path = STATIC / "index.html"
    if not path.is_file():
        raise HTTPException(status_code=500, detail="UI file missing.")
    return FileResponse(path, media_type="text/html; charset=utf-8")


@app.get("/samples/{name}")
def get_sample(name: str) -> dict[str, Any]:
    payload = _load_sample(name)
    return {
        "sample": name,
        "note": "Example fixture data for a fictional small business — not a real client.",
        "payload": payload.model_dump(),
    }


@app.post("/audit")
def post_audit(body: AuditBody) -> dict[str, Any]:
    if body.sample:
        data = _load_sample(body.sample)
    elif body.fetch_live and body.url:
        from agent_ready_web_optimizer.fetch import fetch_audit_input

        try:
            data = fetch_audit_input(body.url)
        except Exception as exc:  # noqa: BLE001 — surface fetch errors cleanly
            raise HTTPException(status_code=400, detail=f"Live fetch failed: {exc}") from exc
    else:
        data = AuditInput(
            html=body.html,
            robots_txt=body.robots_txt,
            llms_txt=body.llms_txt,
            llms_full_txt=body.llms_full_txt,
            sitemap_xml=body.sitemap_xml,
            url=body.url,
            base_url=body.base_url,
        )
    report = audit_site(data)
    return {
        "report": report.model_dump(),
        "markdown": report.to_markdown(),
        "note": "Scores are deterministic from the provided content.",
    }


@app.post("/generate")
def post_generate(body: GenerateBody) -> dict[str, Any]:
    html = body.html
    site_name = body.site_name
    site_url = body.site_url
    description = body.description
    contact_email = body.contact_email
    if body.sample:
        sample = _load_sample(body.sample)
        html = html or sample.html
        if body.sample == "dental":
            site_name = site_name if site_name != "Example Site" else "Northbridge Dental"
            site_url = site_url if site_url != "https://example.com" else "https://northbridge-dental.example"
            contact_email = (
                contact_email
                if contact_email != "hello@example.com"
                else "hello@northbridge-dental.example"
            )
        elif body.sample == "agency":
            site_name = site_name if site_name != "Example Site" else "Cedar Lane Agency"
            site_url = site_url if site_url != "https://example.com" else "https://cedarlane.example"
            contact_email = (
                contact_email
                if contact_email != "hello@example.com"
                else "hello@cedarlane.example"
            )
    meta = GenerateRequestMeta(
        site_name=site_name,
        site_url=site_url,
        description=description,
        contact_email=contact_email,
        optional_sections=body.optional_sections,
    )
    artifacts = generate_artifacts(html, meta)
    return artifacts.model_dump()


@app.get("/agent/manifest")
def agent_manifest() -> dict[str, Any]:
    return agent_host.manifest()


@app.post("/agent/execute")
def agent_execute(body: AgentExecuteRequest) -> JSONResponse:
    status, payload = agent_host.execute(body)
    return JSONResponse(status_code=status, content=payload)


@app.get("/agent/provenance")
def agent_provenance() -> dict[str, Any]:
    return {
        "entries": agent_host.provenance_list(),
        "note": "Provenance log for demo agent calls (in-memory; resets on restart).",
    }


@app.get("/download/{kind}")
def download_stub() -> Response:
    """Placeholder route documented in UI; downloads are client-side blobs."""
    return Response(status_code=204)
