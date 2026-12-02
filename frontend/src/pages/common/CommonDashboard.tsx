import { useCallback, useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import DashboardLayout from '../../components/layout/DashboardLayout';
import StatCard from '../../components/ui/StatCard';
import LoadingSpinner from '../../components/ui/LoadingSpinner';
import Modal from '../../components/ui/Modal';
import { libraryApi } from '../../api/library';
import { useAuth } from '../../context/AuthContext';
import { fetchAuthenticatedPdf } from '../../utils/downloadFile';
import type { LibraryItem, LibraryStats, UserRole } from '../../types';
import {
  BookOpen,
  Bookmark,
  BookmarkCheck,
  Copy,
  Database,
  Download,
  ExternalLink,
  FileText,
  Filter,
  Globe,
  LayoutDashboard,
  Search,
  Sparkles,
  Upload,
  User,
  UserCog,
  Users,
  X,
} from 'lucide-react';

function getNavForRole(role?: UserRole) {
  if (role === 'researcher') {
    return [
      { label: 'Dashboard', href: '/researcher', icon: LayoutDashboard },
      { label: 'Upload Proposal', href: '/researcher/upload', icon: Upload },
      { label: 'My Proposals', href: '/researcher/proposals', icon: FileText },
      { label: 'R&D Library', href: '/library', icon: BookOpen },
      { label: 'Saved Papers', href: '/library/bookmarks', icon: Bookmark },
      { label: 'Profile', href: '/researcher/profile', icon: User },
    ];
  }
  if (role === 'reviewer') {
    return [
      { label: 'Dashboard', href: '/reviewer', icon: LayoutDashboard },
      { label: 'Proposals for Review', href: '/reviewer/proposals', icon: FileText },
      { label: 'R&D Library', href: '/library', icon: BookOpen },
      { label: 'Saved Papers', href: '/library/bookmarks', icon: Bookmark },
      { label: 'Profile', href: '/reviewer/profile', icon: User },
    ];
  }
  if (role === 'admin') {
    return [
      { label: 'Dashboard', href: '/admin', icon: LayoutDashboard },
      { label: 'Users', href: '/admin/users', icon: Users },
      { label: 'Proposals', href: '/admin/proposals', icon: FileText },
      { label: 'Knowledge Base', href: '/admin/knowledge-base', icon: Database },
      { label: 'R&D Library', href: '/library', icon: BookOpen },
      { label: 'Profile', href: '/admin/profile', icon: UserCog },
    ];
  }
  return [
    { label: 'R&D Library', href: '/library', icon: BookOpen },
    { label: 'Saved Papers', href: '/library/bookmarks', icon: Bookmark },
    { label: 'Profile', href: '/library/profile', icon: User },
  ];
}

const sourceBadge = (source: string) => {
  const s = (source || '').toLowerCase();
  if (s === 'openalex') return { label: 'OpenAlex', cls: 'bg-sky-50 text-sky-700 ring-1 ring-sky-200' };
  if (s === 'arxiv') return { label: 'arXiv White Paper', cls: 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200' };
  if (s === 'local_whitepaper') return { label: 'Uploaded White Paper', cls: 'bg-violet-50 text-violet-700 ring-1 ring-violet-200' };
  if (s === 'public_proposal') return { label: 'Approved R&D Proposal', cls: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200' };
  return { label: source || 'Research Paper', cls: 'bg-slate-100 text-slate-600' };
};

export default function CommonDashboard() {
  const { user } = useAuth();
  const role = (user?.role || 'common_user') as UserRole;
  const navItems = useMemo(() => getNavForRole(role), [role]);

  const [items, setItems] = useState<LibraryItem[]>([]);
  const [domains, setDomains] = useState<string[]>([]);
  const [stats, setStats] = useState<LibraryStats | null>(null);
  const [bookmarkedIds, setBookmarkedIds] = useState<Set<string>>(new Set());

  const [query, setQuery] = useState('');
  const [activeSearchQuery, setActiveSearchQuery] = useState('');
  const [domainFilter, setDomainFilter] = useState('all');
  const [sourceFilter, setSourceFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);

  const [selectedPaper, setSelectedPaper] = useState<LibraryItem | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const openPaperDetail = async (item: LibraryItem) => {
    setSelectedPaper(item);
    if (item.source === 'public_proposal' || item.source === 'local_whitepaper') {
      setLoadingDetail(true);
      try {
        const full = await libraryApi.getPaperById(item._id);
        setSelectedPaper((prev) => (prev && prev._id === item._id ? { ...prev, ...full } : prev));
      } catch {
        // Keep summary card data if detail fetch fails
      } finally {
        setLoadingDetail(false);
      }
    }
  };

  const handleLocalPdf = async (item: LibraryItem, inline: boolean) => {
    try {
      await fetchAuthenticatedPdf(`/library/papers/${item._id}/download`, item.title, inline);
    } catch {
      toast.error('PDF file is not available on the server; view the full text in Read Details.');
    }
  };

  const loadLibrary = useCallback(async () => {
    setLoading(true);
    try {
      const [listRes, statsRes, bookmarksRes] = await Promise.all([
        libraryApi.listPapers({
          domain: domainFilter !== 'all' ? domainFilter : undefined,
          source: sourceFilter !== 'all' ? sourceFilter : undefined,
          limit: 60,
        }),
        libraryApi.getStats(),
        libraryApi.getBookmarks(),
      ]);
      setItems(listRes.items);
      setDomains(listRes.domains);
      setStats(statsRes);
      setBookmarkedIds(new Set(bookmarksRes.map((b) => b.item_id)));
    } catch {
      toast.error('Failed to load R&D Reference Library');
    } finally {
      setLoading(false);
    }
  }, [domainFilter, sourceFilter]);

  useEffect(() => {
    if (!activeSearchQuery) {
      loadLibrary();
    }
  }, [loadLibrary, activeSearchQuery]);

  const handleSemanticSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      setActiveSearchQuery('');
      return;
    }
    setSearching(true);
    setActiveSearchQuery(trimmed);
    try {
      const res = await libraryApi.semanticSearch({
        q: trimmed,
        domain: domainFilter !== 'all' ? domainFilter : undefined,
        source: sourceFilter !== 'all' ? sourceFilter : undefined,
        include_proposals: true,
        top_k: 15,
      });
      setItems(res.results);
    } catch {
      toast.error('Semantic search failed');
    } finally {
      setSearching(false);
    }
  };

  const clearSearch = () => {
    setQuery('');
    setActiveSearchQuery('');
  };

  const toggleBookmark = async (item: LibraryItem) => {
    const isSaved = bookmarkedIds.has(item._id);
    try {
      if (isSaved) {
        await libraryApi.removeBookmark(item._id);
        setBookmarkedIds((prev) => {
          const next = new Set(prev);
          next.delete(item._id);
          return next;
        });
        toast.success('Removed from Saved Papers');
      } else {
        await libraryApi.addBookmark(item._id, {
          title: item.title,
          source_type: item.source_type,
          source: item.source,
          domain: item.domain,
          year: item.year,
          url: item.pdf_url || item.url || '',
        });
        setBookmarkedIds((prev) => new Set(prev).add(item._id));
        toast.success('Saved to your Reading List');
      }
    } catch {
      toast.error('Could not update bookmark');
    }
  };

  const copyCitation = (item: LibraryItem, style: 'ieee' | 'bibtex') => {
    const authorsStr = item.authors?.length ? item.authors.join(', ') : 'Unknown Author';
    const yearStr = item.year || new Date().getFullYear();
    const citation =
      style === 'ieee'
        ? `${authorsStr}, "${item.title}," ${item.domain} (${item.source.toUpperCase()}), ${yearStr}.${item.url ? ` Available: ${item.url}` : ''}`
        : `@article{rd_${item._id.slice(-6)},\n  title={${item.title}},\n  author={${authorsStr}},\n  year={${yearStr}},\n  note={${item.domain} - ${item.source}}\n}`;
    navigator.clipboard.writeText(citation);
    toast.success(`${style.toUpperCase()} citation copied!`);
  };

  return (
    <DashboardLayout items={navItems} role={role} pageTitle="R&D Reference Library">
      {/* Header */}
      <div className="mb-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-violet-50 text-violet-700 text-xs font-semibold mb-2">
            <Sparkles className="w-3.5 h-3.5" />
            FAISS + Sentence-BERT Semantic Paper Discovery
          </div>
          <h1 className="text-2xl font-bold text-slate-800">R&D White Papers & Reference Library</h1>
          <p className="text-sm text-slate-500 mt-1">
            Explore indexed research white papers (OpenAlex & arXiv) alongside approved R&D proposals.
          </p>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard
          title="Reference Papers"
          value={stats?.total_reference_papers ?? 0}
          icon={BookOpen}
          color="indigo"
        />
        <StatCard
          title="Public R&D Proposals"
          value={stats?.public_proposals_count ?? 0}
          icon={FileText}
          color="emerald"
        />
        <StatCard
          title="FAISS Vectors Indexed"
          value={(stats?.faiss_papers.total_chunks ?? 0) + (stats?.faiss_proposals.total_chunks ?? 0)}
          icon={Database}
          color="sky"
        />
        <StatCard
          title="Saved Papers"
          value={bookmarkedIds.size}
          icon={Bookmark}
          color="amber"
        />
      </div>

      {/* Semantic Search Bar + Filters */}
      <div className="card p-5 mb-6 space-y-4">
        <form onSubmit={handleSemanticSearch} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Semantic search by concept, problem statement, or methodology (e.g. federated learning healthcare privacy)..."
              className="input-field pl-10 pr-9"
            />
            {query && (
              <button
                type="button"
                onClick={clearSearch}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>
          <button
            type="submit"
            disabled={searching}
            className="btn-primary px-5 justify-center whitespace-nowrap"
          >
            {searching ? <LoadingSpinner size="sm" /> : <Sparkles className="w-4 h-4" />}
            Semantic Search
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500">
            <Filter className="w-3.5 h-3.5" /> Filters:
          </div>
          <select
            value={domainFilter}
            onChange={(e) => setDomainFilter(e.target.value)}
            className="input-field w-auto py-1.5 text-xs"
          >
            <option value="all">All Domains</option>
            {domains.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>

          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="input-field w-auto py-1.5 text-xs"
          >
            <option value="all">All Sources</option>
            <option value="openalex">OpenAlex</option>
            <option value="arxiv">arXiv White Papers</option>
            <option value="local_whitepaper">Uploaded White Papers</option>
            <option value="public_proposal">Approved R&D Proposals</option>
          </select>

          {activeSearchQuery && (
            <span className="text-xs text-primary-600 font-medium bg-primary-50 px-2.5 py-1 rounded-full">
              Showing FAISS semantic matches for “{activeSearchQuery}”
            </span>
          )}
        </div>
      </div>

      {/* Results Grid */}
      {loading || searching ? (
        <div className="flex justify-center py-20"><LoadingSpinner size="lg" /></div>
      ) : items.length === 0 ? (
        <div className="card p-12 text-center">
          <BookOpen className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <p className="text-sm font-bold text-slate-700">No Matching R&D Papers Found</p>
          <p className="text-xs text-slate-400 mt-1">
            Try broadening your semantic query or clearing domain/source filters.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {items.map((item) => {
            const badge = sourceBadge(item.source);
            const saved = bookmarkedIds.has(item._id);
            return (
              <div
                key={item._id}
                className="card p-5 flex flex-col justify-between hover:shadow-card-hover transition-all duration-200"
              >
                <div>
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${badge.cls}`}>
                        {badge.label}
                      </span>
                      <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 text-[11px] font-medium">
                        {item.domain}
                      </span>
                      {item.year && (
                        <span className="text-[11px] text-slate-400 font-medium">{item.year}</span>
                      )}
                    </div>

                    {typeof item.similarity_score === 'number' && (
                      <span className="px-2.5 py-0.5 rounded-full bg-primary-50 text-primary-700 text-xs font-bold flex-shrink-0">
                        {item.similarity_score.toFixed(1)}% match
                      </span>
                    )}
                  </div>

                  <h3
                    onClick={() => openPaperDetail(item)}
                    className="text-base font-bold text-slate-800 hover:text-primary-600 cursor-pointer transition-colors leading-snug"
                  >
                    {item.title}
                  </h3>

                  <p className="text-xs text-slate-400 mt-1 truncate">
                    {item.authors?.length ? item.authors.join(', ') : 'Research Author'}
                    {item.citation_count ? ` · ${item.citation_count.toLocaleString()} citations` : ''}
                  </p>

                  <p className="text-xs text-slate-600 mt-3 line-clamp-3 leading-relaxed">
                    {item.abstract}
                  </p>

                  {item.matched_snippet && activeSearchQuery && (
                    <div className="mt-3 p-2.5 rounded-lg bg-primary-50/60 border border-primary-100 text-[11px] text-primary-800 line-clamp-2">
                      <span className="font-semibold">Matched passage:</span> {item.matched_snippet}
                    </div>
                  )}
                </div>

                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between gap-2 flex-wrap">
                  <button
                    onClick={() => openPaperDetail(item)}
                    className="text-xs font-semibold text-primary-600 hover:text-primary-700"
                  >
                    Read Full Paper & Cite →
                  </button>

                  <div className="flex items-center gap-2 flex-wrap">
                    {(item.source === 'public_proposal' || item.source === 'local_whitepaper') ? (
                      <>
                        <button
                          onClick={() => handleLocalPdf(item, true)}
                          className="btn-ghost text-xs py-1 px-2.5 flex items-center gap-1"
                        >
                          <ExternalLink className="w-3.5 h-3.5" /> View PDF
                        </button>
                        <button
                          onClick={() => handleLocalPdf(item, false)}
                          className="btn-ghost text-xs py-1 px-2.5 flex items-center gap-1 text-emerald-700 hover:bg-emerald-50"
                        >
                          <Download className="w-3.5 h-3.5" /> Download
                        </button>
                      </>
                    ) : (
                      <>
                        {item.url && (
                          <a
                            href={item.url}
                            target="_blank"
                            rel="noreferrer"
                            className="btn-ghost text-xs py-1 px-2.5 flex items-center gap-1"
                          >
                            <ExternalLink className="w-3.5 h-3.5" /> Source
                          </a>
                        )}
                        {item.pdf_url && (
                          <a
                            href={item.pdf_url}
                            target="_blank"
                            rel="noreferrer"
                            download
                            className="btn-ghost text-xs py-1 px-2.5 flex items-center gap-1 text-emerald-700 hover:bg-emerald-50"
                          >
                            <Download className="w-3.5 h-3.5" /> Download PDF
                          </a>
                        )}
                      </>
                    )}
                    <button
                      onClick={() => toggleBookmark(item)}
                      className={`px-2.5 py-1 rounded-lg text-xs font-semibold flex items-center gap-1 transition-colors ${
                        saved
                          ? 'bg-amber-50 text-amber-700 border border-amber-200'
                          : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                      }`}
                    >
                      {saved ? <BookmarkCheck className="w-3.5 h-3.5" /> : <Bookmark className="w-3.5 h-3.5" />}
                      {saved ? 'Saved' : 'Save'}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Paper Detail & Citation Modal */}
      {selectedPaper && (
        <Modal
          isOpen={!!selectedPaper}
          onClose={() => setSelectedPaper(null)}
          title={selectedPaper.title}
          size="lg"
        >
          <div className="space-y-4">
            <div className="flex items-center gap-2 flex-wrap">
              <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${sourceBadge(selectedPaper.source).cls}`}>
                {sourceBadge(selectedPaper.source).label}
              </span>
              <span className="px-2.5 py-0.5 rounded-md bg-slate-100 text-slate-600 text-xs font-medium flex items-center gap-1">
                <Globe className="w-3 h-3" /> {selectedPaper.domain}
              </span>
              {selectedPaper.year && (
                <span className="text-xs text-slate-500 font-medium">Year: {selectedPaper.year}</span>
              )}
            </div>

            {selectedPaper.authors?.length > 0 && (
              <p className="text-xs text-slate-500">
                <span className="font-semibold text-slate-700">Authors:</span> {selectedPaper.authors.join(', ')}
              </p>
            )}

            <div>
              <p className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">Abstract / Summary</p>
              <p className="text-sm text-slate-600 leading-relaxed whitespace-pre-line">
                {selectedPaper.abstract}
              </p>
            </div>

            {loadingDetail && (
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <LoadingSpinner size="sm" /> Loading full paper text…
              </div>
            )}

            {selectedPaper.full_text_preview && (
              <div>
                <p className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-1.5">
                  Full Paper Content Preview
                </p>
                <div className="max-h-56 overflow-y-auto p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600 leading-relaxed whitespace-pre-line">
                  {selectedPaper.full_text_preview}
                </div>
              </div>
            )}

            <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
              <button
                onClick={() => copyCitation(selectedPaper, 'ieee')}
                className="btn-secondary text-xs py-2 px-3"
              >
                <Copy className="w-3.5 h-3.5" /> Copy IEEE Citation
              </button>
              <button
                onClick={() => copyCitation(selectedPaper, 'bibtex')}
                className="btn-secondary text-xs py-2 px-3"
              >
                <Copy className="w-3.5 h-3.5" /> Copy BibTeX
              </button>
              {(selectedPaper.source === 'public_proposal' || selectedPaper.source === 'local_whitepaper') ? (
                <>
                  <button
                    onClick={() => handleLocalPdf(selectedPaper, true)}
                    className="btn-secondary text-xs py-2 px-3"
                  >
                    <ExternalLink className="w-3.5 h-3.5" /> View PDF
                  </button>
                  <button
                    onClick={() => handleLocalPdf(selectedPaper, false)}
                    className="btn-primary text-xs py-2 px-3"
                  >
                    <Download className="w-3.5 h-3.5" /> Download PDF
                  </button>
                </>
              ) : (
                <>
                  {selectedPaper.url && (
                    <a
                      href={selectedPaper.url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn-secondary text-xs py-2 px-3"
                    >
                      <ExternalLink className="w-3.5 h-3.5" /> Open Source
                    </a>
                  )}
                  {selectedPaper.pdf_url && (
                    <a
                      href={selectedPaper.pdf_url}
                      target="_blank"
                      rel="noreferrer"
                      download
                      className="btn-primary text-xs py-2 px-3"
                    >
                      <Download className="w-3.5 h-3.5" /> Download PDF
                    </a>
                  )}
                </>
              )}
            </div>
          </div>
        </Modal>
      )}
    </DashboardLayout>
  );
}
