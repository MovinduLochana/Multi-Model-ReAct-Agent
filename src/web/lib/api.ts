export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export interface SystemHealth {
  status: string;
  llm_model: string;
  vision_model: string;
  embedding_provider: string;
  embedding_model?: string;
  chroma_persist_dir: string;
  plates_indexed: number;
}

export interface GraphNode {
  id: string;
  name?: string;
  type?: string;
  source_file?: string;
  role?: string;
  status?: string;
  [key: string]: any;
}

export interface GraphEdge {
  source: string;
  target: string;
  relation: string;
  weight?: number;
  evidence?: string;
}

export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  total_nodes: number;
  total_edges: number;
}

export interface DocumentData {
  filename: string;
  content: string;
}

export async function fetchHealth(): Promise<SystemHealth> {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) throw new Error("Failed to fetch backend health status");
  return res.json();
}

export async function fetchGraph(entity?: string, depth: number = 1): Promise<GraphData> {
  const params = new URLSearchParams();
  if (entity) params.append("entity", entity);
  params.append("depth", depth.toString());
  const res = await fetch(`${API_BASE}/api/graph?${params.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch knowledge graph");
  return res.json();
}

export async function fetchDocument(filename: string): Promise<DocumentData> {
  const res = await fetch(`${API_BASE}/api/documents/${encodeURIComponent(filename)}`);
  if (!res.ok) throw new Error(`Document ${filename} not found`);
  return res.json();
}

export interface ServiceItem {
  active_mode: "cloud" | "local";
  cloud_target: string;
  local_target: string;
  cloud_available: boolean;
  local_available: boolean;
}

export interface ServiceState {
  master_mode: "cloud" | "local" | "custom";
  services: {
    vector_db: ServiceItem;
    embeddings: ServiceItem;
    knowledge_graph: ServiceItem;
    llm: {
      active_mode: "cloud";
      target: string;
      fixed: boolean;
      note: string;
    };
  };
}

export async function fetchServices(): Promise<ServiceState> {
  const res = await fetch(`${API_BASE}/api/services`);
  if (!res.ok) throw new Error("Failed to fetch service modes");
  return res.json();
}

export async function updateServices(payload: {
  master_mode?: "cloud" | "local";
  service?: "vector_db" | "embeddings" | "knowledge_graph";
  mode?: "cloud" | "local";
  auto_sync?: boolean;
}): Promise<ServiceState> {
  const res = await fetch(`${API_BASE}/api/services`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to update service mode");
  return res.json();
}


export function getPlateUrl(filename: string): string {
  return `${API_BASE}/api/plates/${encodeURIComponent(filename)}`;
}