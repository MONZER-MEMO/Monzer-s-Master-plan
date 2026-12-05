#!/usr/bin/env python3
"""Collect released lessons from the teachers' public pages into lessons.json.

Runs from GitHub Actions once a day (and by hand from the Actions tab).
Only public endpoints, no logins. Existing entries in lessons.json are kept:
this script only adds lessons that are not there yet.
"""
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

# 3rd secondary (Thanaweya Amma) ids on Ednuva
EDNUVA_CLASSROOM = "c3d6f97f-a475-4792-8570-d9a0632301bb"   # الصف الثالث الثانوي 2027
EDNUVA_TEACHER = "2deb3e22-537c-4520-8974-6349e0b171ea"     # Dr. Nasser El Batal (chemistry)

FADY_LEVEL = 6                                              # الثالث الثانوي
ENGLISHAWY_PLAN = "500659"                                  # تالتة ثانوي 2027 - الترم الأول

SUBJECT_ORDER = ["Physics", "Chemistry", "Math", "Arabic", "English"]


def http(url, data=None):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def http_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", "replace")


def physics_nawar():
    """Nawar Academy's public feed: 8 showcase lectures of the 3rd stage."""
    d = http("https://api.nawaracademy.com/api/randomlecture")
    out = []
    for x in d.get("data", []):
        if str(x.get("stage")) not in ("3", "3.0"):
            continue
        title = (x.get("title") or "").strip()
        m = re.search(r"session\s*(\d+)", title, re.I)
        ch = x.get("chapter")
        chapter = None
        if isinstance(ch, dict):
            chapter = ch.get("name") or ch.get("title")
        elif ch:
            chapter = str(ch)
        words = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6"}
        chnum = None
        for text in (title, str(chapter or "")):
            m2 = re.search(r"ch(?:apter)?\s*(\d+|one|two|three|four|five|six)", text, re.I)
            if m2:
                chnum = words.get(m2.group(1).lower(), m2.group(1))
                break
        label = "Physics"
        if chnum:
            label += " Ch.%s" % chnum
        if m:
            label += " · Session %s" % m.group(1)
        else:
            label += " · " + title
        # the built-in plan already schedules Ch.1 sessions 7-8 and Ch.2 sessions 1-4
        if chnum == "1" and m and int(m.group(1)) >= 7:
            continue
        if chnum == "2" and m and int(m.group(1)) <= 4:
            continue
        out.append({
            "id": "phy-nawar-%s" % x["id"],
            "title": label,
            "subject": "Physics",
            "dur": 120,
            "mod": ("Chapter %s" % chnum) if chnum else "General",
        })
    return out


def chemistry_ednuva():
    """Ednuva's public lecture feed, narrowed to his classroom and teacher."""
    d = http("https://api.ednuva.com/v1/lectures", {"pagination": {"page": 1, "per_page": 100}})
    out = []
    for x in d.get("data", []):
        if x.get("classroom_id") != EDNUVA_CLASSROOM or x.get("teacher_id") != EDNUVA_TEACHER:
            continue
        dur = x.get("duration")
        out.append({
            "id": "chem-edn-%s" % x["id"],
            "title": "Chemistry · " + (x.get("title") or "").strip(),
            "subject": "Chemistry",
            "dur": int(dur) if dur else 120,
            "mod": "Lectures",
        })
    return out


def math_fady():
    d = http("https://admin.mrfadynabil.com/api/show-level-online-courses/%d" % FADY_LEVEL)
    out = []
    for cat in (d.get("data") or {}).get("categories", []):
        cname = (cat.get("category") or {}).get("name") or "Math"
        for c in cat.get("courses", []):
            a = c.get("attributes") or {}
            name = (a.get("name") or "").strip()
            if not name:
                continue
            out.append({
                "id": "math-fady-%s" % c.get("id"),
                "title": "Math · %s · %s" % (cname, name),
                "subject": "Math",
                "dur": 110,
                "mod": cname,
            })
    return out


def english_englishawy():
    d = http("https://api.mrenglishawy.com/contents/getCourseContent",
             {"scope": "month", "id": int(ENGLISHAWY_PLAN)})
    out = []
    seen_titles = set()
    for c in (d.get("data") or {}).get("contents", []):
        title = (c.get("title") or "").strip()
        if not title:
            continue
        # two lectures can share a title (same wording in two units); keep them distinct
        if title.lower() in seen_titles:
            extra = (c.get("description") or "").strip()
            if extra:
                title = "%s (%s)" % (title, extra[:60])
        seen_titles.add(title.lower())
        dur = 60
        m = re.match(r"^(\d+):(\d\d):(\d\d)$", c.get("duration") or "")
        if m:
            dur = int(m.group(1)) * 60 + int(m.group(2))
        out.append({
            "id": "eng-engy-%s" % c.get("id"),
            "title": "English · " + title,
            "subject": "English",
            "dur": max(30, min(dur, 240)),
            "mod": "Term 1",
        })
    return out


def arabic_bassthalk():
    """Bassthalk's public course page for 3rd secondary Arabic (course 1730).

    The page sits behind Cloudflare, so a plain HTTP client is usually answered
    with a challenge page instead of the course. This source is optional: when it
    is blocked the daily job stays green and keeps the lessons already listed.
    """
    html = http_text("https://bassthalk.com/course/1730")
    if "المحاضرة" not in html:
        raise RuntimeError("blocked: Cloudflare challenge page (needs a browser)")
    out = []
    seen = set()
    for m in re.finditer(r"الـ?محاضرة\s+ال(ـ)?(أولى|ثانية|ثالثة|رابعة|خامسة|سادسة|سابعة|ثامنة|تاسعة|عاشرة|حادية عشرة|ثانية عشرة)", html):
        t = " ".join(m.group(0).split())
        if t in seen:
            continue
        seen.add(t)
        n = len(out) + 1
        out.append({
            "id": "ara-bass-%d" % n,
            "title": "Arabic · %s" % t,
            "subject": "Arabic",
            "dur": 120,
            "mod": "Bassthalk · Term 1",
        })
    return out


# (label, collector, required) - an optional source that is blocked stays quiet
SOURCES = [
    ("Physics (Nawar Academy)", physics_nawar, True),
    ("Chemistry (Ednuva)", chemistry_ednuva, True),
    ("Math (Mr. Fady Nabil)", math_fady, True),
    ("English (Mr. El-Englishawy)", english_englishawy, True),
    ("Arabic (Bassthalk)", arabic_bassthalk, False),
]


def main(path="lessons.json"):
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except Exception:
        doc = {}
    existing = doc.get("lessons") or []
    known = {l.get("id") for l in existing if l.get("id")}

    status = {}
    added = 0
    required_failed = False
    for name, fn, required in SOURCES:
        try:
            found = fn()
        except Exception as e:  # a broken source must not stop the others
            status[name] = ("failed: %s" if required else "skipped: %s") % e
            print("source failed:", name, e, file=sys.stderr)
            if required:
                required_failed = True
            continue
        new_here = 0
        for l in found:
            if l["id"] in known:
                continue
            existing.append(l)
            known.add(l["id"])
            new_here += 1
        added += new_here
        status[name] = "%d found, %d new" % (len(found), new_here)

    if added == 0 and existing:
        print("nothing new today (%d lessons already listed)" % len(existing))
        print("sources:", status)
        if required_failed:
            sys.exit(1)
        return

    existing.sort(key=lambda l: (SUBJECT_ORDER.index(l["subject"]) if l.get("subject") in SUBJECT_ORDER else 99,
                                 l.get("title", "")))
    doc = {
        "updated": date.today().isoformat(),
        "how_to_add": "Add one object per newly released lesson to the lessons array. id must be unique. subject must be one of: Physics, Chemistry, Math, Arabic, English. dur is minutes. split=true turns the lesson into two tasks (concept + homework).",
        "sources": status,
        "lessons": existing,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    counts = {}
    for l in existing:
        counts[l.get("subject")] = counts.get(l.get("subject"), 0) + 1
    print("added %d new lessons, total %d" % (added, len(existing)))
    print("per subject:", counts)
    print("sources:", status)
    # a red run in the Actions tab is how a broken source gets noticed
    if required_failed:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "lessons.json")
