import { useState } from "react";
import { api } from "./api";

function Result({ data, err }: { data: unknown; err: string }) {
  if (err) return <p role="alert">{err}</p>;
  return data ? <pre aria-live="polite">{JSON.stringify(data, null, 2)}</pre> : <p>No results yet.</p>;
}

export function TaxCentre() {
  const [year, setYear] = useState("2026"); const [income, setIncome] = useState("");
  const [data, setData] = useState<unknown>(null); const [err, setErr] = useState("");
  async function run(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setData(null);
    try { setData(await api(`/api/tax/estimate?year=${encodeURIComponent(year)}&taxable_income=${encodeURIComponent(income)}`)); }
    catch (x) { setErr((x as Error).message); }
  }
  return (<section><h2>Tax Centre</h2>
    <p>Estimates use verified rules with source links. They are not a filed return and omit credits listed as unverified.</p>
    <form onSubmit={run}><label>Tax year <input value={year} onChange={e => setYear(e.target.value)} /></label>
      <label>Taxable income (CAD) <input value={income} onChange={e => setIncome(e.target.value)} inputMode="decimal" required /></label>
      <button type="submit">Estimate</button></form><Result data={data} err={err} /></section>);
}

export function Retirement() {
  const [f, setF] = useState({ current_age: "40", retirement_age: "65", end_age: "95", current_assets: "0", annual_contribution: "0",
    annual_spending: "0", annual_pension_income: "0", nominal_return: "0.05", inflation: "0.02" });
  const [data, setData] = useState<unknown>(null); const [err, setErr] = useState("");
  async function run(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setData(null);
    const body = { ...f, current_age: +f.current_age, retirement_age: +f.retirement_age, end_age: +f.end_age };
    try { setData(await api("/api/retirement/scenarios", { method: "POST", body: JSON.stringify(body) })); } catch (x) { setErr((x as Error).message); }
  }
  return (<section><h2>Retirement</h2><p>All inputs are assumptions, not facts. Returns are not guaranteed.</p>
    <form onSubmit={run}>{Object.entries(f).map(([k, v]) =>
      <label key={k}>{k.replace(/_/g, " ")} <input value={v} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>)}
      <button type="submit">Project three scenarios</button></form><Result data={data} err={err} /></section>);
}

export function Accounts() {
  const [name, setName] = useState(""); const [kind, setKind] = useState("bank");
  const [list, setList] = useState<{ id: string; name: string; kind: string }[]>([]); const [err, setErr] = useState("");
  async function load() { try { setList(await api("/api/accounts")); } catch (x) { setErr((x as Error).message); } }
  async function add(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try { await api("/api/accounts", { method: "POST", body: JSON.stringify({ name, kind }) }); setName(""); await load(); } catch (x) { setErr((x as Error).message); }
  }
  return (<section><h2>Accounts</h2>
    <form onSubmit={add}><label>Name <input value={name} onChange={e => setName(e.target.value)} required /></label>
      <label>Type <select value={kind} onChange={e => setKind(e.target.value)}>{["bank", "credit_card", "cash", "investment", "property", "mortgage"].map(k => <option key={k}>{k}</option>)}</select></label>
      <button type="submit">Add account</button></form>
    <button onClick={load}>Refresh</button>{err && <p role="alert">{err}</p>}
    {list.length === 0 ? <p>No accounts yet.</p> : <ul>{list.map(a => <li key={a.id}>{a.name} ({a.kind})</li>)}</ul>}</section>);
}
