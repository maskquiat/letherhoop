"""One tidy, honest "last confirmed" label per listing.

A label is a month ("Dec 2026"), a season ("Summer 2026", "2026-27 season") or a year, and never a future date.
If the proof is a published future date, the most we can say is that we saw it on the day we looked.
"""
import datetime as dt
import re

M = "jan feb mar apr may jun jul aug sep oct nov dec".split()
ABBR = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
SEASON_END = {"winter": 2, "spring": 6, "summer": 8, "fall": 11, "autumn": 11}


def tidy(raw, seen=None):
    """raw: the text on file. seen: the date we looked (YYYY-MM-DD), used when the proof is a future date."""
    s = re.sub(r"\s+", " ", str(raw or "")).strip()
    if not s:
        return ""
    looked = dt.date.fromisoformat(seen) if seen else dt.date.today()
    now = (looked.year, looked.month)
    here = f"{ABBR[looked.month - 1]} {looked.year}"
    low = s.lower().replace("–", "-").replace("—", "-")
    # When a page was checked is not proof a program ran, so set those dates aside if there is anything better.
    core = re.sub(r"\(?\b(?:site|page|pages|website|town page|checked|check|updated|retrieved|accessed|as of|current at|current as of)\b[^;,()]*?"
                  r"(?:20\d\d-\d\d(?:-\d\d)?|" + MON + r"\s*(?:\d{1,2},?\s*)?20\d\d)\)?", " ", low)
    core = re.sub(r"\b(?:no|not|without)\b[^;,()]*", " ", core)  # "no 2026-27 proof found" is not proof
    core = re.sub(r"[^;,()]*\b(?:to be announced|tba|tbd)\b", " ", core)
    core = re.sub(r"\blist(?:ed|ing)\b[^;,()]*?" + MON + r"\s*(?:\d{1,2},?\s*)?" + str(looked.year) + r"\b", " ", core)
    for text in ([core, low] if core != low else [low]):
        got, future, rest = [], False, text
        def take(pat, fn):
            nonlocal rest, future
            for m in re.finditer(pat, rest):
                r = fn(m)
                if r:
                    (y, mo), label = r
                    if (y, mo) > now:
                        future = True
                    else:
                        got.append(((y, mo), label))
            rest = re.sub(pat, " ", rest)
        mon = lambda y, mo: ((y, mo), f"{ABBR[mo - 1]} {y}") if 1 <= mo <= 12 else None
        def span(m):
            a = int(m[1]); b = int(m[2]) if len(m[2]) == 4 else a // 100 * 100 + int(m[2])
            if b != a + 1:
                return None
            # a season under way counts as this month
            return ((min((b, 3), now) if (a, 10) <= now else (a, 10)), f"{a}-{b % 100:02d} season")
        take(r"\b(20\d\d)-(0[1-9]|1[0-2])-\d\d\b", lambda m: mon(int(m[1]), int(m[2])))
        take(r"\b(20\d\d)\s*[-/]\s*(20\d\d|\d\d)\b(?!-\d)", lambda m: span(m) or (mon(int(m[1]), int(m[2])) if len(m[2]) == 2 else None))
        take(MON + r"\s*\d{1,2}(?:\s*-\s*(?:" + MON + r"\s*)?\d{1,2})?,?\s+(20\d\d)\b", lambda m: mon(int(m[3]), M.index((m[2] or m[1])[:3]) + 1))
        take(MON + r"(?:\s*[-/]\s*" + MON + r")?,?\s+(20\d\d)\b", lambda m: mon(int(m[3]), M.index((m[2] or m[1])[:3]) + 1))
        def season(m):
            n, y = (m[1], int(m[2])) if m[1] else (m[4], int(m[3]))
            n = "fall" if n == "autumn" else n
            start = {"winter": 1, "spring": 3, "summer": 6, "fall": 9}[n]
            if (y, start) > now:
                return (y, start), ""
            return min((y, SEASON_END[n]), now), f"{n.title()} {y}"
        take(r"\b(?:(winter|spring|summer|fall|autumn)\s+(20\d\d)|(20\d\d)\s+(winter|spring|summer|fall|autumn))\b", season)
        take(r"\b(20\d\d)\b", lambda m: ((int(m[1]), 1), m[1]))
        if future:
            return here
        if got:
            return max(got, key=lambda x: x[0])[1]
    return s


if __name__ == "__main__":  # a few cases that have gone wrong before
    for a, b in {"Mar 2027 (scheduled)": "Dec 2026", "2026-12-19": "Dec 2026", "2026-27 season": "2026-27 season",
                 "2023-24 season; page checked 2026-12-29": "2023-24 season", "Summer 2026": "Summer 2026", "2026-08": "Aug 2026",
                 "Winter league starting 2027-01-09": "Dec 2026", "Fall 2025": "Fall 2025", "2026": "2026", "Aug 17-20, 2026": "Aug 2026",
                 "2024-25 season; listed Dec 2026": "2024-25 season", "Listed Dec 2026": "Dec 2026",
                 "Unity League spring 2025; no 2026-27 basketball proof found": "Spring 2025",
                 "Spring 2026 league; 2027 programs to be announced": "Spring 2026"}.items():
        assert tidy(a, "2026-12-30") == b, (a, tidy(a, "2026-12-30"), b)
    print("labels ok")
