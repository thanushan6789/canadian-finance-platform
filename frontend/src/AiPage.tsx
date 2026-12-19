import { useEffect, useState } from "react";
import { api } from "./api";

type Status = { enabled: boolean; categories: string[]; consents: Record<string, string[]>; note: string };
type Reply = { answer: string; citations: string[]; tools_used: string[]; warnings: string[]; provider: string; note: string };

export function useAiEnabled(authed: boolean) {
  const [on, setOn] = useState(false);
  useEffect(() => { if (authed) api<Status>("/api/ai/status").then(s => setOn(s.enabled)).catch(() => setOn(false)); }, [authed]);
  return on;
}

export function AiAssistant() {
  const [st, setSt] = useState<Status | null>(null);
  const [q, setQ] = useState("");
  const [provider, setProvider] = useState("ollama");
  const [log, setLog] = useState<{ q: string; r?: Reply; err?: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [cats, setCats] = useState<string[]>([]);
  const load = () => api<Status>("/api/ai/status").then(setSt);
  useEffect(() => { load(); }, []);

  const send = async () => {
    if (!q.trim()) return;
    const question = q; setQ(""); setBusy(true);
    try { const r = await api<Reply>("/api/ai/chat", { method: "POST", body: JSON.stringify({ question, provider }) }); setLog(l => [...l, { q: question, r }]); }
    catch (e) { setLog(l => [...l, { q: question, err: (e as Error).message }]); }
    setBusy(false);
  };
  const grant = async (grantIt: boolean) => {
    await api("/api/ai/consent", { method: "POST", body: JSON.stringify({ provider, categories: cats, grant: grantIt }) }); load();
  };
  const cloud = provider !== "ollama";

  return (
    <section aria-labelledby="ai-h">
      <h1 id="ai-h">AI Assistant</h1>
      <p>Explains your data using the app's own calculations. It is read-only: it cannot change records, file taxes, move money or trade. Verify figures in the app.</p>
      <label>Provider{" "}
        <select value={provider} onChange={e => setProvider(e.target.value)}>
          <option value="ollama">Local (Ollama) — data stays on this PC</option>
          <option value="openai">OpenAI — cloud, needs consent</option>
          <option value="anthropic">Anthropic — cloud, needs consent</option>
        </select>
      </label>
      {cloud && st && (
        <fieldset>
          <legend>Cloud consent for {provider}: data categories that may be sent (redacted)</legend>
          {st.categories.map(c => (
            <label key={c} style={{ marginRight: 12 }}>
              <input type="checkbox" checked={cats.includes(c)} onChange={e => setCats(e.target.checked ? [...cats, c] : cats.filter(x => x !== c))} /> {c}
            </label>))}
          <div>Currently granted: {(st.consents[provider] ?? []).join(", ") || "none"}</div>
          <button onClick={() => grant(true)} disabled={!cats.length}>Grant</button>{" "}
          <button onClick={() => grant(false)}>Revoke all</button>
        </fieldset>)}
      <div aria-live="polite">
        {log.map((m, i) => (
          <div key={i}><p><strong>You:</strong> {m.q}</p>
            {m.err && <p role="alert">Error: {m.err}</p>}
            {m.r && <><p><strong>Assistant:</strong> {m.r.answer}</p>
              {m.r.citations.length > 0 && <p>Sources: {m.r.citations.join(", ")}</p>}
              {m.r.warnings.map((w, j) => <p key={j} role="alert">⚠ {w}</p>)}</>}
          </div>))}
      </div>
      <form onSubmit={e => { e.preventDefault(); send(); }}>
        <label>Question <input value={q} onChange={e => setQ(e.target.value)} style={{ width: "60%" }} /></label>{" "}
        <button disabled={busy}>{busy ? "Thinking…" : "Ask"}</button>
      </form>
    </section>
  );
}
