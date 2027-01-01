"""Turn the US safety rule OSHA 1910.269 into searchable paragraphs.

The rule is a US government work in the public domain. The result is saved in the repository,
so this only needs to run again when the rule changes: uv run get_procedures.py
"""
import gzip
import json
import re
import urllib.request
from pathlib import Path

DATE = "2026-12-30"
URL = f"https://www.ecfr.gov/api/versioner/v1/full/{DATE}/title-29.xml?part=1910&section=1910.269"
TARGET = Path(__file__).parent / "data/procedures/osha-1910-269.json"
LEVELS = (r"[a-z]", r"\d+", r"[ivxl]+", r"[A-Z]", r"\d+")


def clean(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def level_of(marker, path, is_heading):
    """Work out the depth of a marker. `(i)` and `(v)` can be a letter or a Roman numeral."""
    next_letter = chr(ord(path[0]) + 1) if path else "a"
    if marker == next_letter and (is_heading or not path):
        return 0
    if marker.isdigit():
        next_section = len(path) > 1 and is_heading and marker == str(int(path[1]) + 1)
        return 4 if len(path) >= 4 and not next_section else 1
    return 3 if marker.isupper() else 2


def paragraphs(xml):
    body = xml.split("<HEAD>Appendix A")[0]
    path, headings = [], {}
    for raw in re.findall(r"<P[^>]*>(.*?)</P>", body, re.S):
        text = clean(raw)
        if text.startswith("(x) Definitions"):
            return
        rest = re.sub(r"</?E[^>]*>", "", raw).strip()
        while match := re.match(r"\((\w+)\)\s*(<I>(.*?)</I>)?", rest):
            marker, heading = match[1], clean(match[3] or "").rstrip("—. ")
            level = level_of(marker, path, bool(heading))
            if not re.fullmatch(LEVELS[level], marker) or level > len(path):
                break
            path = path[:level] + [marker]
            headings = {k: v for k, v in headings.items() if k < level}
            if heading:
                headings[level] = heading
            rest = rest[match.end():].lstrip("—. ")
            if not heading:
                break
        if path:
            citation = "OSHA 1910.269" + "".join(f"({part})" for part in path)
            yield {"citation": citation, "topic": " > ".join(headings.values()), "text": text}


def main():
    request = urllib.request.Request(URL, headers={"Accept-Encoding": "gzip"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        xml = gzip.decompress(reply.read()).decode()
    merged = {}
    for item in paragraphs(xml):  # a note belongs to the paragraph above it
        if item["citation"] in merged:
            merged[item["citation"]]["text"] += " " + item["text"]
        else:
            merged[item["citation"]] = item
    TARGET.write_text(json.dumps(list(merged.values()), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(merged)} paragraphs")


if __name__ == "__main__":
    main()
