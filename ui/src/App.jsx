import { Fragment, useEffect, useRef, useState } from "react";
import { fetchDefaults, streamConversation } from "./api.js";

const AGENTS = {
  Alice: { key: "alice", initial: "A", role: "Optimist" },
  Bob: { key: "bob", initial: "B", role: "Skeptic" },
};

export default function App() {
  const [defaults, setDefaults] = useState(null);
  const [topic, setTopic] = useState("");
  const [turns, setTurns] = useState(6);
  const [alicePersona, setAlicePersona] = useState("");
  const [bobPersona, setBobPersona] = useState("");
  const [showSettings, setShowSettings] = useState(true);
  const [messages, setMessages] = useState([]);
  const [switches, setSwitches] = useState([]); // model switches made by the judge
  const [status, setStatus] = useState("idle"); // idle | running | done | error
  const [error, setError] = useState("");
  const [loadError, setLoadError] = useState("");

  const abortRef = useRef(null);
  const transcriptRef = useRef(null);

  useEffect(() => {
    fetchDefaults()
      .then((d) => {
        setDefaults(d);
        setTopic(d.topic);
        setTurns(d.turns);
        setAlicePersona(d.alice_persona);
        setBobPersona(d.bob_persona);
      })
      .catch((e) => setLoadError(`${e.message}. Is the backend running on port 8000?`));
  }, []);

  useEffect(() => {
    const el = transcriptRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const running = status === "running";
  const total = Number(turns) || 0;
  const progress = total ? Math.min(messages.length / total, 1) : 0;
  // Alice always opens, so the next speaker alternates from there.
  const nextSpeaker = messages.length % 2 === 0 ? "Alice" : "Bob";
  const showTyping = running && messages.length < total;

  async function start() {
    setMessages([]);
    setSwitches([]);
    setError("");
    setStatus("running");
    setShowSettings(false);
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamConversation(
        { topic, turns: total, alice_persona: alicePersona, bob_persona: bobPersona },
        {
          onTurn: (turn) => setMessages((prev) => [...prev, turn]),
          onEvaluation: (ev) => {
            if (ev.switched_to) setSwitches((prev) => [...prev, ev]);
          },
          onError: (msg) => setError(msg),
          signal: controller.signal,
        }
      );
      setStatus((s) => (s === "running" ? "done" : s));
    } catch (e) {
      if (e.name === "AbortError") {
        setStatus("done");
      } else {
        setError(e.message);
        setStatus("error");
      }
    } finally {
      abortRef.current = null;
    }
  }

  function stop() {
    abortRef.current?.abort();
    setStatus("done");
  }

  function reset() {
    setMessages([]);
    setSwitches([]);
    setError("");
    setStatus("idle");
    setShowSettings(true);
  }

  function exportMarkdown() {
    const lines = [`# ${topic}`, ""];
    for (const m of messages) lines.push(`**${m.agent}** (turn ${m.turn}): ${m.text}`, "");
    const blob = new Blob([lines.join("\n")], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "conversation.md";
    a.click();
    URL.revokeObjectURL(url);
  }

  if (loadError) {
    return (
      <div className="shell">
        <div className="banner error">{loadError}</div>
      </div>
    );
  }
  if (!defaults) {
    return (
      <div className="shell">
        <div className="loading"><span className="spinner" /> Loading…</div>
      </div>
    );
  }

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <div className="logo" aria-hidden="true">
            <span>A</span><span>B</span>
          </div>
          <div>
            <h1>Two Agents Talking</h1>
            <p className="subtle">Watch two AI minds debate a topic</p>
          </div>
        </div>
        <div className="models">
          <span className="chip alice-chip">Alice · {defaults.alice_model_id}</span>
          <span className="chip bob-chip">Bob · {defaults.bob_model_id}</span>
        </div>
      </header>

      <section className="card">
        <button
          className="card-toggle"
          onClick={() => setShowSettings((s) => !s)}
          aria-expanded={showSettings}
        >
          <span>Conversation setup</span>
          <span className={`chevron ${showSettings ? "open" : ""}`} aria-hidden="true">▾</span>
        </button>

        {showSettings && (
          <div className="setup">
            <label className="field topic-field">
              <span>Topic</span>
              <input
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                disabled={running}
                placeholder="What should they argue about?"
              />
            </label>

            <label className="field turns-field">
              <span>Messages</span>
              <div className="stepper">
                <button
                  type="button"
                  onClick={() => setTurns((t) => Math.max(1, Number(t) - 1))}
                  disabled={running || Number(turns) <= 1}
                  aria-label="Fewer messages"
                >−</button>
                <input
                  type="number"
                  min="1"
                  max="50"
                  value={turns}
                  onChange={(e) => setTurns(e.target.value)}
                  disabled={running}
                />
                <button
                  type="button"
                  onClick={() => setTurns((t) => Math.min(50, Number(t) + 1))}
                  disabled={running || Number(turns) >= 50}
                  aria-label="More messages"
                >+</button>
              </div>
            </label>

            <div className="persona-grid">
              <PersonaField
                name="Alice"
                value={alicePersona}
                onChange={setAlicePersona}
                disabled={running}
              />
              <PersonaField
                name="Bob"
                value={bobPersona}
                onChange={setBobPersona}
                disabled={running}
              />
            </div>
          </div>
        )}
      </section>

      <section className="stage card">
        <div className="controls">
          {!running ? (
            <button className="btn primary" onClick={start} disabled={!topic.trim() || total < 1}>
              <span aria-hidden="true">▶</span> Start conversation
            </button>
          ) : (
            <button className="btn danger" onClick={stop}>
              <span aria-hidden="true">■</span> Stop
            </button>
          )}
          <button className="btn ghost" onClick={reset} disabled={running}>Reset</button>
          <button
            className="btn ghost"
            onClick={exportMarkdown}
            disabled={running || messages.length === 0}
          >
            Export .md
          </button>
          <StatusPill status={status} />
        </div>

        {messages.length > 0 && (
          <div className="progress" aria-label="Conversation progress">
            <div className="progress-bar" style={{ width: `${progress * 100}%` }} />
            <span>{messages.length} / {total}</span>
          </div>
        )}

        {error && <div className="banner error">{error}</div>}

        <main className="transcript" ref={transcriptRef}>
          {messages.length === 0 && status === "idle" && <EmptyState topic={topic} />}

          {messages.map((m) => (
            <Fragment key={m.turn}>
              {switches
                .filter((s) => s.turn === m.turn)
                .map((s) => <SwitchNotice key={`switch-${s.turn}`} sw={s} />)}
              <Message turn={m} />
            </Fragment>
          ))}

          {/* A switch can arrive before its turn does, so show it at the end until then. */}
          {switches
            .filter((s) => !messages.some((m) => m.turn === s.turn))
            .map((s) => <SwitchNotice key={`pending-${s.turn}`} sw={s} />)}

          {showTyping && <Typing name={nextSpeaker} />}
        </main>
      </section>
    </div>
  );
}

function PersonaField({ name, value, onChange, disabled }) {
  const agent = AGENTS[name];
  return (
    <label className={`persona ${agent.key}`}>
      <span className="persona-head">
        <Avatar name={name} small />
        <span>
          <strong>{name}</strong>
          <small>{agent.role}</small>
        </span>
      </span>
      <textarea
        rows="3"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
      />
    </label>
  );
}

function Avatar({ name, small }) {
  const agent = AGENTS[name] ?? { key: "other", initial: name?.[0] ?? "?" };
  return (
    <span className={`avatar ${agent.key} ${small ? "small" : ""}`} aria-hidden="true">
      {agent.initial}
    </span>
  );
}

function SwitchNotice({ sw }) {
  return (
    <div className="switch-notice" role="status">
      <span className="switch-label">
        Switched <strong>{sw.agent}</strong> from <code>{sw.switched_from}</code> to{" "}
        <code>{sw.switched_to}</code>
      </span>
      {sw.reason && <span className="switch-reason">Reason: {sw.reason}</span>}
    </div>
  );
}

function Message({ turn }) {
  const agent = AGENTS[turn.agent] ?? { key: "other" };
  return (
    <div className={`row ${agent.key}`}>
      {agent.key === "alice" && <Avatar name={turn.agent} />}
      <article className={`bubble ${agent.key}`}>
        <header>
          <strong>{turn.agent}</strong>
          <span className="model-tag" title={turn.model_id}>{turn.model_id}</span>
          <span className="turn-no">#{turn.turn}</span>
        </header>
        <p>{turn.text}</p>
      </article>
      {agent.key === "bob" && <Avatar name={turn.agent} />}
    </div>
  );
}

function Typing({ name }) {
  const agent = AGENTS[name] ?? { key: "other" };
  return (
    <div className={`row ${agent.key} typing-row`}>
      {agent.key === "alice" && <Avatar name={name} />}
      <div className={`bubble ${agent.key} typing`} aria-label={`${name} is thinking`}>
        <span className="dot" /><span className="dot" /><span className="dot" />
      </div>
      {agent.key === "bob" && <Avatar name={name} />}
    </div>
  );
}

function EmptyState({ topic }) {
  return (
    <div className="empty">
      <div className="empty-orbs" aria-hidden="true">
        <span className="orb alice-orb" />
        <span className="orb bob-orb" />
      </div>
      <h2>Ready when you are</h2>
      <p>
        {topic.trim()
          ? "Press Start to let Alice and Bob take it from here."
          : "Add a topic above to get the debate going."}
      </p>
    </div>
  );
}

function StatusPill({ status }) {
  const label = { idle: "Ready", running: "Live", done: "Finished", error: "Error" }[status];
  return (
    <span className={`status ${status}`}>
      <span className="pulse" aria-hidden="true" />
      {label}
    </span>
  );
}
