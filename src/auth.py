"""Login: nothing in the app can be opened without it."""
import os
import secrets
import time
from pathlib import Path

from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

PASS_FILE = os.getenv("PASS_FILE", Path(__file__).parent.parent / ".pass")
SESSION_SECONDS = 8 * 60 * 60
sessions = {}                       # token -> (username, time it expires)
failures = []                       # times of recent wrong passwords


class Login(BaseModel):
    username: str
    password: str


def read_users():
    """Read "username:password" lines from the .pass file."""
    try:
        lines = Path(PASS_FILE).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return {}                   # no file means nobody can log in
    return dict(line.strip().split(":", 1) for line in lines
                if ":" in line and not line.startswith("#"))


def current_user(request):
    user, expires = sessions.get(request.cookies.get("session"), (None, 0))
    return user if expires > time.time() else None


def protect(app):
    @app.middleware("http")
    async def require_login(request: Request, call_next):
        # runs before EVERY request, including /docs
        if request.url.path == "/login":
            return await call_next(request)
        if current_user(request):
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        if request.url.path == "/":
            return RedirectResponse("/login")
        return JSONResponse({"detail": "Please log in"}, status_code=401)

    @app.get("/login")
    def login_page():
        return FileResponse(Path(__file__).parent / "static" / "login.html")

    @app.post("/login")
    def login(form: Login):
        now = time.time()
        failures[:] = [t for t in failures if now - t < 60]
        if len(failures) >= 18:
            return JSONResponse({"detail": "Too many tries. Wait a minute."}, status_code=429)
        password = read_users().get(form.username)
        if password is None or not secrets.compare_digest(form.password.encode(), password.encode()):
            failures.append(now)
            return JSONResponse({"detail": "Wrong username or password"}, status_code=401)
        token = secrets.token_urlsafe(32)
        sessions[token] = (form.username, now + SESSION_SECONDS)
        response = JSONResponse({"ok": True})
        response.set_cookie("session", token, max_age=SESSION_SECONDS, httponly=True, samesite="strict")
        return response

    @app.get("/session")
    def session(request: Request):
        return {"user": current_user(request)}

    @app.post("/logout")
    def logout(request: Request):
        sessions.pop(request.cookies.get("session"), None)
        response = JSONResponse({"ok": True})
        response.delete_cookie("session")
        return response
