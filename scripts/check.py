#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: CC-BY-SA-4.0
"""Check the framed icons and generated SVGs before a release.

Every icon in svg/square and svg/circle must be accessible: role="img",
aria-labelledby="title desc", and one non-empty <title id="title"> and
<desc id="desc">. Screen readers announce both, so they follow the suite's
plain-prose rules: no em or en dash, no spaced hyphen standing in for a dash,
no semicolon joining two clauses, and American spelling. The British spellings
are the list of the suite in scripts/british-spelling.txt, which
workspace/tools/sync writes. The circle variants must also match the squares
(scripts/variants.py --check), and the cursor SVGs must match the generator
(scripts/cursors.py --check).

    python3 scripts/check.py      # exit 1 and list every problem
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRAMED = ("square", "circle")
_BRITISH = [line for line in (ROOT / "scripts" / "british-spelling.txt").read_text().splitlines()
            if line and not line.startswith("#")]
BRITISH_SPELLING = re.compile(r"\b(" + "|".join(_BRITISH) + r")\b", re.IGNORECASE)


def problems_in(path: Path) -> list[str]:
    text = path.read_text()
    rel = path.relative_to(ROOT).as_posix()
    found: list[str] = []
    head = re.search(r"<svg\b([^>]*)>", text)
    if not head:
        return [f"{rel}: no <svg> element"]
    attrs = head.group(1)
    if 'role="img"' not in attrs:
        found.append(f'{rel}: <svg> lacks role="img"')
    if 'aria-labelledby="title desc"' not in attrs:
        found.append(f'{rel}: <svg> lacks aria-labelledby="title desc"')
    for tag in ("title", "desc"):
        matches = re.findall(rf'<{tag} id="{tag}">([^<]*)</{tag}>', text)
        if len(matches) != 1 or not matches[0].strip():
            found.append(f'{rel}: needs exactly one non-empty <{tag} id="{tag}">')
            continue
        prose = matches[0]
        if "—" in prose or "–" in prose:
            found.append(f"{rel}: <{tag}> uses a dash; write two sentences or join with a word")
        if " - " in prose:
            found.append(f"{rel}: <{tag}> uses a spaced hyphen as a dash")
        if ";" in prose:
            found.append(f"{rel}: <{tag}> joins clauses with a semicolon")
        for word in BRITISH_SPELLING.finditer(prose):
            found.append(f"{rel}: <{tag}> uses the British spelling {word.group(0)!r}")
    return found


def _run_check(script_name: str) -> list[str]:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script_name), "--check"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode == 0:
        return []
    lines = [
        line
        for stream in (result.stdout, result.stderr)
        for line in stream.splitlines()
        if line.strip()
    ]
    if not lines:
        lines.append(f"scripts/{script_name} --check failed with exit code {result.returncode}")
    return lines


def main() -> int:
    problems: list[str] = []
    for shape in FRAMED:
        for path in sorted((ROOT / "svg" / shape).glob("*/*.svg")):
            problems.extend(problems_in(path))
    problems.extend(_run_check("variants.py"))
    problems.extend(_run_check("cursors.py"))
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
