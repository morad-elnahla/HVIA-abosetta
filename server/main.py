from datetime import date

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import auth, db, demo, reports
from .analytics import Period
from .etl import PIPELINE
from .repository import snapshot

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
dist = db.ROOT / "web" / "dist"


@app.middleware("http")
async def headers(request: Request, call_next):
    if request.method not in ("GET", "HEAD") and (
        request.headers.get("x-abo-setta") != "1"
        or request.headers.get("sec-fetch-site") == "cross-site"
    ):
        return JSONResponse({"detail": "Forbidden"}, 403)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    if not db.DEMO:
        with db.engine.connect() as c:
            user = c.scalar(select(db.users.c.id).limit(1))
            if db.SHOWCASE and (not user or not demo.has_seed(c)):
                raise HTTPException(503, "Showcase needs initialization")
    return {"ok": True}


app.post("/api/login")(auth.login)
app.post("/api/logout")(auth.logout)


@app.get("/api/session")
def session(user: str = Depends(auth.authenticated)):
    return {"user": user}


def period(start: date | None = None, end: date | None = None, branch: str = ""):
    if db.DEMO:
        raise HTTPException(404)
    snap = snapshot(db.engine)
    if not snap:
        raise HTTPException(404)
    if db.SHOWCASE and (snap.run.id != demo.digest() or not snap.run.audit.get("synthetic")):
        raise HTTPException(503, "Incorrect showcase dataset")
    if snap.run.audit.get("pipeline") != PIPELINE:
        raise HTTPException(503, "Refresh warehouse using the original backup")
    return Period(snap, start, end, branch)


api = APIRouter(prefix="/api", dependencies=[Depends(auth.authenticated)])


@api.get("/report")
def report(p: Period = Depends(period)):
    return p.overview()


@api.get("/views/{name}")
def view(name: str, p: Period = Depends(period)):
    handler = {
        "sales": reports.sales,
        "customers": reports.people,
        "suppliers": lambda p: reports.people(p, True),
        "inventory": reports.stock,
        "kpis": reports.indicators,
        "forecast": reports.forecast,
        "quality": reports.quality,
    }.get(name)
    if not handler:
        raise HTTPException(404)
    return handler(p)


app.include_router(api)
if (dist / "assets").exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"))


@app.get("/{path:path}")
def website(path: str):
    if path == "api" or path.startswith("api/") or ("." in path and path != "mark.svg"):
        raise HTTPException(404)
    file = dist / ("mark.svg" if path == "mark.svg" else "index.html")
    if not file.is_file():
        raise HTTPException(404)
    return FileResponse(file)
