#!/usr/bin/env python3
"""
Exports every test case in docs/4-testing/test-cases.md to docs/4-testing/test-cases.csv, grouped by
topic, so the cases can be read and filtered as a spreadsheet.

test-cases.md stays the one place a case is written. This file is generated from it: never edit the
CSV by hand. scripts/check_docs.py fails when the CSV is out of date.

Columns:
  Area        the part of the product (a group of topics), from AREAS below
  Topic       the ### heading the case sits under (the ## heading where a section has none)
  Section     the ## heading: the sprint, or a cross-cutting section
  ID          the test case ID
  Design      Black box (chosen from the specification) or White box (chosen from the code's paths)
  Technique, Input or condition, Expected, Test, Status: the row as written
  Level       where the test runs, worked out from the Test column

Standard library only. Run from anywhere:
  python scripts/export_test_cases.py          write the CSV
  python scripts/export_test_cases.py --check  exit 1 if the CSV is out of date
"""
from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_CASES = ROOT / "docs" / "4-testing" / "test-cases.md"
OUTPUT = ROOT / "docs" / "4-testing" / "test-cases.csv"
BACKEND_TESTS = ROOT / "backend" / "src" / "test" / "java"

COLUMNS = ["Area", "Topic", "Section", "ID", "Design", "Technique", "Input or condition", "Expected", "Test",
           "Level", "Status"]

# The first pattern that matches a topic (case-insensitive) names its area. A new topic that matches
# none is listed under "Other" until a pattern is added here.
AREAS: list[tuple[str, str]] = [
    (r"transition check|white-box", "Incident lifecycle and SLA"),
    (r"^login|^permissions|user administration|orgs and sign-up|personal access tokens|google and github|rate limits",
     "Accounts and access"),
    (r"service deploy compatibility|service update conflicts|service catalog|service dependencies|runbooks",
     "Service catalog"),
    (r"^incidents|incident lifecycle|acknowledgement|^severity|sla clocks|property-based", "Incident lifecycle and SLA"),
    (r"reassignment|comments and corrections|evidence links|append-only|audit log|history search|^pages:",
     "Collaboration, audit and history"),
    (r"alert intake|deduplication", "Alert intake"),
    (r"on-call|escalation|notifications|live updates", "On-call, escalation and notifications"),
    (r"monitors and heartbeats|several locations|logs and metrics|own grafana|deploy tracking",
     "Monitoring and telemetry"),
    (r"demo-shop|ai sre|ai-\d|metric-baseline|mcp server|ai incident panel", "AI and MCP"),
    (r"status page|status-pages", "Public status page"),
    (r"follow-ups|insights|postmortems", "Postmortems, follow-ups and insights"),
    (r"performance|accessibility", "Non-functional"),
    (r"cypress", "End to end"),
    (r"frontend product review", "User interface"),
    (r"warm-up|backup", "Operations"),
]

HEADING = re.compile(r"^(#{2,3})\s+(.*?)\s*$")
ROW = re.compile(r"^\|\s*(TC-[A-Za-z0-9.-]+)\s*\|")
JAVA_CLASS = re.compile(r"\b([A-Z][A-Za-z0-9]*(?:Test|Tests))\b")
SPRING_CONTEXT = re.compile(r"@(IntegrationTest|SpringBootTest|WebMvcTest|DataJpaTest)\b")
PROPERTY_TEST = re.compile(r"@Property\b|net\.jqwik")


def cells(line: str) -> list[str]:
    """The cells of a Markdown table row; a `|` inside backticks or escaped as \\| stays in its cell."""
    out, cell, in_code, i = [], "", False, 0
    body = line.strip()[1:-1] if line.strip().endswith("|") else line.strip()[1:]
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body) and body[i + 1] == "|":
            cell += "|"
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
        if ch == "|" and not in_code:
            out.append(cell.strip())
            cell = ""
        else:
            cell += ch
        i += 1
    out.append(cell.strip())
    return out


def plain(text: str) -> str:
    """Markdown to plain text for a spreadsheet cell: links keep their text, emphasis marks go."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("**", "").replace("`", "").replace("<br>", " ")
    return re.sub(r"\s+", " ", text).strip()


def area_of(topic: str) -> str:
    for pattern, area in AREAS:
        if re.search(pattern, topic, re.IGNORECASE):
            return area
    return "Other"


def java_test_kinds() -> dict[str, str]:
    """Each backend test class's level: integration when it starts a Spring context, property-based, or unit."""
    kinds: dict[str, str] = {}
    if not BACKEND_TESTS.is_dir():
        return kinds
    for path in BACKEND_TESTS.rglob("*.java"):
        source = path.read_text(encoding="utf-8", errors="replace")
        if SPRING_CONTEXT.search(source):
            kind = "Backend integration (JUnit Jupiter, Spring, Testcontainers)"
        elif PROPERTY_TEST.search(source):
            kind = "Backend property-based (jqwik)"
        else:
            kind = "Backend unit (JUnit Jupiter)"
        kinds[path.stem] = kind
        for nested in re.findall(r"class\s+([A-Z]\w*)", source):
            kinds.setdefault(nested, kind)
    return kinds


def level_of(test: str, status: str, kinds: dict[str, str], prose_class: str = "") -> str:
    if status.lower().startswith("planned"):
        return "Planned"
    levels: list[str] = []

    def add(level: str) -> None:
        if level not in levels:
            levels.append(level)

    lowered = test.lower()
    if ".cy.ts" in lowered:
        add("End to end (Cypress)")
    if re.search(r"\.test\.tsx?\b", lowered):
        add("Frontend unit and component (Vitest)")
    if re.search(r"test_\w+\.py|\bpytest\b|tests/", lowered):
        add("Python unit (pytest)")
    if re.search(r"\.sh\b", lowered):
        add("Script (Bash)")
    if "k6" in lowered or "perf/" in lowered:
        add("Performance (k6)")
    for name in JAVA_CLASS.findall(test):
        if name in kinds:
            add(kinds[name])
    if re.search(r"\bmanual|browser|chrome|firefox|edge\b|axe|screenshot", lowered) and not levels:
        add("Manual")
    if not levels and JAVA_CLASS.search(test):
        add("Backend unit (JUnit Jupiter)")
    # A cell naming only test methods: the class is the one the section's text names.
    if not levels and prose_class and re.fullmatch(r"(`[a-z]\w*`[,\s]*)+", test):
        add(kinds.get(prose_class.split(".")[0], "Backend unit (JUnit Jupiter)"))
    return "; ".join(levels) or "Manual"


def rows() -> list[dict[str, str]]:
    kinds = java_test_kinds()
    section = topic = prose_class = ""
    header: list[str] = []
    out: list[dict[str, str]] = []
    for line in TEST_CASES.read_text(encoding="utf-8").splitlines():
        heading = HEADING.match(line)
        if heading:
            level, title = heading.groups()
            title = plain(title.replace("`", ""))
            if level == "##":
                section = topic = title
            else:
                topic = title
            header = []
            prose_class = ""
            continue
        if not line.startswith("|"):
            named = re.search(r"tests are in `([A-Z]\w*(?:\.\w+)*)`", line)
            if named:
                prose_class = named.group(1)
            continue
        if line.startswith("| ID |"):
            header = cells(line)
            continue
        if not ROW.match(line) or not header:
            continue
        row = dict(zip(header, cells(line)))
        test_case = row.get("ID", "")
        white_box = test_case.startswith("TC-WB-") or "Path" in header
        status = plain(row.get("Status", ""))
        test = plain(row.get("Test", ""))
        raw_test = row.get("Test", "")
        out.append({
            "Area": area_of(topic),
            "Topic": topic,
            "Section": section,
            "ID": test_case,
            "Design": "White box" if white_box else "Black box",
            "Technique": plain(row.get("Technique", "Basis path" if white_box else "")),
            "Input or condition": plain(row.get("Input or condition", row.get("Path", ""))),
            "Expected": plain(row.get("Expected", "")),
            "Test": test,
            "Level": level_of(test, status, kinds) if not white_box else level_of(raw_test, status, kinds, prose_class),
            "Status": status,
        })
    order = {area: index for index, (_, area) in enumerate(AREAS)}
    # Grouped by area, then topic in the order the topics first appear; rows keep their order inside a topic.
    first_seen: dict[str, int] = {}
    for index, row in enumerate(out):
        first_seen.setdefault(row["Topic"], index)
    return sorted(out, key=lambda r: (order.get(r["Area"], len(order)), first_seen[r["Topic"]]))


def build_csv() -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows())
    return buffer.getvalue()


def main() -> int:
    text = build_csv()
    if "--check" in sys.argv[1:]:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != text:
            print("docs/4-testing/test-cases.csv is out of date: run python scripts/export_test_cases.py")
            return 1
        print("test-cases.csv is up to date.")
        return 0
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(ROOT).as_posix()}: {text.count(chr(10)) - 1} test cases.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
