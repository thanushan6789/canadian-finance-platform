import { useState } from "react";
import { api } from "./api";

const post = (p: string, b: unknown) => api(p, { method: "POST", body: JSON.stringify(b) });
function useCall() {
  const [data, setData] = useState<unknown>(null); const [err, setErr] = useState("");
  async function run(fn: () => Promise<unknown>) { setErr(""); try { setData(await fn()); } catch (x) { setErr((x as Error).message); } }
  return { data, err, run };
}
function Out({ data, err }: { data: unknown; err: string }) {
  return err ? <p role="alert">{err}</p> : data ? <pre aria-live="polite">{JSON.stringify(data, (k, v) => (k === "zip_b64" ? "(download below)" : v), 2)}</pre> : null;
}

export function TaxReturnTools() {
  const [f, setF] = useState({ year: "2026", inclusion_rate: "", employment: "0", rrsp_contributions: "0", rrsp_deduction_limit: "0", net_capital_loss_carryforward: "0", dividends_eligible: "0", dividends_other: "0", dividend_rates_confirmed: "false" });
  const [slips, setSlips] = useState('{"year":2026,"t5008":[],"income_totals":{"interest":"0.00","dividend":"0.00"}}');
  const c = useCall(); const [zip, setZip] = useState<{ filename: string; zip_b64: string } | null>(null);
  const body = () => ({ ...f, year: +f.year, dividend_rates_confirmed: f.dividend_rates_confirmed === "true" });
  return (<section><h2>Return preparation (review only, nothing is filed)</h2>
    <p>Leave inclusion rate blank to use the verified rule for the year (shown in the flags), or enter a rate you confirmed on canada.ca. Dividend gross-up/credits are not implemented and are flagged.</p>
    <form onSubmit={e => { e.preventDefault(); c.run(() => post("/api/tax/proposed-t1", body())); }}>
      {Object.entries(f).map(([k, v]) => <label key={k}>{k.replace(/_/g, " ")} <input value={v} onChange={e => setF({ ...f, [k]: e.target.value })} required={k !== "inclusion_rate"} /></label>)}
      <button type="submit">Proposed T1 figures</button>
      <button type="button" onClick={() => c.run(async () => { const r = await post("/api/tax/evidence-package", body()) as { filename: string; zip_b64: string }; setZip(r); return r; })}>Build evidence package</button></form>
    {zip && <a download={zip.filename} href={`data:application/zip;base64,${zip.zip_b64}`}>Download {zip.filename}</a>}
    <h3>Slip reconciliation (T5008 / T5 / T3 totals you type from your slips)</h3>
    <label>Slips JSON <textarea rows={6} value={slips} onChange={e => setSlips(e.target.value)} /></label>
    <button onClick={() => c.run(() => post("/api/tax/reconcile-slips", JSON.parse(slips)))}>Reconcile</button>
    <button onClick={() => c.run(() => api("/api/tax/unverified"))}>Show unverified items</button><Out data={c.data} err={c.err} /></section>);
}

export function BrokerageImport() {
  const [aid, setAid] = useState(""); const [file, setFile] = useState<File | null>(null);
  const [m, setM] = useState({ date: "Date", symbol: "Symbol", kind: "Type", quantity: "Quantity", amount: "Amount", fees: "Fee" }); const c = useCall();
  async function body() {
    if (!file) throw new Error("Choose a file"); const b = new Uint8Array(await file.arrayBuffer()); let s = "";
    for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
    return { account_id: aid, filename: file.name, content_b64: btoa(s), mapping: m };
  }
  return (<section><h3>Brokerage CSV/XLSX import</h3><p>Map your export&apos;s column names below; preview first, then approve. Unknown activity types are rejected, not guessed.</p>
    <label>Investment account ID <input value={aid} onChange={e => setAid(e.target.value)} /></label>
    <label>File <input type="file" accept=".csv,.xlsx" onChange={e => setFile(e.target.files?.[0] ?? null)} /></label>
    {Object.entries(m).map(([k, v]) => <label key={k}>{k} column <input value={v} onChange={e => setM({ ...m, [k]: e.target.value })} /></label>)}
    <button onClick={() => c.run(async () => post("/api/brokerage/preview", await body()))}>Preview</button>
    <button onClick={() => c.run(async () => post("/api/brokerage/commit", await body()))}>Approve and import</button>
    <button onClick={() => c.run(() => api(`/api/investments/income-summary?year=${new Date().getFullYear()}`))}>Income summary (this year)</button><Out data={c.data} err={c.err} /></section>);
}

export function Settings() {
  const [pw, setPw] = useState(""); const c = useCall();
  return (<section><h2>Settings</h2>
    <button onClick={() => c.run(() => api("/api/settings"))}>Show settings</button>
    <button onClick={() => c.run(() => api("/api/audit?limit=100"))}>Audit log</button>
    <form onSubmit={e => { e.preventDefault(); c.run(() => post("/api/backup", { passphrase: pw })); }}>
      <label>Backup passphrase (12+ chars; you must remember it) <input type="password" minLength={12} value={pw} onChange={e => setPw(e.target.value)} required /></label>
      <button type="submit">Create encrypted backup</button></form>
    <p>Copy backups to another drive. Restore with scripts/restore_backup.py (see docs/INSTALL-WINDOWS.md). AI assistant: not implemented.</p><Out data={c.data} err={c.err} /></section>);
}
