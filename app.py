import os
import secrets
from datetime import datetime
from markupsafe import escape
from flask import Flask, request, redirect, url_for, session, flash, render_template_string, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix
import sqlite3
DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL:
    import psycopg
    from psycopg.rows import dict_row
    from psycopg import errors as pg_errors

    def db():
        class PgConnection:
            def __init__(self):
                self.conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
            def __enter__(self):
                self.conn.__enter__()
                return self
            def __exit__(self, *args):
                try:
                    return self.conn.__exit__(*args)
                finally:
                    self.conn.close()
            def execute(self, query, params=()):
                return self.conn.execute(query.replace("?", "%s"), params)
        return PgConnection()
else:
    def db():
        con = sqlite3.connect(os.environ.get("DATABASE_PATH", "/tmp/around_brantford.db"))
        con.row_factory = sqlite3.Row
        return con

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "temporary-testing-only-change-before-public-launch")
app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "locallaunch519@gmail.com").lower()

def init():
    with db() as c:
        if DATABASE_URL:
            c.execute("CREATE TABLE IF NOT EXISTS users(id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, admin INTEGER DEFAULT 0)")
            c.execute("CREATE TABLE IF NOT EXISTS posts(id BIGSERIAL PRIMARY KEY, user_id BIGINT, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, location TEXT DEFAULT '', event_date TEXT DEFAULT '', created TEXT NOT NULL, approved INTEGER DEFAULT 0)")
            c.execute("CREATE TABLE IF NOT EXISTS businesses(id BIGSERIAL PRIMARY KEY, user_id BIGINT, name TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL, contact TEXT DEFAULT '', created TEXT NOT NULL, approved INTEGER DEFAULT 0)")
            c.execute("CREATE TABLE IF NOT EXISTS advertiser_leads(id BIGSERIAL PRIMARY KEY, business TEXT NOT NULL, contact_name TEXT NOT NULL, email TEXT NOT NULL, message TEXT DEFAULT '', created TEXT NOT NULL)")
        else:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, admin INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, user_id INTEGER, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, location TEXT DEFAULT '', event_date TEXT DEFAULT '', created TEXT NOT NULL, approved INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS businesses(id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL, contact TEXT DEFAULT '', created TEXT NOT NULL, approved INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS advertiser_leads(id INTEGER PRIMARY KEY, business TEXT NOT NULL, contact_name TEXT NOT NULL, email TEXT NOT NULL, message TEXT DEFAULT '', created TEXT NOT NULL);
            """)

init()
BASE = """
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ title }} | Around Brantford</title>
<style>
:root{--ink:#17251f;--green:#174b38;--lime:#c8e2a0;--cream:#f6f4ed;--muted:#68746d;--line:#e2e6df}*{box-sizing:border-box}body{margin:0;background:var(--cream);color:var(--ink);font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}a{color:inherit}header{background:var(--green);color:white;padding:15px max(5vw,20px);display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap}.brand{font-weight:850;letter-spacing:.04em;text-decoration:none;font-size:1.1rem}.brand small{display:block;color:var(--lime);font-size:.68rem;letter-spacing:.13em}nav{display:flex;gap:17px;flex-wrap:wrap}nav a{font-size:.9rem;text-decoration:none;color:#f4f7f2}.wrap{width:min(1080px,90%);margin:auto}.hero{padding:65px 0 52px;background:linear-gradient(120deg,#e6eddf,#f6f4ed)}.eyebrow{color:var(--green);font-weight:800;letter-spacing:.12em;text-transform:uppercase;font-size:.76rem}.hero h1{font-size:clamp(2.3rem,6vw,4.6rem);line-height:1.03;max-width:760px;margin:13px 0}.hero p{max-width:650px;color:#4f5e55;font-size:1.12rem}.btn{display:inline-block;background:var(--green);color:white;text-decoration:none;padding:11px 17px;border-radius:7px;font-weight:700;border:0;cursor:pointer}.btn.alt{background:white;color:var(--green);border:1px solid var(--line)}.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:23px}.section{padding:38px 0}.section h2{font-size:1.8rem;margin:0 0 5px}.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin-top:20px}.card{background:white;border:1px solid var(--line);border-radius:12px;padding:20px}.card h3{margin:0 0 6px}.ad{border:1px dashed #a9b5aa;border-radius:10px;padding:22px;text-align:center;color:#647168;background:#fbfcf8;margin:24px 0}.tag{display:inline-block;background:#edf3e8;color:var(--green);border-radius:20px;padding:3px 9px;font-size:.75rem;font-weight:700}.form{max-width:650px;background:white;border:1px solid var(--line);padding:24px;border-radius:12px;margin:30px auto}.form label{display:block;font-weight:700;margin:13px 0 5px}input,textarea,select{width:100%;padding:12px;border:1px solid #cbd4cc;border-radius:7px;font:inherit}textarea{min-height:140px}footer{margin-top:45px;background:#142a20;color:#e8eee8;padding:28px 0}footer a{color:var(--lime)}.flash{background:#fff4d8;padding:10px 14px;border-radius:7px;margin:14px 0}.post{white-space:pre-wrap}.split{display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}@media(max-width:560px){header{align-items:flex-start}nav{gap:10px}.hero{padding:44px 0}}
</style></head><body><header><a class="brand" href="/">AROUND BRANTFORD<small>POWERED BY LOCALLAUNCH</small></a><nav><a href="/stories">Stories</a><a href="/events">Events</a><a href="/directory">Businesses</a><a href="/submit">Submit</a><a href="/advertise">Advertise</a>{% if user %}<a href="/account">Account</a>{% if admin %}<a href="/admin">Admin</a>{% endif %}<a href="/logout">Log out</a>{% else %}<a href="/login">Log in</a>{% endif %}</nav></header><main class="wrap">{% for m in get_flashed_messages() %}<div class="flash">{{m}}</div>{% endfor %}{{ content|safe }}</main><footer><div class="wrap"><b>Around Brantford</b> — Powered by LocalLaunch<br><span class="muted">A community space for the people, places and happenings around Brantford.</span><p><a href="/advertise">Promote your business</a> · <a href="mailto:locallaunch519@gmail.com">Contact</a></p><small>Community submissions are reviewed before publication. Sponsored placements will be clearly labelled.</small></div></footer></body></html>
"""
def page(title, content):
    import secrets
    u=session.get("user")
    session.setdefault("csrf_token", secrets.token_urlsafe(32))
    return render_template_string(BASE,title=title,content=content,user=u.get("name") if u else None,admin=u.get("admin",False) if u else False)
def current():
    return session.get("user")

@app.before_request
def ensure_csrf():
    session.setdefault("csrf_token", secrets.token_urlsafe(32))

@app.before_request
def protect_posts():
    if request.method == "POST":
        token = session.get("csrf_token")
        supplied = request.form.get("csrf_token", "")
        if not token or not supplied or token != supplied:
            abort(400)
def need_login():
    if not current():
        flash("Please log in to continue.")
        return False
    return True

@app.route("/")
def home():
    with db() as c:
        stories=c.execute("SELECT * FROM posts WHERE approved=1 AND kind='story' ORDER BY id DESC LIMIT 4").fetchall()
        events=c.execute("SELECT * FROM posts WHERE approved=1 AND kind='event' ORDER BY event_date,id LIMIT 4").fetchall()
        businesses=c.execute("SELECT * FROM businesses WHERE approved=1 ORDER BY id DESC LIMIT 4").fetchall()
    content=render_template_string("""
    <section class="hero"><div class="eyebrow">Your community. Your stories.</div><h1>Discover what’s happening around Brantford.</h1><p>Local stories, upcoming events and businesses worth knowing — all in one place. Built to bring our community closer.</p><div class="actions"><a class="btn" href="/events">Explore local events</a><a class="btn alt" href="/directory">Find a business</a></div></section>
    <div class="ad"><b>LOCAL BUSINESS ADVERTISING</b><br>Put your business in front of the community. <a href="/advertise">Learn about advertising →</a></div>
    <section class="section"><div class="split"><div><h2>Local stories</h2><div class="muted">What matters to the people who live here.</div></div><a href="/stories">All stories →</a></div><div class="grid">{% for p in stories %}<article class="card"><span class="tag">COMMUNITY STORY</span><h3>{{p.title}}</h3><p class="muted">{{p.body[:150]}}{% if p.body|length>150 %}…{% endif %}</p></article>{% else %}<div class="card"><h3>Help tell the story of our community.</h3><p>Be the first to submit a local story for review.</p><a href="/submit" class="btn">Submit a story</a></div>{% endfor %}</div></section>
    <section class="section"><div class="split"><div><h2>Coming up</h2><div class="muted">Events submitted by the community.</div></div><a href="/events">All events →</a></div><div class="grid">{% for p in events %}<article class="card"><span class="tag">EVENT</span><h3>{{p.title}}</h3><p>{{p.event_date or 'Date to be announced'}}{% if p.location %} · {{p.location}}{% endif %}</p><p class="muted">{{p.body[:130]}}</p></article>{% else %}<div class="card"><h3>Know about a local event?</h3><p>Share it with Brantford. Submissions are reviewed before they appear.</p><a class="btn" href="/submit?kind=event">Add an event</a></div>{% endfor %}</div></section>
    <section class="section"><div class="split"><div><h2>Local businesses</h2><div class="muted">Discover the businesses that make our area.</div></div><a href="/directory">Browse directory →</a></div><div class="grid">{% for b in businesses %}<article class="card"><span class="tag">{{b.category}}</span><h3>{{b.name}}</h3><p class="muted">{{b.description[:140]}}</p></article>{% else %}<div class="card"><h3>Own a local business?</h3><p>Get listed in the community directory.</p><a class="btn" href="/submit?kind=business">Submit a listing</a></div>{% endfor %}</div></section>
    """,stories=stories,events=events,businesses=businesses)
    return page("Home",content)

@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); pw=request.form.get("password","")
        if not name or "@" not in email or len(pw)<8: flash("Enter your name, a valid email and a password of at least 8 characters.")
        else:
            try:
                with db() as c:
                    admin_token=request.form.get("admin_token", "")
                    has_admin=c.execute("SELECT COUNT(*) AS n FROM users WHERE admin=1").fetchone()["n"] > 0
                    admin=int(email==ADMIN_EMAIL and not has_admin and admin_token and admin_token==os.environ.get("ADMIN_BOOTSTRAP_TOKEN", ""))
                    cur=c.execute("INSERT INTO users(name,email,password,admin) VALUES(?,?,?,?) RETURNING id",(name,email,generate_password_hash(pw),admin))
                    session["user"]={"id":cur.fetchone()["id"],"name":name,"admin":bool(admin)}
                flash("Account created. Welcome!")
                return redirect("/")
            except (sqlite3.IntegrityError, pg_errors.UniqueViolation if DATABASE_URL else sqlite3.IntegrityError): flash("That email is already registered. Please log in.")
    return page("Create account",render_template_string(FORM,heading="Create your account",fields='<label>Your name</label><input name="name" required><label>Email</label><input name="email" type="email" required><label>Password (8 characters minimum)</label><input name="password" type="password" minlength="8" required><label>Administrator setup code (only for the site owner)</label><input name="admin_token" type="password" autocomplete="off">',button="Create account",action="/register")+ '<p style="text-align:center">Already a member? <a href="/login">Log in</a>.</p>')
FORM='<form class="form" method="post"><input type="hidden" name="csrf_token" value="{{session.get(\'csrf_token\', \'\')}}"><h2>{{heading}}</h2>{{fields|safe}}<p><button class="btn">{{button}}</button></p></form>'
@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower(); pw=request.form.get("password","")
        with db() as c: u=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if u and check_password_hash(u["password"],pw):
            session["user"]={"id":u["id"],"name":u["name"],"admin":bool(u["admin"])}; return redirect("/")
        flash("Email or password was not recognised.")
    return page("Log in",render_template_string(FORM,heading="Welcome back",fields='<label>Email</label><input name="email" type="email" required><label>Password</label><input name="password" type="password" required>',button="Log in")+ '<p style="text-align:center">New here? <a href="/register">Create an account</a>.</p>')
@app.route("/logout")
def logout(): session.clear(); return redirect("/")
@app.route("/account")
def account():
    if not need_login(): return redirect("/login")
    return page("Account",f'<section class="section"><h2>Welcome, {current()["name"]}</h2><p>You can submit stories, events and business listings. Every submission is reviewed before it appears publicly.</p><a class="btn" href="/submit">Make a submission</a></section>')
@app.route("/submit",methods=["GET","POST"])
def submit():
    if not need_login(): return redirect("/login")
    kind=request.args.get("kind","story")
    if request.method=="POST":
        kind=request.form.get("kind","story"); title=request.form.get("title","").strip(); body=request.form.get("body","").strip(); loc=request.form.get("location","").strip(); date=request.form.get("event_date","")
        if kind=="business":
            name=title; category=request.form.get("category","Other"); contact=request.form.get("contact","")
            if name and body:
                with db() as c:c.execute("INSERT INTO businesses(user_id,name,category,description,contact,created) VALUES(?,?,?,?,?,?)",(current()["id"],name,category,body,contact,datetime.utcnow().isoformat()))
                flash("Business listing submitted for review."); return redirect("/account")
        elif title and body and kind in ("story","event"):
            with db() as c:c.execute("INSERT INTO posts(user_id,kind,title,body,location,event_date,created) VALUES(?,?,?,?,?,?,?)",(current()["id"],kind,title,body,loc,date,datetime.utcnow().isoformat()))
            flash("Submission received. It will be reviewed before publication."); return redirect("/account")
        flash("Please complete the required fields.")
    business=kind=="business"
    fields=f'<input type="hidden" name="kind" value="{kind}"><label>{"Business name" if business else "Title"}</label><input name="title" required>'
    if business: fields+='<label>Category</label><select name="category"><option>Retail</option><option>Food & drink</option><option>Home services</option><option>Professional services</option><option>Automotive</option><option>Health & wellness</option><option>Other</option></select>'
    fields+='<label>Description</label><textarea name="body" required></textarea>'
    if kind=="event": fields+='<label>Date</label><input name="event_date" type="date"><label>Location</label><input name="location">'
    if business: fields+='<label>Public contact details (optional)</label><input name="contact">'
    return page("Submit",render_template_string(FORM,heading="Submit for community review",fields=fields,button="Send for review")+ '<p class="muted" style="text-align:center">Nothing is published automatically. A site moderator reviews every submission.</p>')
@app.route("/stories")
def stories():
    with db() as c:
        rows=c.execute("SELECT * FROM posts WHERE approved=1 AND kind='story' ORDER BY id DESC").fetchall()
    html=render_template_string("""
    <section class="section"><h2>Community stories</h2><p class="muted">Stories from around Brantford.</p><div class="grid">
    {% for r in rows %}<article class="card"><h3>{{r.title}}</h3><p class="post">{{r.body}}</p></article>{% else %}<p>No stories have been published yet. <a href="/submit">Share one.</a></p>{% endfor %}
    </div></section>""",rows=rows)
    return page("Stories",html)

@app.route("/events")
def events():
    with db() as c:
        rows=c.execute("SELECT * FROM posts WHERE approved=1 AND kind='event' ORDER BY event_date,id").fetchall()
    html=render_template_string("""
    <section class="section"><h2>Local events</h2><p class="muted">Community-submitted events. Check with organisers before travelling.</p><div class="grid">
    {% for r in rows %}<article class="card"><span class="tag">EVENT</span><h3>{{r.title}}</h3><b>{{r.event_date or "Date not supplied"}}</b><p>{{r.location}}</p><p class="post">{{r.body}}</p></article>{% else %}<p>No events have been published yet. <a href="/submit?kind=event">Add one for review.</a></p>{% endfor %}
    </div></section>""",rows=rows)
    return page("Events",html)

@app.route("/directory")
def directory():
    with db() as c:
        rows=c.execute("SELECT * FROM businesses WHERE approved=1 ORDER BY name").fetchall()
    html=render_template_string("""
    <section class="section"><h2>Business directory</h2><p class="muted">Discover local businesses and services.</p><div class="grid">
    {% for r in rows %}<article class="card"><span class="tag">{{r.category}}</span><h3>{{r.name}}</h3><p>{{r.description}}</p>{% if r.contact %}<p>{{r.contact}}</p>{% endif %}</article>{% else %}<p>The directory is just getting started. <a href="/submit?kind=business">Suggest a business listing.</a></p>{% endfor %}
    </div></section>""",rows=rows)
    return page("Directory",html)

@app.route("/advertise", methods=["GET", "POST"])
def advertise():
    if request.method == "POST":
        business = request.form.get("business", "").strip()
        contact_name = request.form.get("contact_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        message = request.form.get("message", "").strip()
        if not business or not contact_name or "@" not in email:
            flash("Please enter your business, name and a valid email address.")
        else:
            with db() as c:
                c.execute("INSERT INTO advertiser_leads(business,contact_name,email,message,created) VALUES(?,?,?,?,?)",
                          (business,contact_name,email,message,datetime.utcnow().isoformat()))
            flash("Thanks! Your advertising enquiry has been received. We will follow up by email.")
            return redirect("/advertise")
    html=render_template_string("""
    <section class="section"><div class="eyebrow">Support local. Reach local.</div><h2>Put your business in front of Brantford.</h2>
    <p class="muted">We're welcoming a small first group of local business partners while Around Brantford grows its audience. This is an early-stage community platform, so we do not promise a specific number of views or customers.</p>
    <div class="grid">
      <article class="card"><span class="tag">FOUNDING PARTNER</span><h3>$39 / month</h3><p>One featured business listing in our local directory, a short business description and contact details, plus a link to your website or social page.</p></article>
      <article class="card"><h3>Sponsored promotion</h3><p>Ask about a clearly labelled sponsored post or community promotion. We'll confirm availability and price before anything is published.</p></article>
      <article class="card"><h3>Community listing</h3><p>Submit a basic business listing for editorial review at no charge. Paid placement is optional and never required.</p></article>
    </div>
    <p class="muted">Monthly founding rate is an introductory offer, subject to confirmation by email. No guaranteed reach or sales. Cancel future months by emailing us before the next billing date. Applicable taxes extra.</p>
    <form class="form" method="post"><h2>Ask about advertising</h2>
      <label>Business name</label><input name="business" required maxlength="120">
      <label>Your name</label><input name="contact_name" required maxlength="100">
      <label>Email</label><input name="email" type="email" required maxlength="254">
      <label>What would you like to promote? (optional)</label><textarea name="message" maxlength="1500"></textarea>
      <p><button class="btn">Send enquiry</button></p>
    </form>
    <p class="muted">Prefer email? <a href="mailto:locallaunch519@gmail.com">locallaunch519@gmail.com</a>. All paid placements will be clearly labelled.</p></section>
    """)
    return page("Advertise",html)

@app.route("/admin")
def admin():
    if not current() or not current().get("admin"): abort(403)
    with db() as c:
        posts=c.execute("SELECT * FROM posts WHERE approved=0 ORDER BY id").fetchall()
        businesses=c.execute("SELECT * FROM businesses WHERE approved=0 ORDER BY id").fetchall()
        leads=c.execute("SELECT * FROM advertiser_leads ORDER BY id DESC").fetchall()
    items=''.join(render_template_string('<article class="card"><span class="tag">{{r.kind.upper()}}</span><h3>{{r.title}}</h3><p>{{r.body}}</p><form method="post" action="/moderate/post/{{r.id}}"><input type="hidden" name="csrf_token" value="{{token}}"><button class="btn">Approve</button> <button class="btn alt" name="reject" value="1">Reject</button></form></article>',r=r,token=session.get("csrf_token")) for r in posts)
    items+=''.join(render_template_string('<article class="card"><span class="tag">BUSINESS</span><h3>{{r.name}}</h3><p>{{r.category}} · {{r.description}}</p><form method="post" action="/moderate/business/{{r.id}}"><input type="hidden" name="csrf_token" value="{{token}}"><button class="btn">Approve</button> <button class="btn alt" name="reject" value="1">Reject</button></form></article>',r=r,token=session.get("csrf_token")) for r in businesses)
    lead_html=''.join(render_template_string('<article class="card"><span class="tag">ADVERTISING ENQUIRY</span><h3>{{r.business}}</h3><p>{{r.contact_name}} · {{r.email}}</p><p>{{r.message}}</p><small>{{r.created}}</small></article>',r=r) for r in leads)
    return page("Moderation",'<section class="section"><h2>Moderation queue</h2><p>Review submissions before they go public.</p><div class="grid">'+(items or '<p>No pending submissions.</p>')+'</div><h2 style="margin-top:36px">Advertising enquiries</h2><div class="grid">'+(lead_html or '<p>No advertising enquiries yet.</p>')+'</div></section>')
@app.route("/moderate/<kind>/<int:item_id>",methods=["POST"])
def moderate(kind,item_id):
    if not current() or not current().get("admin"): abort(403)
    table="posts" if kind=="post" else "businesses" if kind=="business" else None
    if not table: abort(404)
    with db() as c:
        if request.form.get("reject"): c.execute(f"DELETE FROM {table} WHERE id=?",(item_id,))
        else: c.execute(f"UPDATE {table} SET approved=1 WHERE id=?",(item_id,))
    return redirect("/admin")
@app.errorhandler(403)
def forbidden(e): return page("Access denied","<section class='section'><h2>Access denied</h2><p>This area is for site administrators.</p></section>"),403

if __name__=="__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
