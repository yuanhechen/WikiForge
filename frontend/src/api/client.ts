const BASE_URL = 'http://localhost:8000';

export const apiClient = {
  async upload(formData: FormData): Promise<{ upload_id: string; files: string[] }> {
    const res = await fetch(`${BASE_URL}/upload/`, { method: 'POST', body: formData });
    return res.json();
  },

  async getCategories(): Promise<{ categories: string[] }> {
    const res = await fetch(`${BASE_URL}/wiki/`);
    return res.json();
  },

  async getPages(category: string): Promise<{ pages: string[] }> {
    const res = await fetch(`${BASE_URL}/wiki/${category}`);
    return res.json();
  },

  async getPage(category: string, pageId: string, level: number = 2): Promise<{ content: string }> {
    const res = await fetch(`${BASE_URL}/wiki/${category}/${pageId}?level=${level}`);
    return res.json();
  },

  async getGraph(): Promise<{ nodes: any[]; edges: any[] }> {
    const res = await fetch(`${BASE_URL}/graph/`);
    return res.json();
  },

  async search(query: string, topK: number = 5): Promise<any> {
    const res = await fetch(`${BASE_URL}/search/?q=${encodeURIComponent(query)}&top_k=${topK}`);
    return res.json();
  },
};
