export interface User {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Workspace {
  id: number;
  name: string;
  slug: string;
  description: string;
  role: "owner" | "admin" | "member" | "viewer";
  owner_id: number;
  created_at: string;
}

export interface DocumentItem {
  id: number;
  workspace_id: number;
  title: string;
  source_type: string;
  char_count: number;
  chunk_count: number;
  created_at: string;
}

export interface SearchHit {
  chunk_id: number;
  document_id: number;
  document_title: string;
  chunk_index: int;
  content: string;
  bm25_score: number;
  vector_score: number;
  rrf_score: number;
  confidence: number;
}

export interface Citation {
  citation_index: number;
  chunk_id: number;
  document_id: number;
  document_title: string;
  score: number;
  snippet: string;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  grounded: boolean;
  latency_ms: number;
  created_at: string;
}

export interface ChatSession {
  id: number;
  workspace_id: number;
  title: string;
  created_at: string;
  message_count: number;
}

export interface ApiKeyItem {
  id: number;
  name: string;
  key_prefix: string;
  is_revoked: boolean;
  last_used_at: string | null;
  created_at: string;
}

export interface MemberItem {
  user_id: number;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
}

export interface AnalyticsData {
  summary: {
    documents: number;
    chunks: number;
    sessions: number;
    members: number;
    active_api_keys: number;
    chat_queries: number;
    search_queries: number;
    ingests: number;
    grounded_rate_pct: number;
    avg_latency_ms: number;
    total_tokens_processed: number;
  };
  daily_series: Array<{ date: string; chat: number; search: number; ingest: number }>;
  top_documents: Array<{ id: number; title: string; chunks: number; chars: number }>;
}

type int = number;
