#!/usr/bin/env python3
"""Check English LaTeX prose against aegean-transform style constraints.

Constraints checked on prose:
1. No colons (:), semicolons (;), dashes (---, --, em/en dash, spaced hyphen),
   or parentheses/brackets ((), [], full-width equivalents).
2. At most 2 conjunctions per sentence.

Usage:
  python3 check_latex_style.py [--bib paper.bib] file1.tex [file2.tex ...]
  python3 check_latex_style.py [--bib paper.bib] < snippet.tex
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Environments whose body is non-prose (tables, equations, code, figures).
SKIP_ENVS = (
    "tabular",
    "tabular*",
    "tabularx",
    "array",
    "equation",
    "equation*",
    "align",
    "align*",
    "gather",
    "gather*",
    "multline",
    "multline*",
    "eqnarray",
    "eqnarray*",
    "lstlisting",
    "verbatim",
    "minted",
    "tikzpicture",
)

# Commands whose brace arguments hold identifiers/keys/metadata, not prose.
SKIP_ARG_CMDS = (
    "label",
    "ref",
    "eqref",
    "pageref",
    "autoref",
    "cref",
    "Cref",
    "cite",
    "citep",
    "citet",
    "citeauthor",
    "citeyear",
    "url",
    "bibliographystyle",
    "bibliography",
    "input",
    "include",
    "includegraphics",
    "documentclass",
    "usepackage",
    "pagestyle",
    "thispagestyle",
    "settopmatter",
    "acmSubmissionID",
    "acmYear",
    "copyrightyear",
    "vspace",
    "hspace",
    "setlength",
    "addtolength",
    "begin",
    "end",
)

# Single-word conjunctions counted per sentence.
CONJUNCTIONS = {
    # Coordinating
    "and",
    "or",
    "but",
    "nor",
    "yet",
    "so",
    # Subordinating / clause linkers
    "because",
    "since",
    "while",
    "although",
    "though",
    "whereas",
    "unless",
    "until",
    "if",
    "when",
    "whenever",
    "wherever",
    "whether",
    "before",
    "after",
    "that",
    "which",
    "where",
    "as",
}

ABBREV_PATTERN = re.compile(
    r"\b(?:e\.g|i\.e|et\s+al|vs|etc|Fig|Figs|Sec|Secs|Tab|Tabs|Eq|Eqs|Ref|Refs|No|Dr|Mr|Ms|Prof)\.$",
    re.IGNORECASE,
)


def _blank_preserving_newlines(text: str) -> str:
    return re.sub(r"[^\n]", " ", text)


def _strip_comments(text: str) -> str:
    out_lines: list[str] = []
    for line in text.splitlines(keepends=True):
        # Find first unescaped %
        i = 0
        cut = len(line)
        while i < len(line):
            if line[i] == "\\":
                i += 2
                continue
            if line[i] == "%":
                cut = i
                break
            i += 1
        newline = "\n" if line.endswith("\n") else ""
        kept = line[:cut]
        if cut < len(line) and newline and not kept.endswith("\n"):
            kept += newline
        out_lines.append(kept)
    return "".join(out_lines)


def _extract_document_body(text: str) -> tuple[str, int]:
    """If \\begin{document} exists, return body and 1-based start line offset."""
    m_start = re.search(r"\\begin\{document\}", text)
    if not m_start:
        return text, 1
    prefix = text[: m_start.end()]
    start_line = prefix.count("\n") + 1
    rest = text[m_start.end() :]
    m_end = re.search(r"\\end\{document\}", rest)
    if m_end:
        rest = rest[: m_end.start()]
    return rest, start_line


def _find_matching_brace(text: str, open_idx: int) -> int:
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def _strip_skip_envs(text: str) -> str:
    for env in SKIP_ENVS:
        escaped = re.escape(env)
        pattern = re.compile(
            rf"\\begin\{{{escaped}\}}.*?\\end\{{{escaped}\}}",
            re.DOTALL,
        )
        text = pattern.sub(lambda m: _blank_preserving_newlines(m.group(0)), text)
    return text


def _strip_math(text: str) -> str:
    # Display math $$...$$ and \[...\]
    text = re.sub(
        r"\$\$.*?\$\$",
        lambda m: _blank_preserving_newlines(m.group(0)),
        text,
        flags=re.DOTALL,
    )
    text = re.sub(
        r"\\\[.*?\\\]",
        lambda m: _blank_preserving_newlines(m.group(0)),
        text,
        flags=re.DOTALL,
    )
    # Inline math $...$ (ignoring \$)
    out: list[str] = []
    i = 0
    n = len(text)
    in_math = False
    while i < n:
        if text[i] == "\\" and i + 1 < n:
            if not in_math:
                out.append(text[i : i + 2])
            else:
                out.append("  ")
            i += 2
            continue
        if text[i] == "$":
            in_math = not in_math
            out.append(" ")
            i += 1
            continue
        if in_math:
            out.append("\n" if text[i] == "\n" else " ")
        else:
            out.append(text[i])
        i += 1
    return "".join(out)


def _strip_non_prose_commands(text: str) -> str:
    # Replace \href{url}{prose} -> prose (keep prose, drop URL)
    i = 0
    chars = list(text)
    n = len(chars)

    def blank_range(start: int, end: int) -> None:
        for k in range(start, min(end, n)):
            if chars[k] != "\n":
                chars[k] = " "

    # First handle \begin{env}[opt] and \end{env}
    for m in re.finditer(r"\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])*", text):
        blank_range(m.start(), m.end())

    # Handle \href{url}{text} -> blank \href{url}, leave {text}
    for m in re.finditer(r"\\href\s*\{", text):
        close = _find_matching_brace(text, m.end() - 1)
        blank_range(m.start(), close + 1)

    # Handle skip-arg commands: \cmd[opt]{arg}
    skip_pat = re.compile(
        r"\\(" + "|".join(re.escape(c) for c in SKIP_ARG_CMDS) + r")\b"
    )
    for m in skip_pat.finditer(text):
        pos = m.end()
        while pos < n and text[pos] in " \t":
            pos += 1
        # Optional [...] args
        while pos < n and text[pos] == "[":
            end_br = text.find("]", pos)
            if end_br == -1:
                break
            pos = end_br + 1
            while pos < n and text[pos] in " \t":
                pos += 1
        # Required {...} arg
        if pos < n and text[pos] == "{":
            close = _find_matching_brace(text, pos)
            blank_range(m.start(), close + 1)
        else:
            blank_range(m.start(), m.end())

    # Handle \acmConference[short]{long}{date}{loc}
    for m in re.finditer(r"\\acmConference\b", text):
        pos = m.end()
        if pos < n and text[pos] == "[":
            end_br = text.find("]", pos)
            if end_br != -1:
                pos = end_br + 1
        for _ in range(3):
            while pos < n and text[pos] in " \t":
                pos += 1
            if pos < n and text[pos] == "{":
                pos = _find_matching_brace(text, pos) + 1
        blank_range(m.start(), pos)

    cleaned = "".join(chars)

    # Surround structural command bodies (\section{...}, \caption{...}, etc.)
    # with a sentinel (\x00) without adding newlines, so line numbers stay exact.
    struct_pat = re.compile(
        r"\\(?:section|subsection|subsubsection|paragraph|subparagraph|title|caption)\*?(?:\[[^\]]*\])?\s*\{"
    )
    out_parts: list[str] = []
    pos = 0
    for m in struct_pat.finditer(cleaned):
        out_parts.append(cleaned[pos : m.start()])
        brace_open = m.end() - 1
        brace_close = _find_matching_brace(cleaned, brace_open)
        out_parts.append("\x00" + cleaned[brace_open + 1 : brace_close] + "\x00")
        pos = brace_close + 1
    out_parts.append(cleaned[pos:])
    cleaned = "".join(out_parts)

    # Strip remaining LaTeX command names (keeping their {brace} prose content)
    cleaned = re.sub(r"\\LaTeX\b(?:\{\})?", "LaTeX", cleaned)
    cleaned = re.sub(r"\\TeX\b(?:\{\})?", "TeX", cleaned)
    cleaned = re.sub(r"\\item\b(?:\[[^\]]*\])?", "\x00", cleaned)
    cleaned = re.sub(r"\\[a-zA-Z@]+\*?(?:\[[^\]]*\])?", " ", cleaned)
    # Remove bare ~, {, }
    cleaned = cleaned.replace("~", " ").replace("{", " ").replace("}", " ")
    return cleaned


def _check_punctuation(prose: str, start_line: int) -> list[str]:
    errors: list[str] = []
    for idx, raw_line in enumerate(prose.splitlines(), start=start_line):
        line = raw_line.replace("\x00", " ")
        stripped = line.strip()
        if not stripped:
            continue

        if ":" in line or "：" in line:
            errors.append(f"Line {idx}: forbidden colon found -> {stripped}")
        if ";" in line or "；" in line:
            errors.append(f"Line {idx}: forbidden semicolon found -> {stripped}")
        if (
            "---" in line
            or "--" in line
            or "\u2014" in line
            or "\u2013" in line
            or re.search(r"(?:^|\s)-(?:\s|$)", line)
        ):
            errors.append(f"Line {idx}: forbidden dash found -> {stripped}")
        if re.search(r"[()\[\]（）【】]", line):
            errors.append(
                f"Line {idx}: forbidden parenthesis or bracket found -> {stripped}"
            )
    return errors


def _count_conjunctions(sentence: str) -> list[str]:
    found: list[str] = []
    # Normalize "as well as" and "such as" before single-word scanning
    s = sentence
    # Count "as well as" as one coordinating conjunction
    for _ in re.finditer(r"\bas\s+well\s+as\b", s, flags=re.IGNORECASE):
        found.append("as well as")
    s = re.sub(r"\bas\s+well\s+as\b", " ", s, flags=re.IGNORECASE)
    # Exclude prepositional "such as", "as a", "as an", "as the"
    s = re.sub(r"\bsuch\s+as\b", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\bas\s+(?:a|an|the)\b", " ", s, flags=re.IGNORECASE)
    # Count conjunctive ", for "
    for _ in re.finditer(r",\s+for\b", s, flags=re.IGNORECASE):
        found.append("for")

    for word in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", s):
        low = word.lower()
        if low in CONJUNCTIONS:
            found.append(low)
    return found


def _split_sentences_with_lines(prose: str, start_line: int) -> list[tuple[int, str]]:
    """Split prose into (start_line, sentence_text) tuples."""
    results: list[tuple[int, str]] = []
    lines = prose.splitlines()

    # Group into segments separated by blank lines or \x00 sentinels,
    # keeping track of each token's exact source line number.
    segments: list[list[tuple[int, str]]] = []
    cur_seg: list[tuple[int, str]] = []
    for offset, raw_line in enumerate(lines):
        line_no = start_line + offset
        if not raw_line.replace("\x00", "").strip():
            if cur_seg:
                segments.append(cur_seg)
                cur_seg = []
            continue
        parts = raw_line.split("\x00")
        for p_idx, part in enumerate(parts):
            if p_idx > 0 and cur_seg:
                segments.append(cur_seg)
                cur_seg = []
            for tok in part.split():
                cur_seg.append((line_no, tok))
    if cur_seg:
        segments.append(cur_seg)

    for seg in segments:
        cur: list[tuple[int, str]] = []
        for line_no, tok in seg:
            cur.append((line_no, tok))
            if tok.endswith((".", "!", "?")) and not ABBREV_PATTERN.search(tok):
                sent = " ".join(t for _, t in cur).strip()
                if sent:
                    results.append((cur[0][0], sent))
                cur = []
        if cur:
            sent = " ".join(t for _, t in cur).strip()
            if sent:
                results.append((cur[0][0], sent))
    return results


def _check_conjunctions(prose: str, start_line: int) -> list[str]:
    errors: list[str] = []
    for line_no, sent in _split_sentences_with_lines(prose, start_line):
        conjs = _count_conjunctions(sent)
        if len(conjs) > 2:
            errors.append(
                f"Line {line_no}: {len(conjs)} conjunctions (max 2) [{', '.join(conjs)}] -> {sent}"
            )
    return errors


def _check_citations(raw_no_comments: str, bib_keys: set[str]) -> list[str]:
    errors: list[str] = []
    cite_pat = re.compile(
        r"\\(?:cite|citep|citet|citeauthor|citeyear)\*?(?:\[[^\]]*\])*\{([^}]*)\}"
    )
    for idx, line in enumerate(raw_no_comments.splitlines(), start=1):
        for m in cite_pat.finditer(line):
            for key in m.group(1).split(","):
                k = key.strip()
                if k and k not in bib_keys:
                    errors.append(
                        f"Line {idx}: citation key '{k}' not found in provided .bib file"
                    )
    return errors


def check_text(raw: str, bib_keys: set[str] | None = None) -> list[str]:
    no_comments = _strip_comments(raw)
    body, start_line = _extract_document_body(no_comments)
    no_envs = _strip_skip_envs(body)
    no_math = _strip_math(no_envs)
    prose = _strip_non_prose_commands(no_math)

    errors: list[str] = []
    errors.extend(_check_punctuation(prose, start_line))
    errors.extend(_check_conjunctions(prose, start_line))
    if bib_keys is not None:
        errors.extend(_check_citations(no_comments, bib_keys))
    return errors


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Check English LaTeX prose against aegean-transform constraints."
    )
    parser.add_argument(
        "--bib",
        action="append",
        default=[],
        help="Optional .bib file(s) to verify all \\cite{...} keys exist",
    )
    parser.add_argument("files", nargs="*", help="LaTeX file(s) to check (default: stdin)")
    args = parser.parse_args(argv)

    bib_keys: set[str] | None = None
    if args.bib:
        bib_keys = set()
        for bpath in args.bib:
            p = Path(bpath)
            if not p.is_file():
                print(f"ERROR: bib file not found: {bpath}", file=sys.stderr)
                return 2
            bib_text = p.read_text(encoding="utf-8")
            bib_keys.update(re.findall(r"@\s*[a-zA-Z]+\s*\{\s*([^,\s]+)\s*,", bib_text))

    sources: list[tuple[str, str]] = []
    if not args.files or args.files == ["-"]:
        sources.append(("<stdin>", sys.stdin.read()))
    else:
        for arg in args.files:
            path = Path(arg)
            if not path.is_file():
                print(f"ERROR: file not found: {arg}", file=sys.stderr)
                return 2
            sources.append((arg, path.read_text(encoding="utf-8")))

    total_errors = 0
    for name, content in sources:
        errs = check_text(content, bib_keys=bib_keys)
        if errs:
            total_errors += len(errs)
            print(f"FAIL: {name} ({len(errs)} issue(s))")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"OK: {name}")

    return 1 if total_errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
