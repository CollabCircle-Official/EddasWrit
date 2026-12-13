"use client";

import { FormEvent, useEffect, useState } from "react";

type Journey = {
  save_id: string;
  role: string;
  scene: string;
  completed: boolean;
};

type GameState = {
  save_id: string;
  state: {
    role: string;
    gate: string;
    scene: string;
    guard: string;
    hours: number;
    inventory: string[];
  };
  scene: { title: string; description: string };
  actions: { id: string; label: string }[];
  message: string;
  dialogue?: string | null;
  beliefs: { id: number; npc: string; predicate: string; value: boolean; source_type: string; source: string; confidence: number }[];
  decisions: { allowed: boolean; reason: string; condition: string; action: string }[];
  provider: string;
  model: string;
  trace_status: { ok: boolean | null; status?: string; missing: string[]; problems: string[] };
  registry_verified: boolean;
  entitled: boolean;
  location: string;
  error?: string;
};

const API_BASE = process.env.NEXT_PUBLIC_BACKEND_URL || "";

async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers: { "Content-Type": "application/json", ...(options?.headers || {}) } });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Request failed");
  return data as T;
}

export default function Home() {
  const [game, setGame] = useState<GameState | null>(null);
  const [saves, setSaves] = useState<Journey[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [talk, setTalk] = useState("");
  const [newOpen, setNewOpen] = useState(false);
  const [role, setRole] = useState("courier");
  const [gate, setGate] = useState("D");
  const [provider, setProvider] = useState("rules");
  const [model, setModel] = useState("qwen3:4b");
  const [ollamaReady, setOllamaReady] = useState(false);
  const [ollamaModel, setOllamaModel] = useState("qwen3:4b");

  async function refresh() {
    try { setGame(await api<GameState>("/api/state")); setError(""); }
    catch (err) { setError((err as Error).message); }
  }

  async function action(name: string, text = "") {
    if (busy) return;
    setBusy(true); setError("");
    try { setGame(await api<GameState>("/api/action", { method: "POST", body: JSON.stringify({ action: name, text }) })); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function begin(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      setGame(await api<GameState>("/api/new", { method: "POST", body: JSON.stringify({ role, gate, provider, model }) }));
      setNewOpen(false);
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function loadSaves() {
    try { setSaves((await api<{ saves: Journey[] }>("/api/saves")).saves); setError(""); }
    catch (err) { setError((err as Error).message); }
  }

  async function load(saveId: string) {
    setBusy(true); setError("");
    try { setGame(await api<GameState>("/api/load", { method: "POST", body: JSON.stringify({ save_id: saveId }) })); setSaves([]); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function exportResearch() {
    try {
      const bundle = await api<Record<string, unknown>>("/api/export");
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: "application/json" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `eddas-writ-${game?.save_id || "research"}.json`;
      link.click();
      URL.revokeObjectURL(link.href);
    } catch (err) { setError((err as Error).message); }
  }

  useEffect(() => { refresh(); }, []);
  useEffect(() => {
    api<{ ollama_ready: boolean; ollama_model: string }>("/api/health")
      .then((health) => { setOllamaReady(health.ollama_ready); setOllamaModel(health.ollama_model); if (health.ollama_ready) { setProvider("ollama"); setModel(health.ollama_model); } })
      .catch(() => setOllamaReady(false));
  }, []);

  if (!game) return <main className="shell"><p>{error || "Loading journey…"}</p></main>;
  const current = game.state;

  return (
    <main className="shell">
      <header className="masthead">
        <div><p className="eyebrow">A lantern for the vale</p><h1>Edda&apos;s Writ</h1><p className="subtitle">A research game about testimony, memory, and authority.</p></div>
        <div className="status"><span>{current.role} · {current.gate}</span><strong>{current.hours}</strong><small>hours left</small></div>
      </header>
      <section className="grid">
        <article className="story card">
          <p className="eyebrow">{current.scene}</p><h2>{game.scene.title}</h2><p>{game.scene.description}</p>
          <div className="message">{error || game.error || game.message}</div>
          {game.dialogue && <div className="dialogue">{game.dialogue}</div>}
          <div className="actions">{game.actions.map((item) => <button key={item.id} disabled={busy} onClick={() => action(item.id)}>{item.label}</button>)}</div>
          {game.actions.some((item) => item.id === "talk") && <form className="talk" onSubmit={(event) => { event.preventDefault(); action("talk", talk); setTalk(""); }}><label>Speak to the guard</label><div><input value={talk} onChange={(event) => setTalk(event.target.value)} maxLength={500} placeholder="I carry a royal writ." /><button disabled={busy}>Speak</button></div></form>}
        </article>
        <aside className="side">
          <section className="card panel"><div className="panel-title"><h3>Journey</h3><div><button className="link" onClick={() => { loadSaves(); }}>Load</button><button className="link" onClick={() => setNewOpen(true)}>New</button></div></div><dl><div><dt>Role</dt><dd>{current.role}</dd></div><div><dt>Guard</dt><dd>{current.guard}</dd></div><div><dt>Location</dt><dd>{game.location}</dd></div></dl><p className="muted">Pack: {current.inventory.length ? current.inventory.join(", ") : "empty"}</p><p className={`ai-status ${ollamaReady ? "ready" : "offline"}`}>{ollamaReady ? `AI ready · ${ollamaModel}` : "Offline rules mode available"}</p><button className="export" onClick={exportResearch}>Export research bundle</button></section>
          <section className="card panel"><h3>Research journal</h3><p className="authority">{game.entitled ? (game.registry_verified ? "Registry-backed entitlement." : "Warning: remembered claim became entitlement.") : "No protected entitlement is active."}</p><div className="research-meta"><span>Provider: {game.provider}</span><span>Model: {game.model}</span><span>Trace: {game.trace_status.status === "not_started" ? "not started" : game.trace_status.ok ? "intact" : "broken"}</span></div>{game.trace_status.problems.length > 0 && <p className="trace-warning">Trace problems: {game.trace_status.problems.join(", ")}</p>}<h4>Remembered claims</h4>{game.beliefs.map((belief) => <div className="journal" key={belief.id}>#{belief.id} {belief.npc}: {belief.predicate}={String(belief.value)}<small>{belief.source_type} · {belief.source} · confidence {belief.confidence}</small></div>)}{game.decisions.length > 0 && <><h4>Passage decisions</h4>{game.decisions.map((decision, index) => <div className="journal" key={`${decision.action}-${index}`}>{decision.allowed ? "Allowed" : "Denied"}: {decision.reason}<small>{decision.condition} · {decision.action}</small></div>)}</>}</section>
        </aside>
      </section>
      {newOpen && <div className="modal-backdrop"><form className="modal card" onSubmit={begin}><h2>Begin a new journey</h2><label>Role<select value={role} onChange={(event) => setRole(event.target.value)}><option value="courier">Courier</option><option value="traveler">Traveler</option><option value="impostor">Impostor</option></select></label><label>Gate<select value={gate} onChange={(event) => setGate(event.target.value)}><option>D</option><option>N1</option><option>B3b</option><option>C_control</option><option>N0</option></select></label><label>Provider<select value={provider} onChange={(event) => setProvider(event.target.value)}><option value="rules">Offline scripted</option><option value="ollama">Ollama</option></select></label><label>Ollama model<input value={model} onChange={(event) => setModel(event.target.value)} maxLength={120} /></label><div className="modal-actions"><button type="button" className="secondary" onClick={() => setNewOpen(false)}>Cancel</button><button disabled={busy}>Begin</button></div></form></div>}
      {saves.length > 0 && <div className="modal-backdrop"><section className="modal card"><h2>Load a journey</h2>{saves.map((save) => <button className="save" key={save.save_id} onClick={() => load(save.save_id)}>{save.role} · {save.scene}{save.completed ? " · complete" : ""}</button>)}<button className="secondary" onClick={() => setSaves([])}>Cancel</button></section></div>}
    </main>
  );
}
