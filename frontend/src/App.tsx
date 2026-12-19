import { useEffect, useState } from "react";
import { api, login, setup } from "./api";
import { Accounts, Retirement, TaxCentre } from "./Pages";
import { Transactions } from "./Transactions";
import { BrokerageImport, Settings, TaxReturnTools } from "./Pages3";
import { AiAssistant, useAiEnabled } from "./AiPage";
import { Budgets, Documents, Goals, Investments, Properties } from "./Pages2";

const BASE_NAV = ["Dashboard", "Accounts", "Transactions", "Budgets", "Documents", "Properties", "Investments", "Tax Centre", "Retirement", "Settings"] as const;
const NAV_ALL = [...BASE_NAV, "AI Assistant"] as const;
type Page = (typeof NAV_ALL)[number];

function Auth({ onDone }: { onDone: () => void }) {
  const [needsSetup, setNeedsSetup] = useState<boolean | null>(null);
  const [u, setU] = useState(""); const [p, setP] = useState(""); const [err, setErr] = useState("");
  useEffect(() => { api<{ setup_complete: boolean }>("/api/auth/status").then(s => setNeedsSetup(!s.setup_complete)).catch(e => setErr(String(e))); }, []);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr("");
    try { if (needsSetup) await setup(u, p); await login(u, p); onDone(); } catch (x) { setErr((x as Error).message); }
  }
  if (needsSetup === null) return <p role="status">Loading…</p>;
  return (
    <form onSubmit={submit} aria-labelledby="auth-h">
      <h1 id="auth-h">{needsSetup ? "Create your local account" : "Sign in"}</h1>
      <label>Username <input value={u} onChange={e => setU(e.target.value)} autoComplete="username" required /></label>
      <label>Password <input type="password" value={p} onChange={e => setP(e.target.value)} autoComplete={needsSetup ? "new-password" : "current-password"} minLength={needsSetup ? 12 : 1} required /></label>
      {err && <p role="alert">{err}</p>}
      <button type="submit">{needsSetup ? "Create account" : "Sign in"}</button>
    </form>
  );
}

type Dash = { net_worth: Record<string, string>; this_month: Record<string, string>; mortgage_renewals: { property_id: string; renewal_date: string }[];
  property_equity: { total: string; note: string }; upcoming_bills: { description: string; amount: string; due: string }[]; investments_note: string };
function Dashboard() {
  const [d, setD] = useState<Dash | null>(null); const [err, setErr] = useState("");
  useEffect(() => { api<Dash>("/api/dashboard").then(setD).catch(e => setErr(e.message)); }, []);
  if (err) return <p role="alert">{err}</p>;
  if (!d) return <p role="status">Loading…</p>;
  const money = (v: string) => Number(v).toLocaleString("en-CA", { style: "currency", currency: "CAD" });
  return (<section aria-label="Dashboard"><h2>Net worth</h2>
    <table><caption>Balance sheet (CAD accounts only)</caption><tbody>
      <tr><th scope="row">Assets</th><td>{money(d.net_worth.assets)}</td></tr>
      <tr><th scope="row">Liabilities</th><td>{money(d.net_worth.liabilities)}</td></tr>
      <tr><th scope="row">Net worth</th><td>{money(d.net_worth.net_worth)}</td></tr></tbody></table>
    <h2>This month</h2>
    <table><caption>Cash flow (transfers excluded)</caption><tbody>
      <tr><th scope="row">Income</th><td>{money(d.this_month.income)}</td></tr>
      <tr><th scope="row">Expenses</th><td>{money(d.this_month.expense)}</td></tr>
      <tr><th scope="row">Net</th><td>{money(d.this_month.net)}</td></tr></tbody></table>
    <h2>Property equity</h2><p>{money(d.property_equity.total)} <small>{d.property_equity.note}</small></p>
    <h2>Upcoming bills (30 days)</h2>
    {d.upcoming_bills.length === 0 ? <p>No confirmed recurring bills due.</p> : <ul>{d.upcoming_bills.map((b, i) => <li key={i}>{b.due}: {b.description} {money(b.amount)}</li>)}</ul>}
    <h2>Investments</h2><p>{d.investments_note}</p>
    <h2>Mortgage renewals</h2>
    {d.mortgage_renewals.length === 0 ? <p>No upcoming renewals.</p> : <ul>{d.mortgage_renewals.map(r => <li key={r.property_id}>{r.renewal_date} (property {r.property_id.slice(0, 8)})</li>)}</ul>}
  </section>);
}

function Placeholder({ name }: { name: string }) { return <p>{name}: not implemented yet.</p>; }

export function App() {
  const [authed, setAuthed] = useState(false); const [page, setPage] = useState<Page>("Dashboard"); const aiOn = useAiEnabled(authed);
  if (!authed) return <main><Auth onDone={() => setAuthed(true)} /></main>;
  return (
    <div style={{ display: "flex", gap: 24 }}>
      <nav aria-label="Main"><ul style={{ listStyle: "none", padding: 8 }}>{(aiOn ? NAV_ALL : BASE_NAV).map(n =>
        <li key={n}><button aria-current={page === n ? "page" : undefined} onClick={() => setPage(n)}>{n}</button></li>)}</ul></nav>
      <main>{page === "Dashboard" ? <Dashboard /> : page === "Accounts" ? <Accounts /> : page === "Transactions" ? <Transactions /> : page === "Budgets" ? <><Budgets /><Goals /></> : page === "Documents" ? <Documents /> : page === "Properties" ? <Properties /> : page === "Investments" ? <><Investments /><BrokerageImport /></> : page === "Settings" ? <Settings /> : page === "Tax Centre" ? <><TaxCentre /><TaxReturnTools /></> : page === "Retirement" ? <Retirement /> : page === "AI Assistant" && aiOn ? <AiAssistant /> : <Placeholder name={page} />}</main>
    </div>
  );
}
