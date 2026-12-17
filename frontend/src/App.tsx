import React, { useEffect, useState } from "react";
import { api } from "./api";
import type {
  AnalyticsData,
  ApiKeyItem,
  ChatMessage,
  ChatSession,
  Citation,
  DocumentItem,
  MemberItem,
  SearchHit,
  User,
  Workspace,
} from "./types";

type TabId = "chat" | "knowledge" | "access" | "analytics";

export function App() {
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    const saved = localStorage.getItem("nexus_theme");
    return saved === "light" ? "light" : "dark";
  });
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("nexus_token"));
  const [user, setUser] = useState<User | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");

  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWsId, setActiveWsId] = useState<number | null>(null);
  const [tab, setTab] = useState<TabId>("chat");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Chat state
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatQuery, setChatQuery] = useState("");
  const [useLocalLlm, setUseLocalLlm] = useState(false);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);

  // Knowledge state
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [docTitle, setDocTitle] = useState("");
  const [docContent, setDocContent] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<SearchHit[]>([]);
  const [searchLatency, setSearchLatency] = useState<number | null>(null);

  // Access & Keys
  const [members, setMembers] = useState<MemberItem[]>([]);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("member");
  const [apiKeys, setApiKeys] = useState<ApiKeyItem[]>([]);
  const [newKeyName, setNewKeyName] = useState("");
  const [revealedKey, setRevealedKey] = useState<string | null>(null);
  const [newWsName, setNewWsName] = useState("");

  // Analytics
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("nexus_theme", theme);
  }, [theme]);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    (async () => {
      try {
        const [me, wsList] = await Promise.all([api.me(token), api.listWorkspaces(token)]);
        if (cancelled) return;
        setUser(me);
        setWorkspaces(wsList);
        if (wsList.length > 0) {
          setActiveWsId((prev) => (prev && wsList.some((w) => w.id === prev) ? prev : wsList[0].id));
        }
      } catch {
        if (!cancelled) {
          localStorage.removeItem("nexus_token");
          setToken(null);
          setUser(null);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    if (!token || !activeWsId) return;
    let cancelled = false;
    (async () => {
      try {
        const [docList, sessionList, memberList, analyticsData] = await Promise.all([
          api.listDocuments(token, activeWsId),
          api.listSessions(token, activeWsId),
          api.listMembers(token, activeWsId),
          api.getAnalytics(token, activeWsId),
        ]);
        if (cancelled) return;
        setDocs(docList);
        setSessions(sessionList);
        setMembers(memberList);
        setAnalytics(analyticsData);
        if (sessionList.length > 0) {
          setActiveSessionId(sessionList[0].id);
        } else {
          setActiveSessionId(null);
          setMessages([]);
        }
        const activeWs = workspaces.find((w) => w.id === activeWsId);
        if (activeWs && (activeWs.role === "owner" || activeWs.role === "admin")) {
          const keys = await api.listApiKeys(token, activeWsId);
          if (!cancelled) setApiKeys(keys);
        } else {
          setApiKeys([]);
        }
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed loading workspace");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [token, activeWsId, workspaces]);

  useEffect(() => {
    if (!token || !activeWsId || !activeSessionId) {
      setMessages([]);
      return;
    }
    let cancelled = false;
    api
      .getMessages(token, activeWsId, activeSessionId)
      .then((msgs) => {
        if (!cancelled) setMessages(msgs);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [token, activeWsId, activeSessionId]);

  const activeWorkspace = workspaces.find((w) => w.id === activeWsId) ?? null;

  async function refreshWorkspace() {
    if (!token || !activeWsId) return;
    const [docList, sessionList, analyticsData, memberList] = await Promise.all([
      api.listDocuments(token, activeWsId),
      api.listSessions(token, activeWsId),
      api.getAnalytics(token, activeWsId),
      api.listMembers(token, activeWsId),
    ]);
    setDocs(docList);
    setSessions(sessionList);
    setAnalytics(analyticsData);
    setMembers(memberList);
  }

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res =
        authMode === "register"
          ? await api.register(email, fullName, password)
          : await api.login(email, password);
      localStorage.setItem("nexus_token", res.access_token);
      setToken(res.access_token);
      setUser(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("nexus_token");
    setToken(null);
    setUser(null);
    setWorkspaces([]);
    setActiveWsId(null);
  }

  async function handleSeedDocs() {
    if (!token || !activeWsId) return;
    setError(null);
    setBusy(true);
    try {
      const seeded = await api.seedWorkspace(token, activeWsId);
      setNotice(
        seeded.length > 0
          ? `Loaded ${seeded.length} grounded sample documents.`
          : "Sample documents are already indexed in this workspace."
      );
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed seeding documents");
    } finally {
      setBusy(false);
    }
  }

  async function handleSendChat(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !activeWsId || !chatQuery.trim()) return;
    const submitted = chatQuery.trim();
    setError(null);
    setBusy(true);
    setChatQuery("");
    const tempId = -Date.now();
    try {
      await api.sendChatStream(token, activeWsId, submitted, activeSessionId, useLocalLlm, {
        onMeta: (meta) => {
          setActiveSessionId(meta.session_id);
          const pendingAssistant: ChatMessage = {
            id: tempId,
            role: "assistant",
            content: "",
            citations: meta.citations,
            grounded: meta.grounded,
            latency_ms: 0,
            created_at: new Date().toISOString(),
          };
          setMessages((prev) => [...prev, meta.user_message, pendingAssistant]);
          if (meta.citations.length > 0) {
            setSelectedCitation(meta.citations[0]);
          }
        },
        onDelta: (chunk) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === tempId ? { ...m, content: m.content + chunk } : m))
          );
        },
        onDone: (done) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === tempId ? done.assistant_message : m))
          );
        },
      });
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat request failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateDoc(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !activeWsId) return;
    setError(null);
    setBusy(true);
    try {
      await api.createTextDoc(token, activeWsId, docTitle, docContent);
      setDocTitle("");
      setDocContent("");
      setNotice("Document chunked, embedded, and indexed.");
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ingestion failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !token || !activeWsId) return;
    setError(null);
    setBusy(true);
    try {
      await api.uploadFile(token, activeWsId, file);
      setNotice(`Indexed ${file.name}`);
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !activeWsId || !searchQuery.trim()) return;
    setError(null);
    setBusy(true);
    try {
      const res = await api.search(token, activeWsId, searchQuery.trim(), 5);
      setSearchHits(res.hits);
      setSearchLatency(res.latency_ms);
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleInviteMember(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !activeWsId) return;
    setError(null);
    try {
      await api.inviteMember(token, activeWsId, inviteEmail, inviteRole);
      setInviteEmail("");
      setNotice("Member added to workspace.");
      await refreshWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invite failed");
    }
  }

  async function handleCreateKey(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !activeWsId) return;
    setError(null);
    try {
      const res = await api.createApiKey(token, activeWsId, newKeyName);
      setRevealedKey(res.raw_key);
      setNewKeyName("");
      setApiKeys((prev) => [res.api_key, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "API key creation failed");
    }
  }

  async function handleCreateWorkspace(e: React.FormEvent) {
    e.preventDefault();
    if (!token || !newWsName.trim()) return;
    setError(null);
    try {
      const created = await api.createWorkspace(token, newWsName.trim(), "Team RAG workspace");
      setWorkspaces((prev) => [...prev, created]);
      setActiveWsId(created.id);
      setNewWsName("");
      setNotice(`Switched to ${created.name}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Workspace creation failed");
    }
  }

  if (!token || !user) {
    return (
      <div className="auth-shell">
        <div className="auth-card">
          <div className="brand-row">
            <span className="badge">NEXUS AI WORKSPACE</span>
            <button
              type="button"
              className="btn"
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            >
              {theme === "dark" ? "Light" : "Dark"}
            </button>
          </div>
          <h2>{authMode === "login" ? "Sign in to Workspace" : "Create Enterprise Account"}</h2>
          <p className="muted">
            Multi-tenant Hybrid RAG (BM25 + Hashed Vector + RRF), grounded citations, and RBAC API keys.
          </p>
          {error && <div className="error-banner">{error}</div>}
          <form onSubmit={handleAuth}>
            {authMode === "register" && (
              <div className="field">
                <label htmlFor="fullName">Full Name</label>
                <input
                  id="fullName"
                  className="input"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
            )}
            <div className="field">
              <label htmlFor="email">Work Email</label>
              <input
                id="email"
                type="email"
                className="input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="password">Password (min 8 chars)</label>
              <input
                id="password"
                type="password"
                className="input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={authMode === "register" ? 8 : 1}
                required
              />
            </div>
            <div className="row-gap">
              <button type="submit" className="btn primary" disabled={busy}>
                {busy ? "Please wait..." : authMode === "login" ? "Sign In" : "Create Account"}
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setError(null);
                  setAuthMode((m) => (m === "login" ? "register" : "login"));
                }}
              >
                {authMode === "login" ? "Need an account?" : "Back to Sign In"}
              </button>
            </div>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="app-layout">
      <header className="topbar">
        <div className="topbar-left">
          <span className="badge">NEXUS AI</span>
          <select
            aria-label="Active workspace"
            className="select"
            style={{ width: "auto" }}
            value={activeWsId ?? ""}
            onChange={(e) => setActiveWsId(Number(e.target.value))}
          >
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>
                {ws.name} ({ws.role})
              </option>
            ))}
          </select>
          <nav className="nav-tabs" aria-label="Workspace navigation">
            {(["chat", "knowledge", "access", "analytics"] as TabId[]).map((id) => (
              <button
                key={id}
                type="button"
                className={`tab-btn ${tab === id ? "active" : ""}`}
                onClick={() => setTab(id)}
              >
                {id === "chat"
                  ? "Grounded Chat"
                  : id === "knowledge"
                  ? `Knowledge Base (${docs.length})`
                  : id === "access"
                  ? "RBAC & API Keys"
                  : "Analytics"}
              </button>
            ))}
          </nav>
        </div>
        <div className="topbar-right">
          <button type="button" className="btn" onClick={handleSeedDocs} disabled={busy}>
            Seed Sample Docs
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
          >
            {theme === "dark" ? "Light Theme" : "Dark Theme"}
          </button>
          <span className="muted">{user.full_name}</span>
          <button type="button" className="btn" onClick={logout}>
            Sign Out
          </button>
        </div>
      </header>

      <main className="main-content">
        {error && <div className="error-banner">{error}</div>}
        {notice && (
          <div className="success-banner">
            {notice}{" "}
            <button type="button" className="btn" onClick={() => setNotice(null)}>
              Dismiss
            </button>
          </div>
        )}

        {tab === "chat" && (
          <div className="chat-grid">
            <aside className="panel">
              <div className="brand-row">
                <h3>Threads</h3>
                <button
                  type="button"
                  className="btn"
                  onClick={() => {
                    setActiveSessionId(null);
                    setMessages([]);
                  }}
                >
                  + New
                </button>
              </div>
              <div className="session-list">
                {sessions.length === 0 && (
                  <p className="muted">Ask your first grounded question or click Seed Sample Docs.</p>
                )}
                {sessions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    className={`session-item ${s.id === activeSessionId ? "active" : ""}`}
                    onClick={() => setActiveSessionId(s.id)}
                  >
                    <div>{s.title}</div>
                    <div className="muted">{s.message_count} messages</div>
                  </button>
                ))}
              </div>
            </aside>

            <section className="panel">
              <div className="brand-row">
                <h3>Grounded Workspace Assistant</h3>
                <label className="row-gap muted">
                  <input
                    type="checkbox"
                    checked={useLocalLlm}
                    onChange={(e) => setUseLocalLlm(e.target.checked)}
                  />
                  Prefer Local Ollama (fallback extractive)
                </label>
              </div>
              <div className="messages-box">
                {messages.length === 0 && (
                  <p className="muted">
                    Ask a question about your indexed documents. Responses below the 0.22 confidence gate refuse
                    to hallucinate and return insufficient evidence.
                  </p>
                )}
                {messages.map((m) => (
                  <div key={m.id} className={`msg-bubble ${m.role}`}>
                    <div className="meta-row">
                      <strong>{m.role === "user" ? "You" : "Nexus RAG"}</strong>
                      {m.role === "assistant" && (
                        <>
                          <span className={`badge ${m.grounded ? "ok" : "warn"}`}>
                            {m.grounded ? "Grounded" : "Insufficient Evidence"}
                          </span>
                          <span>{m.latency_ms} ms</span>
                        </>
                      )}
                    </div>
                    <div>{m.content}</div>
                    {m.citations.length > 0 && (
                      <div className="citation-pills">
                        {m.citations.map((c) => (
                          <button
                            key={c.citation_index}
                            type="button"
                            className="citation-pill"
                            onClick={() => setSelectedCitation(c)}
                          >
                            [{c.citation_index}] {c.document_title} ({Math.round(c.score * 100)}%)
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
              <form onSubmit={handleSendChat} className="row-gap">
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="Ask about RBAC, RRF retrieval, deployment policies..."
                  value={chatQuery}
                  onChange={(e) => setChatQuery(e.target.value)}
                  required
                />
                <button type="submit" className="btn primary" disabled={busy}>
                  Send
                </button>
              </form>
            </section>

            <aside className="panel">
              <h3>Source Chunk Inspector</h3>
              {selectedCitation ? (
                <div>
                  <div className="badge ok">Citation [{selectedCitation.citation_index}]</div>
                  <h4>{selectedCitation.document_title}</h4>
                  <p className="muted">
                    Chunk #{selectedCitation.chunk_id} · Match Confidence:{" "}
                    {Math.round(selectedCitation.score * 100)}%
                  </p>
                  <div className="hit-card">{selectedCitation.snippet}</div>
                </div>
              ) : (
                <p className="muted">Click any numbered citation pill inside a response to verify its exact chunk.</p>
              )}
            </aside>
          </div>
        )}

        {tab === "knowledge" && (
          <div className="grid-2">
            <section className="panel">
              <h3>Ingest Knowledge Document</h3>
              <form onSubmit={handleCreateDoc}>
                <div className="field">
                  <label htmlFor="docTitle">Document Title</label>
                  <input
                    id="docTitle"
                    className="input"
                    value={docTitle}
                    onChange={(e) => setDocTitle(e.target.value)}
                    placeholder="Architecture Runbook"
                    required
                  />
                </div>
                <div className="field">
                  <label htmlFor="docContent">Markdown / Text Content</label>
                  <textarea
                    id="docContent"
                    rows={5}
                    className="textarea"
                    value={docContent}
                    onChange={(e) => setDocContent(e.target.value)}
                    placeholder="Paste policy docs, specs, or notes..."
                    required
                  />
                </div>
                <div className="row-gap">
                  <button type="submit" className="btn primary" disabled={busy}>
                    Index Text
                  </button>
                  <label className="btn">
                    Upload .md/.txt/.json
                    <input
                      type="file"
                      accept=".txt,.md,.markdown,.json,.csv"
                      style={{ display: "none" }}
                      onChange={handleFileUpload}
                    />
                  </label>
                </div>
              </form>

              <h3 style={{ marginTop: 24 }}>Indexed Documents ({docs.length})</h3>
              <table className="table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Chunks</th>
                    <th>Chars</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {docs.map((d) => (
                    <tr key={d.id}>
                      <td>{d.title}</td>
                      <td>{d.chunk_count}</td>
                      <td>{d.char_count}</td>
                      <td>
                        <button
                          type="button"
                          className="btn danger"
                          onClick={async () => {
                            if (!token || !activeWsId) return;
                            await api.deleteDocument(token, activeWsId, d.id);
                            await refreshWorkspace();
                          }}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            <section className="panel">
              <h3>Hybrid Search Debugger (BM25 + Vector + RRF)</h3>
              <form onSubmit={handleSearch} className="row-gap">
                <input
                  className="input"
                  style={{ flex: 1 }}
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Query hybrid retrieval rankings..."
                  required
                />
                <button type="submit" className="btn primary" disabled={busy}>
                  Search
                </button>
              </form>
              {searchLatency !== null && (
                <p className="muted">
                  Returned {searchHits.length} ranked chunk(s) in {searchLatency} ms.
                </p>
              )}
              {searchHits.map((hit) => (
                <div key={hit.chunk_id} className="hit-card">
                  <div className="meta-row">
                    <strong>{hit.document_title}</strong>
                    <span>BM25: {hit.bm25_score}</span>
                    <span>Cosine: {hit.vector_score}</span>
                    <span>RRF: {hit.rrf_score}</span>
                    <span>Conf: {Math.round(hit.confidence * 100)}%</span>
                  </div>
                  <div className="score-bar-track" aria-hidden="true">
                    <div
                      className="score-bar-fill"
                      style={{ width: `${Math.min(100, Math.round(hit.confidence * 100))}%` }}
                    />
                  </div>
                  <div>{hit.content}</div>
                </div>
              ))}
            </section>
          </div>
        )}

        {tab === "access" && (
          <div className="grid-2">
            <section className="panel">
              <h3>Workspaces & RBAC Members ({activeWorkspace?.role})</h3>
              <form onSubmit={handleCreateWorkspace} className="row-gap" style={{ marginBottom: 16 }}>
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="New workspace name..."
                  value={newWsName}
                  onChange={(e) => setNewWsName(e.target.value)}
                  required
                />
                <button type="submit" className="btn primary">
                  Create Workspace
                </button>
              </form>
              <form onSubmit={handleInviteMember} className="row-gap" style={{ marginBottom: 16 }}>
                <input
                  type="email"
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="Existing user email to add..."
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  required
                />
                <select className="select" style={{ width: "auto" }} value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
                  <option value="viewer">viewer</option>
                  <option value="member">member</option>
                  <option value="admin">admin</option>
                </select>
                <button type="submit" className="btn primary">
                  Add Member
                </button>
              </form>
              <table className="table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Role</th>
                  </tr>
                </thead>
                <tbody>
                  {members.map((m) => (
                    <tr key={m.user_id}>
                      <td>{m.full_name}</td>
                      <td>{m.email}</td>
                      <td>
                        <span className="badge">{m.role}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            <section className="panel">
              <h3>Programmatic Workspace API Keys</h3>
              <form onSubmit={handleCreateKey} className="row-gap" style={{ marginBottom: 14 }}>
                <input
                  className="input"
                  style={{ flex: 1 }}
                  placeholder="Key label (e.g., CI Pipeline)"
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                  required
                />
                <button type="submit" className="btn primary">
                  Mint API Key
                </button>
              </form>
              {revealedKey && (
                <div className="success-banner">
                  Copy now (shown once): <code>{revealedKey}</code>
                </div>
              )}
              <table className="table">
                <thead>
                  <tr>
                    <th>Label</th>
                    <th>Prefix</th>
                    <th>Status</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {apiKeys.map((k) => (
                    <tr key={k.id}>
                      <td>{k.name}</td>
                      <td>
                        <code>{k.key_prefix}...</code>
                      </td>
                      <td>{k.is_revoked ? "Revoked" : "Active"}</td>
                      <td>
                        {!k.is_revoked && (
                          <button
                            type="button"
                            className="btn danger"
                            onClick={async () => {
                              if (!token || !activeWsId) return;
                              const updated = await api.revokeApiKey(token, activeWsId, k.id);
                              setApiKeys((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
                            }}
                          >
                            Revoke
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        )}

        {tab === "analytics" && analytics && (
          <div>
            <div className="kpi-grid">
              <div className="kpi-card">
                <div className="kpi-label">Documents</div>
                <div className="kpi-value">{analytics.summary.documents}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Indexed Chunks</div>
                <div className="kpi-value">{analytics.summary.chunks}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Grounded Rate</div>
                <div className="kpi-value">{analytics.summary.grounded_rate_pct}%</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Avg Latency</div>
                <div className="kpi-value">{analytics.summary.avg_latency_ms} ms</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-label">Tokens Processed</div>
                <div className="kpi-value">{analytics.summary.total_tokens_processed}</div>
              </div>
            </div>

            <div className="grid-2">
              <section className="panel">
                <h3>Daily Activity Breakdown</h3>
                <svg viewBox="0 0 420 180" style={{ width: "100%", height: "auto" }} role="img" aria-label="Workspace telemetry chart">
                  {analytics.daily_series.length === 0 ? (
                    <text x="20" y="90" fill="currentColor" fontSize="13">
                      No telemetry events recorded yet.
                    </text>
                  ) : (
                    analytics.daily_series.slice(-6).map((item, idx) => {
                      const total = item.chat + item.search + item.ingest;
                      const height = Math.min(120, Math.max(10, total * 14));
                      const x = 30 + idx * 62;
                      return (
                        <g key={item.date}>
                          <rect x={x} y={140 - height} width="34" height={height} rx="6" fill="var(--accent)" />
                          <text x={x + 17} y={132 - height} textAnchor="middle" fill="currentColor" fontSize="11">
                            {total}
                          </text>
                          <text x={x + 17} y="160" textAnchor="middle" fill="var(--muted)" fontSize="10">
                            {item.date.slice(5)}
                          </text>
                        </g>
                      );
                    })
                  )}
                </svg>
              </section>
              <section className="panel">
                <h3>Top Indexed Documents</h3>
                <table className="table">
                  <thead>
                    <tr>
                      <th>Document</th>
                      <th>Chunks</th>
                      <th>Characters</th>
                    </tr>
                  </thead>
                  <tbody>
                    {analytics.top_documents.map((doc) => (
                      <tr key={doc.id}>
                        <td>{doc.title}</td>
                        <td>{doc.chunks}</td>
                        <td>{doc.chars}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
export default App;
