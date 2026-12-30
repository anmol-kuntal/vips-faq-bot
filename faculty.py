"""Read only the three public VSET faculty directories, never a user-supplied URL."""
from datetime import date
from html.parser import HTMLParser
import re

import httpx

from knowledge import Source
from response_cache import ResponseCache

ROOT = "https://www.engineering.vips.edu/department/"
DEPARTMENTS = {
    "computer-science": (101, "Computer Science and Allied", r"computer science(?: and allied)?|cse?|aiml|ai ?ml|ai ?ds"),
    "electronics": (102, "Electronics Engineering", r"electronics(?: engineering)?|ece|vlsi"),
    "applied-science": (103, "Applied Science and Humanities", r"applied sciences?(?: and humanities)?|humanities"),
}
_cache = ResponseCache(3600, capacity=3)


class DirectoryParser(HTMLParser):
    def __init__(self, slug):
        super().__init__()
        self.prefix = f"/department/{slug}/faculty-directory/"
        self.parts = None
        self.people = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.parts = [] if href.startswith(self.prefix) else None

    def handle_data(self, data):
        if self.parts is not None and data.strip():
            self.parts.append(" ".join(data.split()))

    def handle_endtag(self, tag):
        if tag == "a" and self.parts is not None:
            if len(self.parts) >= 2:
                self.people.append((" ".join(self.parts[:-1]), self.parts[-1]))
            self.parts = None


def directory_url(slug):
    return ROOT + slug + "/faculty-directory"


def fetch(slug):
    parser = DirectoryParser(slug)
    try:
        with httpx.stream("GET", directory_url(slug), timeout=3, follow_redirects=False) as response:
            response.raise_for_status()
            if "text/html" not in response.headers.get("content-type", ""):
                return None
            size = 0
            for chunk in response.iter_text():
                size += len(chunk)
                if size > 1_500_000:
                    return None
                parser.feed(chunk)
            parser.close()
    except httpx.HTTPError:
        return None
    if parser.people:
        return date.today(), list(dict.fromkeys(parser.people))


def requested_departments(question):
    text = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    if not re.search(r"\b(faculty|professors?|teachers?)\b", text):
        return []
    found = []
    for slug, (_, _, pattern) in DEPARTMENTS.items():
        text, count = re.subn(r"\b(?:" + pattern + r")\b", " ", text)
        if count:
            found.append(slug)
    text, engineering = re.subn(r"\b(b ?tech|engineering|vset)\b", " ", text)
    # Leave mixed questions, named people and other schools to the existing path.
    other = re.sub(r"\b(faculty|members?|professors?|teachers?|directory|details?|names?|list|"
                   r"vips|the|of|in|at|for|who|are|is|give|me|show|please|tell|about|and|department)\b", "", text)
    if other.strip():
        return []
    return found or (list(DEPARTMENTS) if engineering else [])


def faculty_answer(question):
    slugs = requested_departments(question)
    if not slugs:
        return None
    lines, sources = [], []
    for slug in slugs:
        number, title, _ = DEPARTMENTS[slug]
        result = _cache.get_or_load(slug, fetch)
        if result:
            checked, people = result
            sample = people[:3 if len(slugs) == 1 else 1]
            names = ", ".join(f"{name} ({role})" for name, role in sample)
            lines.append(f"{title} — {names}")
            evidence = "Examples from the VSET directory: " + names
        else:
            checked = date(2026, 12, 30)  # Last manual directory link check.
            lines.append(f"{title} — I couldn’t load the current list.")
            evidence = "Official VSET faculty directory. Open the link for the current list."
        sources.append(Source(id=number, section=title, url=directory_url(slug),
                              checked=checked, text=evidence))
    answer = "VIPS B.Tech faculty directory highlights\n\n" + "\n\n".join(lines)
    return answer, sources
