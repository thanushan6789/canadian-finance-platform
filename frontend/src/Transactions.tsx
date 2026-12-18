import { useState } from "react";
import { api } from "./api";

type PreviewRow = { line: number; errors: string[]; duplicate_of: string | null; date: string | null; amount: string | null; description: string | null };
type Preview = { file_sha256: string; summary: { total: number; importable: number; duplicates: number; errors: number }; rows: PreviewRow[] };
type Tx = { id: string; date: string; amount: string; description: string };

function toB64(buf: ArrayBuffer) {
  let s = ""; const b = new Uint8Array(buf);
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s);
}

export function Transactions() {
  const [accountId, setAccountId] = useState(""); const [file, setFile] = useState<File | null>(null);
  const [m, setM] = useState({ date: "Date", description: "Description", amount: "Amount", date_format: "%Y-%m-%d" });
  const [preview, setPreview] = useState<Preview | null>(null); const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  const [txs, setTxs] = useState<Tx[]>([]); const [busy, setBusy] = useState(false);

  async function body() {
    if (!file) throw new Error("Choose a CSV or XLSX file");
    return JSON.stringify({ account_id: accountId, filename: file.name, content_b64: toB64(await file.arrayBuffer()), mapping: m });
  }
  async function doPreview(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setMsg(""); setPreview(null); setBusy(true);
    try { setPreview(await api<Preview>("/api/imports/preview", { method: "POST", body: await body() })); } catch (x) { setErr((x as Error).message); }
    setBusy(false);
  }
  async function approve() {
    setErr(""); setBusy(true);
    try {
      const r = await api<{ imported: number; skipped_duplicates: number; errors: number }>("/api/imports/commit", { method: "POST", body: await body() });
      setMsg(`Imported ${r.imported}; skipped ${r.skipped_duplicates} duplicates; ${r.errors} rows had errors.`); setPreview(null); await load();
    } catch (x) { setErr((x as Error).message); }
    setBusy(false);
  }
  async function load() { try { setTxs(await api<Tx[]>(`/api/transactions?account_id=${encodeURIComponent(accountId)}`)); } catch (x) { setErr((x as Error).message); } }

  return (<section><h2>Transactions</h2>
    <form onSubmit={doPreview}>
      <label>Account ID <input value={accountId} onChange={e => setAccountId(e.target.value)} required /></label>
      <label>File (.csv or .xlsx) <input type="file" accept=".csv,.xlsx" onChange={e => setFile(e.target.files?.[0] ?? null)} /></label>
      {(["date", "description", "amount", "date_format"] as const).map(k =>
        <label key={k}>{k === "date_format" ? "Date format (strptime)" : `${k} column`} <input value={m[k]} onChange={e => setM({ ...m, [k]: e.target.value })} /></label>)}
      <button type="submit" disabled={busy}>Preview import</button>
    </form>
    {err && <p role="alert">{err}</p>}{msg && <p role="status">{msg}</p>}
    {preview && (<div><h3>Preview (nothing saved yet)</h3>
      <p>{preview.summary.importable} importable, {preview.summary.duplicates} duplicates, {preview.summary.errors} errors of {preview.summary.total}.</p>
      <table><thead><tr><th>Line</th><th>Date</th><th>Amount</th><th>Description</th><th>Status</th></tr></thead><tbody>
        {preview.rows.map(r => <tr key={r.line}><td>{r.line}</td><td>{r.date}</td><td>{r.amount}</td><td>{r.description}</td>
          <td>{r.errors.length ? r.errors.join("; ") : r.duplicate_of ? "duplicate (skipped)" : "ok"}</td></tr>)}</tbody></table>
      <button onClick={approve} disabled={busy || preview.summary.importable === 0}>Approve and import {preview.summary.importable} rows</button></div>)}
    <h3>Recent</h3><button onClick={load} disabled={!accountId}>Load transactions</button>
    {txs.length === 0 ? <p>No transactions loaded.</p> : <table><tbody>{txs.map(t => <tr key={t.id}><td>{t.date}</td><td>{t.amount}</td><td>{t.description}</td></tr>)}</tbody></table>}
  </section>);
}
