import os, html, secrets
from datetime import datetime, timezone
from urllib.parse import quote
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, String, Text, DateTime, ForeignKey, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, relationship
from pwdlib import PasswordHash

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./around_brantford.db")
if DATABASE_URL.startswith("postgres://"): DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"): DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
password_hash = PasswordHash.recommended()

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="member")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
class Submission(Base):
    __tablename__ = "submissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    title: Mapped[str] = mapped_column(String(180))
    body: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(String(180), default="")
    event_date: Mapped[str] = mapped_column(String(80), default="")
    contact: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    author = relationship("User")
Base.metadata.create_all(engine)

def seed_admin():
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email or len(password) < 12: return
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            db.add(User(email=email, name="Site administrator", password=password_hash.hash(password), role="admin"))
            db.commit()
seed_admin()

app = FastAPI(title="Around Brantford")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET", "CHANGE-THIS-BEFORE-DEPLOYMENT"), same_site="lax", https_only=os.getenv("COOKIE_SECURE", "0") == "1")
app.mount("/static", StaticFiles(directory="static"), name="static")

def esc(value): return html.escape(str(value or ""), quote=True)
def page(title, body, user=None):
    who = (f'<span class="welcome">Hi, {esc(user.name)}</span> ' + ('<a href="/admin">Admin</a> ' if user.role == "admin" else '') + '<a href="/logout">Log out</a>') if user else '<a href="/login">Log in</a> <a class="nav-cta" href="/register">Join free</a>'
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="Stories, events, businesses and community life around Brantford, Ontario."><title>{esc(title)} · Around Brantford</title><link rel="stylesheet" href="/static/site.css"></head><body><header><a class="brand" href="/"><span class="brand-mark">AB</span><span>AROUND <b>BRANTFORD</b><small>POWERED BY LOCALLAUNCH</small></span></a><nav><a href="/stories">Stories</a><a href="/events">Events</a><a href="/directory">Directory</a><a href="/submit">Contribute</a><a href="/advertise">Advertise</a>{who}</nav></header><main>{body}</main><footer><div><b>AROUND BRANTFORD</b><p>Your community. Your stories. Your place to belong.</p></div><div><a href="/about">About</a><a href="/guidelines">Community guidelines</a><a href="mailto:locallaunch519@gmail.com">Contact</a></div><small>© 2026 Around Brantford · Powered by LocalLaunch</small></footer></body></html>""")

def current_user(request, db):
    uid = request.session.get("uid")
    return db.get(User, uid) if uid else None

def cards(items):
    if not items: return '<div class="empty"><b>Nothing published here yet.</b><p>Be the first to contribute something useful to the community.</p><a class="button" href="/submit">Submit something</a></div>'
    out = ""
    for item in items:
        label = "Event" if item.kind == "event" else ("Business" if item.kind == "business" else "Community story")
        out += f'<article class="card"><span class="eyebrow">{label}</span><h3>{esc(item.title)}</h3><p>{esc(item.body[:260])}</p><div class="meta">{esc(item.location)} {("· "+esc(item.event_date)) if item.event_date else ""}</div></article>'
    return out

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    with SessionLocal() as db:
        user = current_user(request, db)
        latest = list(db.scalars(select(Submission).where(Submission.status=="approved").order_by(Submission.created_at.desc()).limit(6)))
        body = f"""<section class="hero"><div class="hero-copy"><span class="eyebrow light">THE COMMUNITY HUB FOR BRANTFORD & AREA</span><h1>There’s more happening <em>around here.</em></h1><p>Discover local stories, find something to do, support neighbourhood businesses and help tell the story of our community.</p><div class="actions"><a class="button" href="/events">Explore events</a><a class="button secondary" href="/submit">Share with the community</a></div></div><div class="hero-art"><div class="sun"></div><div class="river"></div><div class="town">BRANTFORD <span>·</span> BRANT COUNTY <span>·</span> PARIS <span>·</span> ST. GEORGE</div></div></section><section class="ad-band"><span>LOCAL BUSINESS?</span><b>Put your name in front of the community.</b><a href="/advertise">Explore advertising →</a></section><section class="section"><div class="section-head"><div><span class="eyebrow">WHAT’S HAPPENING</span><h2>Fresh from around town</h2></div><a href="/stories">See all stories →</a></div><div class="cards">{cards(latest)}</div></section><section class="feature-grid"><a href="/stories"><span>01 / COMMUNITY</span><h3>Local stories</h3><p>People, places, ideas and the things that make this area home.</p></a><a href="/events"><span>02 / WHAT’S ON</span><h3>Events calendar</h3><p>Find markets, fundraisers, live music, family activities and more.</p></a><a href="/directory"><span>03 / SHOP LOCAL</span><h3>Business directory</h3><p>Discover independent shops, services and local favourites.</p></a></section><section class="join"><div><span class="eyebrow light">THIS IS YOUR COMMUNITY TOO</span><h2>Got a story? An event? A local business?</h2><p>Create a free account and send it our way. Every submission is reviewed before publication.</p></div><a class="button" href="/register">Become a contributor</a></section>"""
        return page("Home", body, user)

def listing(request, kind, title, intro):
    with SessionLocal() as db:
        user = current_user(request, db)
        items = list(db.scalars(select(Submission).where(Submission.kind==kind, Submission.status=="approved").order_by(Submission.created_at.desc())))
        body = f'<section class="page-intro"><span class="eyebrow">AROUND BRANTFORD</span><h1>{title}</h1><p>{intro}</p><a class="button" href="/submit">Submit {kind}</a></section><section class="cards">{cards(items)}</section>'
        return page(title, body, user)
@app.get("/stories", response_class=HTMLResponse)
def stories(request: Request): return listing(request, "story", "Local stories", "Community voices, local history, neighbourhood projects and good news.")
@app.get("/events", response_class=HTMLResponse)
def events(request: Request): return listing(request, "event", "Events around here", "Find your next outing, or let the community know what you’re organizing.")
@app.get("/directory", response_class=HTMLResponse)
def directory(request: Request): return listing(request, "business", "Local business directory", "Discover and support businesses serving Brantford and surrounding communities.")

@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    with SessionLocal() as db:
        return page("Create account", '<section class="form-wrap"><span class="eyebrow">JOIN THE COMMUNITY</span><h1>Create your free account</h1><form method="post" action="/register"><label>Your name<input name="name" maxlength="120" required></label><label>Email<input type="email" name="email" maxlength="255" required></label><label>Password<input type="password" name="password" minlength="12" required><small>Use at least 12 characters.</small></label><button class="button">Create account</button></form><p>Already a member? <a href="/login">Log in</a></p></section>', current_user(request, db))
@app.post("/register")
def register(name: str=Form(...), email: str=Form(...), password: str=Form(...)):
    email=email.strip().lower()
    if len(password)<12 or len(name.strip())<1: raise HTTPException(400, "Use a name and a password of at least 12 characters.")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email==email)): raise HTTPException(409, "An account with that email already exists.")
        user=User(name=name.strip(), email=email, password=password_hash.hash(password))
        db.add(user); db.commit()
        response=RedirectResponse("/", 303); response.set_cookie("notice","Account created. Welcome!", httponly=True, samesite="lax"); return response
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    with SessionLocal() as db: return page("Log in", '<section class="form-wrap"><span class="eyebrow">WELCOME BACK</span><h1>Log in</h1><form method="post" action="/login"><label>Email<input type="email" name="email" required></label><label>Password<input type="password" name="password" required></label><button class="button">Log in</button></form><p><a href="/register">Create an account</a></p></section>', current_user(request, db))
@app.post("/login")
def login(request: Request, email: str=Form(...), password: str=Form(...)):
    with SessionLocal() as db:
        user=db.scalar(select(User).where(User.email==email.strip().lower()))
        if not user or not password_hash.verify(password, user.password): raise HTTPException(401, "Email or password is incorrect.")
        request.session.clear(); request.session["uid"]=user.id
        return RedirectResponse("/", 303)
@app.get("/logout")
def logout(request: Request):
    request.session.clear(); return RedirectResponse("/", 303)

@app.get("/submit", response_class=HTMLResponse)
def submit_page(request: Request):
    with SessionLocal() as db:
        user=current_user(request, db)
        if not user: return RedirectResponse("/login", 303)
        body='<section class="form-wrap wide"><span class="eyebrow">CONTRIBUTE</span><h1>Share something with Brantford</h1><p>Submissions are reviewed by our editors before appearing publicly. Please only submit information you have permission to share.</p><form method="post" action="/submit"><label>What are you submitting?<select name="kind"><option value="story">Community story</option><option value="event">Event</option><option value="business">Business listing</option></select></label><label>Title<input name="title" maxlength="180" required></label><label>Description<textarea name="body" rows="7" maxlength="8000" required></textarea></label><label>Location / venue (optional)<input name="location" maxlength="180"></label><label>Event date (if applicable)<input name="event_date" maxlength="80" placeholder="e.g. Saturday, May 16, 2027"></label><label>Public contact information (optional)<input name="contact" maxlength="255"></label><button class="button">Send for review</button></form></section>'
        return page("Submit", body, user)
@app.post("/submit")
def submit(request: Request, kind: str=Form(...), title: str=Form(...), body: str=Form(...), location: str=Form(""), event_date: str=Form(""), contact: str=Form("")):
    if kind not in {"story","event","business"}: raise HTTPException(400,"Invalid submission type.")
    with SessionLocal() as db:
        user=current_user(request, db)
        if not user: return RedirectResponse("/login",303)
        item=Submission(kind=kind,title=title.strip()[:180],body=body.strip()[:8000],location=location.strip()[:180],event_date=event_date.strip()[:80],contact=contact.strip()[:255],author_id=user.id)
        db.add(item); db.commit()
        return page("Submission received", '<section class="form-wrap"><h1>Thanks for contributing.</h1><p>Your submission is in the review queue. It will not appear publicly until approved.</p><a class="button" href="/">Back home</a></section>', user)

@app.get("/admin", response_class=HTMLResponse)
def admin(request: Request):
    with SessionLocal() as db:
        user=current_user(request, db)
        if not user or user.role!="admin": raise HTTPException(403,"Administrator access required.")
        pending=list(db.scalars(select(Submission).where(Submission.status=="pending").order_by(Submission.created_at)))
        rows=""
        for item in pending:
            rows+=f'<article class="card"><span class="eyebrow">{esc(item.kind)} · {esc(item.author.email)}</span><h3>{esc(item.title)}</h3><p>{esc(item.body)}</p><div class="meta">{esc(item.location)} · {esc(item.event_date)}</div><div class="actions"><form method="post" action="/admin/{item.id}/approve"><button class="button">Approve</button></form><form method="post" action="/admin/{item.id}/reject"><button class="button danger">Reject</button></form></div></article>'
        return page("Moderation", f'<section class="page-intro"><span class="eyebrow">CONTROL ROOM</span><h1>Review submissions</h1><p>{len(pending)} awaiting review.</p></section><section class="cards">{rows or "<p>No pending submissions.</p>"}</section>', user)
def moderate(request, item_id, status):
    with SessionLocal() as db:
        user=current_user(request, db)
        if not user or user.role!="admin": raise HTTPException(403,"Administrator access required.")
        item=db.get(Submission,item_id)
        if not item: raise HTTPException(404,"Submission not found.")
        item.status=status; db.commit()
        return RedirectResponse("/admin",303)
@app.post("/admin/{item_id}/approve")
def approve(request: Request,item_id:int): return moderate(request,item_id,"approved")
@app.post("/admin/{item_id}/reject")
def reject(request: Request,item_id:int): return moderate(request,item_id,"rejected")

@app.get("/advertise", response_class=HTMLResponse)
def advertise(request: Request):
    with SessionLocal() as db:
        user=current_user(request,db)
        body='<section class="page-intro"><span class="eyebrow">SUPPORT LOCAL. REACH LOCAL.</span><h1>Advertise around Brantford.</h1><p>We are building a useful community destination for local residents and businesses. Advertising opportunities are being prepared.</p><div class="notice">Advertising inventory and pricing are not yet available. No audience or reach figures are being claimed.</div><a class="button" href="mailto:locallaunch519@gmail.com?subject=Around%20Brantford%20advertising">Ask about advertising</a></section>'
        return page("Advertise",body,user)
@app.get("/about", response_class=HTMLResponse)
def about(request: Request):
    with SessionLocal() as db: return page("About", '<section class="page-intro"><h1>A place for the community.</h1><p>Around Brantford is an independent community platform being developed by LocalLaunch to help residents discover local stories, events and businesses.</p></section>',current_user(request,db))
@app.get("/guidelines", response_class=HTMLResponse)
def guidelines(request: Request):
    with SessionLocal() as db: return page("Community guidelines", '<section class="page-intro"><h1>Community guidelines</h1><p>Be accurate, respectful and relevant. Do not post private information, harassment, hate, illegal offers, spam or content you do not have rights to share. Submissions are reviewed and may be edited for clarity or declined. Event details and business claims may be checked before publication.</p></section>',current_user(request,db))
@app.get("/health")
def health(): return {"status":"ok"}
