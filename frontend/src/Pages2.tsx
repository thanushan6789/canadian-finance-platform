import { useState } from "react";
import { api } from "./api";

function useCall<T>() {
  const [data, setData] = useState<T | null>(null); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  async function run(fn: () => Promise<T>) { setErr(""); setBusy(true); try { setData(await fn()); } catch (x) { setErr((x as Error).message); } setBusy(false); }
  return { data, err, busy, run };
}
function Out({ data, err }: { data: unknown; err: string }) {
  if (err) return <p role="alert">{err}</p>;
  return data ? <pre aria-live="polite">{JSON.stringify(data, null, 2)}</pre> : null;
}
const post = (path: string, body: unknown) => api(path, { method: "POST", body: JSON.stringify(body) });

export function Budgets() {
  const [cat, setCat] = useState(""); const [amt, setAmt] = useState(""); const [kw, setKw] = useState("");
  const [year, setYear] = useState(String(new Date().getFullYear())); const [month, setMonth] = useState(String(new Date().getMonth() + 1));
  const c = useCall<unknown>();
  return (<section><h2>Budgets</h2>
    <form onSubmit={e => { e.preventDefault(); c.run(() => post("/api/budgets", { category: cat, monthly_amount: amt })); }}>
      <label>Category <input value={cat} onChange={e => setCat(e.target.value)} required /></label>
      <label>Monthly amount (CAD) <input value={amt} onChange={e => setAmt(e.target.value)} inputMode="decimal" required /></label><button type="submit">Set budget</button></form>
    <form onSubmit={e => { e.preventDefault(); c.run(() => post("/api/category-rules", { keyword: kw, category: cat })); }}>
      <label>If description contains <input value={kw} onChange={e => setKw(e.target.value)} required /></label><button type="submit">Add rule for category above</button></form>
    <form onSubmit={e => { e.preventDefault(); c.run(() => api(`/api/budgets/status?year=${year}&month=${month}`)); }}>
      <label>Year <input value={year} onChange={e => setYear(e.target.value)} /></label><label>Month <input value={month} onChange={e => setMonth(e.target.value)} /></label>
      <button type="submit">Show status</button></form><Out data={c.data} err={c.err} /></section>);
}

export function Documents() {
  const [pw, setPw] = useState(""); const [file, setFile] = useState<File | null>(null); const [q, setQ] = useState(""); const c = useCall<unknown>();
  async function upload() {
    if (!file) throw new Error("Choose a file");
    const b = new Uint8Array(await file.arrayBuffer()); let s = ""; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
    return post("/api/documents", { filename: file.name, content_b64: btoa(s) });
  }
  return (<section><h2>Document Vault</h2><p>Files are encrypted on this computer. Extracted text is for your review only and is never committed automatically.</p>
    <form onSubmit={e => { e.preventDefault(); c.run(() => post("/api/vault/unlock", { passphrase: pw })); }}>
      <label>Vault passphrase (12+ chars; kept in memory only) <input type="password" value={pw} onChange={e => setPw(e.target.value)} minLength={12} required /></label><button type="submit">Unlock</button></form>
    <button onClick={() => c.run(() => post("/api/vault/lock", {}))}>Lock</button>
    <form onSubmit={e => { e.preventDefault(); c.run(upload); }}><label>Document (pdf, csv, xlsx, image) <input type="file" onChange={e => setFile(e.target.files?.[0] ?? null)} /></label><button type="submit">Encrypt and store</button></form>
    <form onSubmit={e => { e.preventDefault(); c.run(() => api(`/api/documents?q=${encodeURIComponent(q)}`)); }}><label>Search <input value={q} onChange={e => setQ(e.target.value)} /></label><button type="submit">Search</button></form>
    <Out data={c.data} err={c.err} /></section>);
}

export function Properties() {
  const [f, setF] = useState({ name: "", kind: "principal", purchase_price: "", purchase_date: "", current_value: "", valued_on: "" });
  const [pid, setPid] = useState(""); const c = useCall<unknown>();
  return (<section><h2>Properties</h2>
    <form onSubmit={e => { e.preventDefault(); c.run(() => post("/api/properties", f)); }}>
      {Object.entries(f).map(([k, v]) => <label key={k}>{k.replace(/_/g, " ")} {k === "kind"
        ? <select value={v} onChange={e => setF({ ...f, kind: e.target.value })}><option>principal</option><option>rental</option></select>
        : <input value={v} type={k.endsWith("date") || k === "valued_on" ? "date" : "text"} onChange={e => setF({ ...f, [k]: e.target.value })} required />}</label>)}
      <button type="submit">Add property</button></form>
    <label>Property ID <input value={pid} onChange={e => setPid(e.target.value)} /></label>
    <button onClick={() => c.run(() => api(`/api/properties/${pid}/summary`))} disabled={!pid}>Summary (equity, renewal)</button>
    <button onClick={() => c.run(() => api(`/api/properties/${pid}/rental-report?year=${new Date().getFullYear()}`))} disabled={!pid}>Rental report</button>
    <Out data={c.data} err={c.err} /></section>);
}

export function Investments() {
  const [name, setName] = useState(""); const [t, setT] = useState("NONREG"); const [aid, setAid] = useState("");
  const [e, setE] = useState({ symbol: "", kind: "buy", day: "", quantity: "0", amount: "0", fees: "0" }); const c = useCall<unknown>();
  return (<section><h2>Investments</h2><p>Capital gains are tracked for non-registered accounts only. Cost base is calculated here, not taken from slips.</p>
    <form onSubmit={ev => { ev.preventDefault(); c.run(() => post("/api/investment-accounts", { name, tax_type: t })); }}>
      <label>Name <input value={name} onChange={ev => setName(ev.target.value)} required /></label>
      <label>Type <select value={t} onChange={ev => setT(ev.target.value)}>{["TFSA", "RRSP", "FHSA", "NONREG", "OTHER"].map(x => <option key={x}>{x}</option>)}</select></label>
      <button type="submit">Add investment account</button></form>
    <label>Investment account ID <input value={aid} onChange={ev => setAid(ev.target.value)} /></label>
    <form onSubmit={ev => { ev.preventDefault(); c.run(() => post(`/api/investment-accounts/${aid}/events`, e)); }}>
      {Object.entries(e).map(([k, v]) => <label key={k}>{k} {k === "kind"
        ? <select value={v} onChange={ev => setE({ ...e, kind: ev.target.value })}>{["buy", "sell", "reinvest", "roc", "split", "dividend", "interest", "fee"].map(x => <option key={x}>{x}</option>)}</select>
        : <input value={v} type={k === "day" ? "date" : "text"} onChange={ev => setE({ ...e, [k]: ev.target.value })} required />}</label>)}
      <button type="submit" disabled={!aid}>Record event</button></form>
    <button onClick={() => c.run(() => api(`/api/investment-accounts/${aid}/positions`))} disabled={!aid}>Show positions and gains</button>
    <Out data={c.data} err={c.err} /></section>);
}

export function Goals() {
  const [f, setF] = useState({ name: "", target_amount: "", current_amount: "0", monthly_contribution: "0", target_date: "" }); const c = useCall<unknown>();
  return (<section><h2>Goals, bills and reconciliation</h2>
    <form onSubmit={e => { e.preventDefault(); c.run(() => post("/api/goals", f)); }}>
      {Object.entries(f).map(([k, v]) => <label key={k}>{k.replace(/_/g, " ")} <input value={v} type={k === "target_date" ? "date" : "text"} onChange={e => setF({ ...f, [k]: e.target.value })} required /></label>)}
      <button type="submit">Add goal</button></form>
    <button onClick={() => c.run(() => api("/api/goals"))}>List goals</button>
    <button onClick={() => c.run(() => api("/api/recurring/candidates"))}>Find recurring bill candidates</button>
    <button onClick={() => c.run(() => api("/api/recurring/upcoming?days=30"))}>Upcoming bills (30 days)</button><Out data={c.data} err={c.err} /></section>);
}
