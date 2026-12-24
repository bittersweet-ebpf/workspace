#!/usr/bin/env python3
"""Search DBLP and download verified BibTeX entries directly from DBLP.

Prefers dblp.org REST/BibTeX endpoints when directly accessible, and
automatically falls back to DBLP's official SPARQL Knowledge Graph endpoint
(https://sparql.dblp.org/sparql) if dblp.org returns an anti-bot HTTP 202.

Usage:
  python3 fetch_dblp.py search "eXpress Data Path" [--limit 5]
  python3 fetch_dblp.py bib conf/conext/Hoiland-Jorgensen18 [--key hoiland2018xdp] [--append paper.bib]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DBLP_SEARCH_API = "https://dblp.org/search/publ/api"
DBLP_REC_BASE = "https://dblp.org/rec"
DBLP_SPARQL_ENDPOINT = "https://sparql.dblp.org/sparql"
USER_AGENT = "aegean-transform-dblp/1.0"
TIMEOUT_SEC = 25


def _http_get(url: str, accept: str = "*/*") -> tuple[int, str, str]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": accept},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        ctype = resp.headers.get("Content-Type", "")
        body = resp.read().decode("utf-8", errors="replace")
        return resp.status, ctype, body


def _sparql_query(query: str) -> list[dict[str, dict[str, str]]]:
    params = urllib.parse.urlencode({"query": query})
    url = f"{DBLP_SPARQL_ENDPOINT}?{params}"
    status, _, body = _http_get(url, accept="application/sparql-results+json")
    if status != 200:
        raise RuntimeError(f"DBLP SPARQL returned HTTP {status}")
    data = json.loads(body)
    return data.get("results", {}).get("bindings", [])


def _sparql_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _strip_dblp_disambig(name: str) -> str:
    # DBLP appends 4-digit disambiguation numbers like "Wei Zhang 0001".
    return re.sub(r"\s+\d{4}$", "", name.strip())


def _normalize_key(raw_key: str) -> str:
    key = raw_key.strip()
    key = re.sub(r"^https?://dblp\.org/rec/", "", key)
    key = re.sub(r"^DBLP:", "", key)
    key = re.sub(r"\.(?:bib|html|xml)$", "", key)
    return key


def search_dblp(query: str, limit: int = 5) -> list[dict[str, str]]:
    # 1. Try DBLP REST search API first.
    try:
        params = urllib.parse.urlencode({"q": query, "format": "json", "h": limit})
        status, ctype, body = _http_get(
            f"{DBLP_SEARCH_API}?{params}", accept="application/json"
        )
        if status == 200 and "json" in ctype.lower():
            data = json.loads(body)
            hits = data.get("result", {}).get("hits", {}).get("hit", [])
            results: list[dict[str, str]] = []
            for h in hits:
                info = h.get("info", {})
                authors_obj = info.get("authors", {}).get("author", [])
                if isinstance(authors_obj, dict):
                    authors_obj = [authors_obj]
                authors = [
                    _strip_dblp_disambig(
                        a["text"] if isinstance(a, dict) else str(a)
                    )
                    for a in authors_obj
                ]
                results.append(
                    {
                        "key": info.get("key", ""),
                        "year": str(info.get("year", "")),
                        "venue": str(info.get("venue", "")),
                        "title": str(info.get("title", "")).rstrip("."),
                        "authors": ", ".join(authors),
                    }
                )
            return results
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError):
        pass

    # 2. Fallback to DBLP official SPARQL endpoint (no GROUP BY/ORDER BY for fast index scan).
    tokens = [t for t in re.findall(r"[A-Za-z0-9-]+", query) if t]
    years = [t for t in tokens if re.fullmatch(r"(?:19|20)\d{2}", t)]
    words = [t for t in tokens if t not in years]

    def run_sparql_search(use_phrase: bool) -> list[dict[str, str]]:
        year_triple = ""
        year_select = "?year"
        year_opt = "OPTIONAL { ?pub dblp:yearOfPublication ?year . }"
        if len(years) == 1:
            year_triple = f'?pub dblp:yearOfPublication "{years[0]}"^^xsd:gYear .'
            year_select = f'("{years[0]}" AS ?year)'
            year_opt = ""

        if use_phrase and words:
            phrase = _sparql_escape(" ".join(words).lower())
            filter_expr = f'CONTAINS(LCASE(STR(?title)), "{phrase}")'
        elif words:
            filter_expr = " && ".join(
                f'CONTAINS(LCASE(STR(?title)), "{_sparql_escape(w.lower())}")'
                for w in words
            )
        else:
            filter_expr = "true"

        sparql = f"""
PREFIX dblp: <https://dblp.org/rdf/schema#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT ?pub ?title {year_select} ?venue ?label WHERE {{
  {year_triple}
  ?pub dblp:title ?title .
  FILTER({filter_expr})
  {year_opt}
  OPTIONAL {{ ?pub dblp:publishedIn ?venue . }}
  OPTIONAL {{ ?pub rdfs:label ?label . }}
}}
LIMIT {int(limit)}
"""
        rows = _sparql_query(sparql)
        out: list[dict[str, str]] = []
        for r in rows:
            uri = r.get("pub", {}).get("value", "")
            key = _normalize_key(uri)
            label = r.get("label", {}).get("value", "")
            # rdfs:label format: "First Author et al.: Title (Year)"
            author_part = label.split(":", 1)[0].strip() if ":" in label else ""
            out.append(
                {
                    "key": key,
                    "year": r.get("year", {}).get("value", ""),
                    "venue": r.get("venue", {}).get("value", ""),
                    "title": r.get("title", {}).get("value", "").rstrip("."),
                    "authors": _strip_dblp_disambig(author_part),
                }
            )
        return out

    results = run_sparql_search(use_phrase=True)
    if not results and len(words) > 1:
        results = run_sparql_search(use_phrase=False)
    return results


def _format_bibtex_from_sparql(dblp_key: str, cite_key: str | None = None) -> str:
    uri = f"{DBLP_REC_BASE}/{dblp_key}"
    meta_sparql = f"""
PREFIX dblp: <https://dblp.org/rdf/schema#>
SELECT ?bibtexType ?title ?year ?venue ?journal ?volume ?issue ?pages ?doi ?url ?procTitle ?publisher WHERE {{
  <{uri}> dblp:title ?title .
  OPTIONAL {{ <{uri}> dblp:bibtexType ?bibtexType . }}
  OPTIONAL {{ <{uri}> dblp:yearOfPublication ?year . }}
  OPTIONAL {{ <{uri}> dblp:publishedIn ?venue . }}
  OPTIONAL {{ <{uri}> dblp:publishedInJournal ?journal . }}
  OPTIONAL {{ <{uri}> dblp:publishedInJournalVolume ?volume . }}
  OPTIONAL {{ <{uri}> dblp:publishedInJournalVolumeIssue ?issue . }}
  OPTIONAL {{ <{uri}> dblp:pagination ?pages . }}
  OPTIONAL {{ <{uri}> dblp:doi ?doi . }}
  OPTIONAL {{ <{uri}> dblp:primaryDocumentPage ?url . }}
  OPTIONAL {{
    <{uri}> dblp:publishedAsPartOf ?proc .
    OPTIONAL {{ ?proc dblp:title ?procTitle . }}
    OPTIONAL {{ ?proc dblp:publishedBy ?publisher . }}
  }}
}}
LIMIT 1
"""
    meta_rows = _sparql_query(meta_sparql)
    if not meta_rows:
        raise RuntimeError(f"Record not found on DBLP: {dblp_key}")
    row = meta_rows[0]

    auth_sparql = f"""
PREFIX dblp: <https://dblp.org/rdf/schema#>
SELECT ?ord ?name WHERE {{
  <{uri}> dblp:hasSignature ?sig .
  ?sig dblp:signatureOrdinal ?ord ;
       dblp:signatureDblpName ?name .
}}
ORDER BY ?ord
"""
    auth_rows = _sparql_query(auth_sparql)
    authors = [
        _strip_dblp_disambig(r["name"]["value"])
        for r in auth_rows
        if "name" in r
    ]

    def val(k: str) -> str:
        return row.get(k, {}).get("value", "").strip()

    btype_uri = val("bibtexType")
    entry_type = btype_uri.rsplit("#", 1)[-1].lower() if "#" in btype_uri else "misc"
    if not entry_type:
        entry_type = "misc"

    final_key = cite_key or f"DBLP:{dblp_key}"
    title = val("title").rstrip(".")
    year = val("year")
    pages = val("pages").replace("-", "--") if "-" in val("pages") and "--" not in val("pages") else val("pages")
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", val("doi"))
    url = val("url")
    journal = val("journal")
    proc_title = val("procTitle").rstrip(".")
    venue = val("venue")
    volume = val("volume")
    issue = val("issue")
    publisher = val("publisher")

    fields: list[tuple[str, str]] = []
    if authors:
        fields.append(("author", " and\n               ".join(authors)))
    if title:
        fields.append(("title", f"{{{title}}}"))
    if entry_type == "article":
        if journal or venue:
            fields.append(("journal", journal or venue))
        if volume:
            fields.append(("volume", volume))
        if issue:
            fields.append(("number", issue))
    elif entry_type in ("inproceedings", "incollection"):
        if proc_title or venue:
            fields.append(("booktitle", proc_title or venue))
        if publisher:
            fields.append(("publisher", publisher))
    else:
        if venue:
            fields.append(("howpublished", venue))
    if pages:
        fields.append(("pages", pages))
    if year:
        fields.append(("year", year))
    if doi:
        fields.append(("doi", doi))
    if url:
        fields.append(("url", url))
    fields.append(("biburl", f"{uri}.bib"))
    fields.append(("bibsource", "dblp computer science bibliography, https://dblp.org"))

    lines = [f"@{entry_type}{{{final_key},"]
    for idx, (fname, fval) in enumerate(fields):
        comma = "," if idx < len(fields) - 1 else ""
        lines.append(f"  {fname:<12} = {{{fval}}}{comma}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def fetch_bibtex(dblp_key: str, cite_key: str | None = None) -> str:
    norm_key = _normalize_key(dblp_key)

    # 1. Try direct DBLP .bib endpoint first.
    try:
        url = f"{DBLP_REC_BASE}/{norm_key}.bib?param=1"
        status, ctype, body = _http_get(url, accept="application/x-bibtex,text/plain")
        if status == 200 and body.lstrip().startswith("@") and "html" not in ctype.lower():
            bib = body.strip() + "\n"
            if cite_key:
                bib = re.sub(r"^(@[a-zA-Z]+\{)[^,]+(,)", rf"\1{cite_key}\2", bib, count=1)
            return bib
    except (urllib.error.URLError, TimeoutError):
        pass

    # 2. Fallback to DBLP official SPARQL endpoint.
    return _format_bibtex_from_sparql(norm_key, cite_key=cite_key)


def _extract_bib_keys(bib_text: str) -> set[str]:
    return set(re.findall(r"@\s*[a-zA-Z]+\s*\{\s*([^,\s]+)\s*,", bib_text))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Search DBLP and download verified BibTeX entries."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_search = sub.add_parser("search", help="Search DBLP publications")
    p_search.add_argument("query", help="Paper title or keywords (optionally with year)")
    p_search.add_argument("--limit", type=int, default=5, help="Max results (default: 5)")

    p_bib = sub.add_parser("bib", help="Download a BibTeX entry from DBLP")
    p_bib.add_argument(
        "dblp_key",
        help="DBLP key or rec URL, e.g. conf/conext/Hoiland-Jorgensen18",
    )
    p_bib.add_argument("--key", default=None, help="Optional custom BibTeX citation key")
    p_bib.add_argument(
        "--append",
        default=None,
        help="Optional target .bib file to append entry (skips if key already exists)",
    )

    args = parser.parse_args(argv)

    try:
        if args.cmd == "search":
            hits = search_dblp(args.query, limit=args.limit)
            if not hits:
                print("No matching DBLP records found.", file=sys.stderr)
                return 1
            for idx, h in enumerate(hits, start=1):
                print(
                    f"[{idx}] key={h['key']} | year={h['year']} | venue={h['venue']}\n"
                    f"    title={h['title']}\n"
                    f"    authors={h['authors']}"
                )
            return 0

        if args.cmd == "bib":
            bib = fetch_bibtex(args.dblp_key, cite_key=args.key)
            if args.append:
                target = Path(args.append)
                existing = target.read_text(encoding="utf-8") if target.exists() else ""
                new_keys = _extract_bib_keys(bib)
                existing_keys = _extract_bib_keys(existing)
                dup = new_keys & existing_keys
                if dup:
                    print(
                        f"SKIP: citation key(s) already exist in {target}: {', '.join(sorted(dup))}",
                        file=sys.stderr,
                    )
                    return 0
                sep = "\n" if existing and not existing.endswith("\n\n") else ""
                if existing and not existing.endswith("\n"):
                    sep = "\n\n"
                target.write_text(existing + sep + bib, encoding="utf-8")
                print(f"APPENDED to {target}: {', '.join(sorted(new_keys))}")
            else:
                sys.stdout.write(bib)
            return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
