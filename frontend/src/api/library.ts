import api from './axios';
import type { BookmarkItem, LibraryItem, LibraryStats } from '../types';

export interface IngestSummaryResponse {
  message: string;
  fetched: number;
  inserted: number;
  skipped: number;
  chunks_indexed: number;
}

export const libraryApi = {
  listPapers: async (params?: {
    q?: string;
    domain?: string;
    source?: string;
    type?: 'all' | 'paper' | 'proposal';
    limit?: number;
  }): Promise<{ items: LibraryItem[]; total: number; domains: string[] }> => {
    const res = await api.get('/library/papers', { params });
    return res.data;
  },

  semanticSearch: async (params: {
    q: string;
    domain?: string;
    source?: string;
    include_proposals?: boolean;
    top_k?: number;
  }): Promise<{ query: string; results: LibraryItem[]; count: number }> => {
    const res = await api.get('/library/search', { params });
    return res.data;
  },

  getPaperById: async (paperId: string): Promise<LibraryItem> => {
    const res = await api.get<{ paper: LibraryItem }>(`/library/papers/${paperId}`);
    return res.data.paper;
  },

  getBookmarks: async (): Promise<BookmarkItem[]> => {
    const res = await api.get<{ bookmarks: BookmarkItem[] }>('/library/bookmarks');
    return res.data.bookmarks;
  },

  addBookmark: async (
    itemId: string,
    payload: {
      title: string;
      source_type: string;
      source: string;
      domain: string;
      year?: number | null;
      url?: string;
    },
  ): Promise<void> => {
    await api.post(`/library/bookmarks/${itemId}`, payload);
  },

  removeBookmark: async (itemId: string): Promise<void> => {
    await api.delete(`/library/bookmarks/${itemId}`);
  },

  getStats: async (): Promise<LibraryStats> => {
    const res = await api.get<LibraryStats>('/library/stats');
    return res.data;
  },

  ingestOpenAlex: async (payload: {
    query: string;
    domain?: string;
    limit?: number;
  }): Promise<IngestSummaryResponse> => {
    const res = await api.post<IngestSummaryResponse>('/library/ingest/openalex', payload);
    return res.data;
  },

  ingestArxiv: async (payload: {
    query: string;
    domain?: string;
    limit?: number;
  }): Promise<IngestSummaryResponse> => {
    const res = await api.post<IngestSummaryResponse>('/library/ingest/arxiv', payload);
    return res.data;
  },

  ingestWhitepaperPdf: async (
    title: string,
    domain: string,
    authors: string,
    year: string,
    file: File,
  ): Promise<{ message: string; paper: LibraryItem }> => {
    const formData = new FormData();
    formData.append('title', title);
    formData.append('domain', domain);
    formData.append('authors', authors);
    if (year.trim()) formData.append('year', year.trim());
    formData.append('file', file);

    const res = await api.post('/library/ingest/pdf', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  reindexFaiss: async (): Promise<{
    message: string;
    proposals_indexed: number;
    papers_indexed: number;
    chunks_indexed: number;
  }> => {
    const res = await api.post('/library/reindex');
    return res.data;
  },

  deleteReferencePaper: async (paperId: string): Promise<void> => {
    await api.delete(`/library/papers/${paperId}`);
  },
};
