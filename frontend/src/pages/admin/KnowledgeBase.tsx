import { useCallback, useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import DashboardLayout from '../../components/layout/DashboardLayout';
import StatCard from '../../components/ui/StatCard';
import LoadingSpinner from '../../components/ui/LoadingSpinner';
import { libraryApi } from '../../api/library';
import type { LibraryItem, LibraryStats } from '../../types';
import {
  BookOpen,
  Database,
  FileText,
  Globe,
  Layers,
  LayoutDashboard,
  RefreshCw,
  Trash2,
  Upload,
  UserCog,
  Users,
} from 'lucide-react';

const navItems = [
  { label: 'Dashboard',      href: '/admin',                icon: LayoutDashboard },
  { label: 'Users',          href: '/admin/users',          icon: Users },
  { label: 'Proposals',      href: '/admin/proposals',      icon: FileText },
  { label: 'Knowledge Base', href: '/admin/knowledge-base', icon: Database },
  { label: 'Profile',        href: '/admin/profile',        icon: UserCog },
];

export default function KnowledgeBase() {
  const [stats, setStats] = useState<LibraryStats | null>(null);
  const [papers, setPapers] = useState<LibraryItem[]>([]);
  const [loading, setLoading] = useState(true);

  // OpenAlex / arXiv import state
  const [sourceProvider, setSourceProvider] = useState<'openalex' | 'arxiv'>('openalex');
  const [query, setQuery] = useState('');
  const [domainOverride, setDomainOverride] = useState('');
  const [limit, setLimit] = useState(15);
  const [ingesting, setIngesting] = useState(false);

  // Local PDF white paper upload state
  const [pdfTitle, setPdfTitle] = useState('');
  const [pdfDomain, setPdfDomain] = useState('');
  const [pdfAuthors, setPdfAuthors] = useState('');
  const [pdfYear, setPdfYear] = useState('');
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [uploadingPdf, setUploadingPdf] = useState(false);

  const [reindexing, setReindexing] = useState(false);

  const fetchAll = useCallback(async () => {
    setLoading(true);
    try {
      const [s, list] = await Promise.all([
        libraryApi.getStats(),
        libraryApi.listPapers({ type: 'paper', limit: 60 }),
      ]);
      setStats(s);
      setPapers(list.items);
    } catch {
      toast.error('Failed to load Knowledge Base stats');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  const handleApiIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) {
      toast.error('Enter a search topic to ingest papers');
      return;
    }
    setIngesting(true);
    try {
      const payload = {
        query: query.trim(),
        domain: domainOverride.trim() || undefined,
        limit,
      };
      const res =
        sourceProvider === 'openalex'
          ? await libraryApi.ingestOpenAlex(payload)
          : await libraryApi.ingestArxiv(payload);
      toast.success(res.message);
      setQuery('');
      fetchAll();
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Ingestion failed';
      toast.error(msg);
    } finally {
      setIngesting(false);
    }
  };

  const handlePdfUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pdfFile || !pdfTitle.trim() || !pdfDomain.trim()) {
      toast.error('Please provide title, domain, and a PDF file');
      return;
    }
    setUploadingPdf(true);
    try {
      const res = await libraryApi.ingestWhitepaperPdf(
        pdfTitle.trim(),
        pdfDomain.trim(),
        pdfAuthors.trim(),
        pdfYear,
        pdfFile,
      );
      toast.success(res.message);
      setPdfTitle('');
      setPdfDomain('');
      setPdfAuthors('');
      setPdfYear('');
      setPdfFile(null);
      fetchAll();
    } catch {
      toast.error('Failed to upload white paper PDF');
    } finally {
      setUploadingPdf(false);
    }
  };

  const handleReindex = async () => {
    setReindexing(true);
    try {
      const res = await libraryApi.reindexFaiss();
      toast.success(res.message);
      fetchAll();
    } catch {
      toast.error('FAISS rebuild failed');
    } finally {
      setReindexing(false);
    }
  };

  const handleDeletePaper = async (paperId: string) => {
    try {
      await libraryApi.deleteReferencePaper(paperId);
      setPapers((prev) => prev.filter((p) => p._id !== paperId));
      toast.success('Paper removed from MongoDB & FAISS');
      fetchAll();
    } catch {
      toast.error('Failed to delete paper');
    }
  };

  return (
    <DashboardLayout items={navItems} role="admin" pageTitle="FAISS Knowledge Base">
      <div className="mb-8 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">FAISS Research Knowledge Base</h1>
          <p className="text-sm text-slate-500 mt-1">
            Merge OpenAlex, arXiv, and local white-paper PDFs into FAISS to boost similarity search accuracy.
          </p>
        </div>
        <button
          onClick={handleReindex}
          disabled={reindexing}
          className="btn-secondary text-sm self-start sm:self-auto"
        >
          <RefreshCw className={`w-4 h-4 ${reindexing ? 'animate-spin' : ''}`} />
          {reindexing ? 'Rebuilding FAISS…' : 'Rebuild FAISS Indexes'}
        </button>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard
          title="Indexed Papers"
          value={stats?.total_reference_papers ?? 0}
          icon={BookOpen}
          color="indigo"
        />
        <StatCard
          title="Paper Chunks (FAISS)"
          value={stats?.faiss_papers.total_chunks ?? 0}
          icon={Layers}
          color="sky"
        />
        <StatCard
          title="Proposal Chunks (FAISS)"
          value={stats?.faiss_proposals.total_chunks ?? 0}
          icon={Database}
          color="emerald"
        />
        <StatCard
          title="Vector Dimension"
          value={stats?.faiss_papers.dimension ?? 384}
          icon={Globe}
          color="amber"
        />
      </div>

      {/* Two ingestion panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        {/* Live API Import */}
        <form onSubmit={handleApiIngest} className="card p-6 space-y-4">
          <div>
            <h2 className="text-base font-bold text-slate-800 flex items-center gap-2">
              <Globe className="w-4 h-4 text-primary-600" />
              Import from OpenAlex / arXiv API
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Fetch peer-reviewed papers and white papers directly into MongoDB & FAISS.
            </p>
          </div>

          <div className="flex gap-2">
            {(['openalex', 'arxiv'] as const).map((prov) => (
              <button
                key={prov}
                type="button"
                onClick={() => setSourceProvider(prov)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  sourceProvider === prov
                    ? 'bg-primary-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {prov === 'openalex' ? 'OpenAlex (Multi-Domain)' : 'arXiv (Preprints & CS/AI)'}
              </button>
            ))}
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Topic / Keywords *</label>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. retrieval augmented generation vector database"
              className="input-field"
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Domain Label (Optional)</label>
              <input
                type="text"
                value={domainOverride}
                onChange={(e) => setDomainOverride(e.target.value)}
                placeholder="e.g. Healthcare AI"
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Papers to Fetch</label>
              <input
                type="number"
                min={1}
                max={50}
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="input-field"
              />
            </div>
          </div>

          <button type="submit" disabled={ingesting} className="btn-primary w-full justify-center">
            {ingesting ? <LoadingSpinner size="sm" /> : <Database className="w-4 h-4" />}
            {ingesting ? 'Fetching & Indexing…' : `Fetch & Index from ${sourceProvider === 'openalex' ? 'OpenAlex' : 'arXiv'}`}
          </button>
        </form>

        {/* Local White Paper PDF Upload */}
        <form onSubmit={handlePdfUpload} className="card p-6 space-y-4">
          <div>
            <h2 className="text-base font-bold text-slate-800 flex items-center gap-2">
              <Upload className="w-4 h-4 text-violet-600" />
              Upload White Paper PDF
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              Add institutional or industry white-paper PDFs directly into the FAISS corpus.
            </p>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Paper Title *</label>
            <input
              type="text"
              value={pdfTitle}
              onChange={(e) => setPdfTitle(e.target.value)}
              placeholder="e.g. Enterprise AI Governance White Paper"
              className="input-field"
              required
            />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Domain *</label>
              <input
                type="text"
                value={pdfDomain}
                onChange={(e) => setPdfDomain(e.target.value)}
                placeholder="Cybersecurity"
                className="input-field"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Authors</label>
              <input
                type="text"
                value={pdfAuthors}
                onChange={(e) => setPdfAuthors(e.target.value)}
                placeholder="Jane Doe, John"
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Year</label>
              <input
                type="number"
                value={pdfYear}
                onChange={(e) => setPdfYear(e.target.value)}
                placeholder="2026"
                className="input-field"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">PDF File *</label>
            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-slate-500 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-primary-50 file:text-primary-700 hover:file:bg-primary-100"
              required
            />
          </div>

          <button type="submit" disabled={uploadingPdf} className="btn-primary w-full justify-center">
            {uploadingPdf ? <LoadingSpinner size="sm" /> : <Upload className="w-4 h-4" />}
            {uploadingPdf ? 'Extracting & Indexing…' : 'Ingest White Paper PDF'}
          </button>
        </form>
      </div>

      {/* Indexed Papers Table */}
      <div className="card overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
          <div>
            <p className="text-sm font-bold text-slate-800">Indexed Reference Corpus</p>
            <p className="text-xs text-slate-400">Latest {papers.length} papers indexed in MongoDB & FAISS</p>
          </div>
          <button onClick={fetchAll} className="btn-ghost text-xs">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>

        {loading ? (
          <div className="p-10 flex justify-center"><LoadingSpinner /></div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-100 text-left text-xs font-semibold text-slate-500">
                  <th className="px-5 py-3">Title</th>
                  <th className="px-4 py-3">Domain</th>
                  <th className="px-4 py-3">Source</th>
                  <th className="px-4 py-3">Year</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {papers.map((p) => (
                  <tr key={p._id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-medium text-slate-800 max-w-md truncate">{p.title}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{p.domain}</td>
                    <td className="px-4 py-3">
                      <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-xs font-semibold">
                        {p.source}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">{p.year || '—'}</td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => handleDeletePaper(p._id)}
                        className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50 transition-colors"
                        title="Remove from corpus"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
