"""CRA evidence package: deterministic manifest (inputs, rules with sources, document hashes) + CSV tables.
Includes only what the user selects; document files are referenced by SHA-256, not copied in."""
import csv, hashlib, io, json, zipfile


def manifest(year: int, inputs: dict, rules: list[dict], documents: list[dict], results: dict, flags: list[str]) -> dict:
    body = {"tax_year": year, "inputs": inputs, "rules_used": sorted(rules, key=lambda r: (r["jurisdiction"], r["rule_id"])),
            "source_documents": sorted(documents, key=lambda d: d["sha256"]), "results": results, "review_flags": flags,
            "disclaimer": "Prepared for review; not a filed return; verify against official CRA sources."}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
    return {**body, "manifest_sha256": hashlib.sha256(canonical.encode()).hexdigest()}


def build_zip(man: dict, tables: dict[str, list[dict]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(man, indent=2, sort_keys=True, default=str))
        for name, rows in tables.items():
            if not rows: continue
            out = io.StringIO(); w = csv.DictWriter(out, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
            z.writestr(f"{name}.csv", out.getvalue())
    return buf.getvalue()
