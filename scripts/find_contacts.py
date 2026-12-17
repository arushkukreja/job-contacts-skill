#!/usr/bin/env python3
"""Find hiring-post evidence, likely managers/team and recruiter links for a job.

Uses only the Serper API (Google results). Needs SERPER_API_KEY in the environment.
Usage:
  python3 find_contacts.py --company Intuit --title "Staff Fraud and Risk Analyst" \
      --team "Fraud Policy consumer lending money movement" [--out result.json]
  python3 find_contacts.py --selftest      # offline check of the labeling rules
Never prints or stores the key.
"""
import argparse, json, os, re, ssl, sys, urllib.parse, urllib.request

_CTX = None
STOP = {"a", "an", "the", "of", "and", "at", "for", "in", "to", "&", "-"}
MGR_WORDS = ("head", "director", "group manager", "senior manager", "manager", "vp", "lead", "chief")

def norm(s):
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"\bsr\.?\b", "senior", s)
    return re.sub(r"[^a-z0-9 ]", " ", s)

def title_words(title):
    return [w for w in norm(title).split() if w not in STOP]

def _ctx():
    # python.org builds on macOS ship without CA certs; fall back to the system bundle
    for cafile in (None, "/etc/ssl/cert.pem"):
        try:
            return ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()
        except OSError:
            continue
    return ssl.create_default_context()

def serper(q, key, num=10):
    req = urllib.request.Request(
        "https://google.serper.dev/search",
        data=json.dumps({"q": q, "num": num}).encode(),
        headers={"X-API-KEY": key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30, context=_CTX) as r:
        return json.load(r).get("organic", [])

def is_post(link):
    return "linkedin.com/posts/" in link or "linkedin.com/feed/update" in link or "linkedin.com/pulse/" in link

def is_profile(link):
    return re.search(r"linkedin\.com/in/", link) is not None

def post_date(url):
    """LinkedIn activity ids embed the post time (id >> 22 = epoch ms)."""
    import datetime
    m = re.search(r"activity-(\d{18,20})", url)
    if not m:
        return ""
    return datetime.datetime.fromtimestamp((int(m.group(1)) >> 22) / 1000, datetime.timezone.utc).strftime("%Y-%m-%d")

def label_post(item, company, title):
    text = norm(item.get("title", "") + " " + item.get("snippet", ""))
    if norm(company).strip() not in text:
        return None
    words = title_words(title)
    hit = [w for w in words if f" {w} " in f" {text} "]
    author = re.split(r"\s+(?:on LinkedIn|\||- )", item.get("title", ""))[0].strip()
    slug = re.search(r"linkedin\.com/posts/([a-z0-9-]+?)_", item.get("link", ""), re.I)
    if slug:  # the URL names the real author
        author = " ".join(w.capitalize() for w in slug.group(1).split("-") if not re.fullmatch(r"[0-9a-f]{6,}", w))
    status = "Confirmed" if len(hit) == len(words) else "Related"
    return {"status": status, "matched": f"{len(hit)}/{len(words)}", "author": author,
            "quote": item.get("snippet", "")[:200], "date": post_date(item["link"]) or item.get("date", ""), "url": item["link"]}

def label_person(item, company):
    text = item.get("title", "") + " " + item.get("snippet", "")
    if norm(company).strip() not in norm(text):
        return None  # snippet does not name the company: drop
    name, _, rest = item.get("title", "").partition(" - ")
    role = rest.split(" - ")[0] if rest else ""
    tl = (role + " " + item.get("snippet", "")).lower()
    kind = "manager?" if any(w in tl for w in MGR_WORDS) else "team"
    ended = re.search(re.escape(company) + r"[^.\n]{0,40}\.\s*[A-Z][a-z]{2} \d{4} - ([A-Z][a-z]{2} \d{4})", text)
    if ended and "Present" not in text[ended.start():ended.end() + 12]:
        kind = "possibly_former"
    return {"name": name.strip(), "headline": rest.strip(), "kind": kind, "status": "Unclear",
            "url": item["link"], "note": ("snippet shows the role ended " + ended.group(1) + "; likely left") if kind == "possibly_former" else "may have left, check the profile"}

PATTERNS = {"first.last": "{f}.{l}", "first": "{f}", "flast": "{f0}{l}", "firstlast": "{f}{l}", "first_last": "{f}_{l}"}

def email_guesses(name, domain, order):
    """Pattern guesses only. NEVER verified: Google Workspace and similar domains accept any address."""
    parts = re.sub(r",.*$", "", name).split()
    parts = [re.sub(r"[^a-z]", "", w.lower()) for w in parts if re.sub(r"[^A-Za-z]", "", w)]
    if len(parts) < 2 or len(parts[-1]) < 2:
        return []   # initial-only surnames give no honest guess
    f, l = parts[0], parts[-1]
    out = []
    for key in order:
        out.append(PATTERNS[key].format(f=f, l=l, f0=f[0]) + "@" + domain)
    return out

def run(company, title, team, key, domain=None, order=("first.last", "first", "flast")):
    q_post = [f'{company} hiring {title} post', f'{company} {team} hiring {title}']
    q_people = [f'"{company}" {team}', f'"{company}" Head OR Director OR VP {team}']
    posts, people, seen = [], [], set()
    for q in q_post:
        for it in serper(f"site:linkedin.com {q}", key):
            if is_post(it["link"]) and it["link"] not in seen:
                seen.add(it["link"]); p = label_post(it, company, title)
                if p: posts.append(p)
    for q in q_people:
        for it in serper(f"site:linkedin.com/in {q}", key):
            if is_profile(it["link"]) and it["link"] not in seen:
                seen.add(it["link"]); p = label_person(it, company)
                if p: people.append(p)
    posts.sort(key=lambda p: p["status"] != "Confirmed")
    if domain:
        for p in people:
            p["email_guesses"] = email_guesses(p["name"], domain, order)
            p["email_status"] = "Guess (unverified)"
    c = urllib.parse.quote(company)
    return {
        "company": company, "job": title,
        "overall": "Confirmed" if any(p["status"] == "Confirmed" for p in posts) else "Unclear",
        "posts": posts, "managers": [p for p in people if p["kind"] == "manager?"][:4],
        "possibly_former": [p for p in people if p["kind"] == "possibly_former"][:3],
        "team": [p for p in people if p["kind"] == "team"][:3],
        "recruiter_links": [
            f"https://www.linkedin.com/search/results/people/?keywords={c}%20recruiter%20{urllib.parse.quote(team.split()[0] if team else '')}",
            "https://www.google.com/search?q=" + urllib.parse.quote(f'site:linkedin.com/in "{company}" recruiter'),
        ],
        "searches_used": len(q_post) + len(q_people),
    }

def load_env_key():
    """Fallback: read SERPER_API_KEY=... from <skill dir>/.env (file is chmod 600, never printed)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
    try:
        for line in open(path):
            k, _, v = line.strip().partition("=")
            if k == "SERPER_API_KEY" and v.strip().strip('"\''):
                return v.strip().strip('"\'')
    except OSError:
        pass
    return None

def selftest():
    posts = [
        {"title": "Dana Test on LinkedIn: We're hiring", "link": "https://www.linkedin.com/posts/x-1",
         "snippet": "We're hiring a Sr. Staff Fraud & Risk Analyst at Intuit! ATO, money movement.", "date": "2 weeks ago"},
        {"title": "Raj on LinkedIn: team news", "link": "https://www.linkedin.com/posts/x-2",
         "snippet": "Intuit is hiring data analysts across teams.", "date": "1mo"},
        {"title": "Sam on LinkedIn", "link": "https://www.linkedin.com/posts/x-3",
         "snippet": "Hiring a Staff Fraud and Risk Analyst at Acme!", "date": ""},
    ]
    a = label_post(posts[0], "Intuit", "Staff Fraud and Risk Analyst")
    b = label_post(posts[1], "Intuit", "Staff Fraud and Risk Analyst")
    c = label_post(posts[2], "Intuit", "Staff Fraud and Risk Analyst")
    assert a and a["status"] == "Confirmed" and a["author"] == "Dana Test", a
    assert b and b["status"] == "Related", b
    assert c is None, c  # other company dropped
    m = label_person({"title": "Alex Example - Group Manager, Fraud Account Risk Strategy - Intuit", "link": "https://www.linkedin.com/in/x",
                      "snippet": "Intuit"}, "Intuit")
    assert m and m["kind"] == "manager?", m
    assert label_person({"title": "Pat - Analyst - Braze", "link": "https://www.linkedin.com/in/y", "snippet": "Braze"}, "Intuit") is None
    assert email_guesses("Jordan Sample, CFE, CFCS, MSA", "x.com", ("first.last", "flast")) == ["jordan.sample@x.com", "jsample@x.com"]
    assert email_guesses("Madonna", "x.com", ("first",)) == []
    assert post_date("https://www.linkedin.com/posts/x-activity-7533527124129861632-r_3G") == "2026-12-01"
    print("selftest ok")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--company"); ap.add_argument("--title"); ap.add_argument("--team", default="")
    ap.add_argument("--domain", help="company email domain, enables pattern-based email guesses")
    ap.add_argument("--pattern", default="first.last,first,flast")
    ap.add_argument("--out"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest(); sys.exit(0)
    _CTX = ssl.create_default_context(cafile="/etc/ssl/cert.pem") if os.path.exists("/etc/ssl/cert.pem") else ssl.create_default_context()
    key = os.environ.get("SERPER_API_KEY") or load_env_key()
    if not (a.company and a.title): ap.error("--company and --title are required")
    if not key: sys.exit("No key found. Put SERPER_API_KEY=... in ~/.claude/skills/job-contacts/.env (free key from serper.dev).")
    res = run(a.company, a.title, a.team, key, a.domain, tuple(a.pattern.split(",")))
    out = json.dumps(res, indent=2)
    open(a.out, "w").write(out) if a.out else print(out)
