const BASE_URL = import.meta.env.VITE_API_URL || '';

class ApiClient {
  private baseUrl: string;

  constructor() {
    this.baseUrl = BASE_URL;
  }

  private async fetch<T>(path: string, options?: RequestInit): Promise<T> {
    const res = await globalThis.fetch(`${this.baseUrl}${path}`, options);
    if (!res.ok) {
      const error = await res.text().catch(() => res.statusText);
      throw new Error(`API error ${res.status}: ${error}`);
    }
    return res.json();
  }

  async upload(files: File[]): Promise<{ upload_id: string; files: string[] }> {
    const formData = new FormData();
    for (const file of files) formData.append('files', file);
    const res = await globalThis.fetch(`${this.baseUrl}/upload/`, { method: 'POST', body: formData });
    if (!res.ok) throw new Error(`Upload failed: ${res.status}`);
    return res.json();
  }

  async getCategories(): Promise<{ categories: string[] }> {
    return this.fetch('/wiki/');
  }

  async getPages(category: string): Promise<{ pages: string[] }> {
    return this.fetch(`/wiki/${category}`);
  }

  async getPage(category: string, pageId: string, level?: number): Promise<{ content: string }> {
    const params = level !== undefined ? `?level=${level}` : '';
    return this.fetch(`/wiki/${category}/${pageId}${params}`);
  }

  async getGraph(): Promise<{ nodes: any[]; edges: any[] }> {
    return this.fetch('/graph/');
  }

  async search(query: string, topK?: number): Promise<any> {
    return this.fetch(`/search/?q=${encodeURIComponent(query)}&top_k=${topK || 5}`);
  }

  /** Chat — returns the raw fetch Response for SSE streaming */
  chat(query: string): Promise<Response> {
    return globalThis.fetch(`${this.baseUrl}/chat/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query }),
    });
  }

  async runLint(category: string): Promise<any> {
    return this.fetch(`/lint/${category}`, { method: 'POST' });
  }
}

export const apiClient = new ApiClient();
