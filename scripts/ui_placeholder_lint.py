"""Find placeholder data hard-coded into UI code: fixed timers, counts, "!" badges, lorem/TODO text.

A badge or timer must show live data or stay hidden. Mock values ("4:12", "x12", "!") that ship as literals
look real but never change, and owners catch them late.

Usage:  python <skill-dir>/scripts/ui_placeholder_lint.py game-src            (folder of extracted .luau files)
        python <skill-dir>/scripts/ui_placeholder_lint.py game-src --allow "ConfirmIcon"
Check:  python <skill-dir>/scripts/ui_placeholder_lint.py --self-test
Prints JSON: {"files": n, "hits": [[file, line, text], ...], "total_hits": n}. Exit code 1 when there are hits.
Skipped: test files (*_Test, *.spec, *.test), comments, lines with a trailing `-- lint: literal`, and literals chosen by a condition (if ... then).
"""
import json
import os
import re
import sys

PATTERNS = [
    re.compile(r'"\d{1,2}:\d{2}"'),                            # fixed timer literal like "4:12"
    re.compile(r'"[xX]\d+"'),                                  # fixed count literal like "x12"
    re.compile(r'(?<!\.\.\s)(?<!\.\.)"!+"(?!\s*\.\.)'),        # fixed attention badge (not text joined with ..)
    re.compile(r'\.?Text\s*=\s*"\$?\d[\d,.]*[KkMmBb]?"'),      # fixed money/number in a Text
    re.compile(r'(?i)Text\s*=\s*"[^"]*(lorem|placeholder|todo|tbd|sample text)[^"]*"'),
]
CONDITIONAL = re.compile(r"\bif\b.*\b(then|else)\b")


def code_part(line: str) -> str:
    """Drop a trailing -- comment (outside strings) so comments never count."""
    out, quote = [], None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote and line[i - 1] != "\\":
                quote = None
        elif ch in "\"'":
            quote = ch
        elif line.startswith("--", i):
            break
        out.append(ch)
    return "".join(out)


def scan_text(text: str):
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        if "lint: literal" in line:
            continue
        code = code_part(line)
        if CONDITIONAL.search(code):
            continue
        if any(p.search(code) for p in PATTERNS):
            hits.append((n, line.strip()[:120]))
    return hits


def scan(root: str, allow):
    out, files = [], 0
    for d, _, names in os.walk(root):
        for name in names:
            if not name.endswith((".luau", ".lua")) or re.search(r"(?i)(_test|\.spec|\.test)\.lua", name):
                continue
            files += 1
            path = os.path.join(d, name)
            with open(path, encoding="utf-8", errors="replace") as f:
                for n, line in scan_text(f.read()):
                    if not any(a in line for a in allow):
                        out.append([os.path.relpath(path, root), n, line])
    return {"files": files, "hits": out}


def self_test():
    sample = "\n".join([
        'a.Text = "4:12"',
        'b.Text = "!"',
        'c.Text = fmt(n)',
        'd.Text = "x12" -- lint: literal',
        'e.Text = "$1.2K"',
        'badge(btn, "x12")',
        'if chest >= 1 then return "!" end',
        'toast("Placed") -- shows "!" in the mock',
        'toast("Upgraded " .. name .. "!")',
    ])
    got = [n for n, _ in scan_text(sample)]
    assert got == [1, 2, 5, 6], got
    print(json.dumps({"self_test": "ok"}))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--self-test"]:
        self_test()
        sys.exit(0)
    if not args:
        print(__doc__)
        sys.exit(2)
    allow = [args[i + 1] for i, a in enumerate(args) if a == "--allow" and i + 1 < len(args)]
    result = scan(args[0], allow)
    print(json.dumps({"files": result["files"], "hits": result["hits"][:40], "total_hits": len(result["hits"])}))
    sys.exit(1 if result["hits"] else 0)
