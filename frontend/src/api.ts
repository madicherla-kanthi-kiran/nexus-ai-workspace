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

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (resp.status === 204) {
    return undefined as T;
  }
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.detail || `Request failed (${resp.status})`);
  }
  return data as T;
}

export const api = {
  register: (email: string, full_name: string, password: string) =>
    request<{ access_token: string; user: User }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password }),
    }),

  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  me: (token: string) => request<User>("/api/auth/me", {}, token),

  listWorkspaces: (token: string) => request<Workspace[]>("/api/workspaces", {}, token),

  createWorkspace: (token: string, name: string, description: string) =>
    request<Workspace>(
      "/api/workspaces",
      { method: "POST", body: JSON.stringify({ name, description }) },
      token
    ),

  seedWorkspace: (token: string, wsId: number) =>
    request<DocumentItem[]>(`/api/workspaces/${wsId}/seed`, { method: "POST" }, token),

  listDocuments: (token: string, wsId: number) =>
    request<DocumentItem[]>(`/api/workspaces/${wsId}/documents`, {}, token),

  createTextDoc: (token: string, wsId: number, title: string, content: string) =>
    request<DocumentItem>(
      `/api/workspaces/${wsId}/documents`,
      { method: "POST", body: JSON.stringify({ title, content, source_type: "markdown" }) },
      token
    ),

  uploadFile: (token: string, wsId: number, file: File, title?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (title) fd.append("title", title);
    return request<DocumentItem>(
      `/api/workspaces/${wsId}/documents/upload`,
      { method: "POST", body: fd },
      token
    );
  },

  deleteDocument: (token: string, wsId: number, docId: number) =>
    request<void>(`/api/workspaces/${wsId}/documents/${docId}`, { method: "DELETE" }, token),

  search: (token: string, wsId: number, query: string, top_k = 5) =>
    request<{ query: string; hits: SearchHit[]; latency_ms: number }>(
      `/api/workspaces/${wsId}/search`,
      { method: "POST", body: JSON.stringify({ query, top_k }) },
      token
    ),

  listSessions: (token: string, wsId: number) =>
    request<ChatSession[]>(`/api/workspaces/${wsId}/sessions`, {}, token),

  getMessages: (token: string, wsId: number, sessionId: number) =>
    request<ChatMessage[]>(`/api/workspaces/${wsId}/sessions/${sessionId}/messages`, {}, token),

  sendChatStream: async (
    token: string,
    wsId: number,
    query: string,
    sessionId: number | null,
    useLocalLlm: boolean,
    handlers: {
      onMeta?: (payload: { session_id: number; user_message: ChatMessage; grounded: boolean; citations: Citation[] }) => void;
      onDelta?: (text: string) => void;
      onDone?: (payload: { session_id: number; assistant_message: ChatMessage }) => void;
    }
  ): Promise<void> => {
    const resp = await fetch(`${API_BASE}/api/workspaces/${wsId}/chat/stream`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ query, session_id: sessionId, top_k: 4, use_local_llm: useLocalLlm }),
    });
    if (!resp.ok || !resp.body) {
      const data = await resp.json().catch(() => ({}));
      throw new Error(data.detail || `Stream failed (${resp.status})`);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const rawLine of lines) {
        const line = rawLine.trim();
        if (!line.startsWith("data: ")) continue;
        const ev = JSON.parse(line.slice(6));
        if (ev.type === "meta") handlers.onMeta?.(ev);
        else if (ev.type === "delta") handlers.onDelta?.(ev.text);
        else if (ev.type === "done") handlers.onDone?.(ev);
      }
    }
  },

  sendChat: (
    token: string,
    wsId: number,
    query: string,
    sessionId: number | null,
    useLocalLlm: boolean
  ) =>
    request<{
      session_id: number;
      user_message: ChatMessage;
      assistant_message: ChatMessage;
      synthesis_mode: string;
    }>(
      `/api/workspaces/${wsId}/chat`,
      {
        method: "POST",
        body: JSON.stringify({ query, session_id: sessionId, top_k: 4, use_local_llm: useLocalLlm }),
      },
      token
    ),

  listMembers: (token: string, wsId: number) =>
    request<MemberItem[]>(`/api/workspaces/${wsId}/members`, {}, token),

  inviteMember: (token: string, wsId: number, email: string, role: string) =>
    request<MemberItem>(
      `/api/workspaces/${wsId}/members`,
      { method: "POST", body: JSON.stringify({ email, role }) },
      token
    ),

  listApiKeys: (token: string, wsId: number) =>
    request<ApiKeyItem[]>(`/api/workspaces/${wsId}/api-keys`, {}, token),

  createApiKey: (token: string, wsId: number, name: string) =>
    request<{ api_key: ApiKeyItem; raw_key: string }>(
      `/api/workspaces/${wsId}/api-keys`,
      { method: "POST", body: JSON.stringify({ name }) },
      token
    ),

  revokeApiKey: (token: string, wsId: number, keyId: number) =>
    request<ApiKeyItem>(`/api/workspaces/${wsId}/api-keys/${keyId}/revoke`, { method: "POST" }, token),

  getAnalytics: (token: string, wsId: number) =>
    request<AnalyticsData>(`/api/workspaces/${wsId}/analytics`, {}, token),
};

export type { Citation };
