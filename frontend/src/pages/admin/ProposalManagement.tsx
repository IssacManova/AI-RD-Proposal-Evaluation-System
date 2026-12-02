import { useEffect, useState } from 'react';
import toast from 'react-hot-toast';
import DashboardLayout from '../../components/layout/DashboardLayout';
import ProposalTable from '../../components/proposals/ProposalTable';
import LoadingSpinner from '../../components/ui/LoadingSpinner';
import EmptyState from '../../components/ui/EmptyState';
import ErrorState from '../../components/ui/ErrorState';
import { proposalsApi } from '../../api/proposals';
import type { Proposal } from '../../types';
import {
  FileText, LayoutDashboard, Users, UserCog, Search,
  Brain, UserCheck, CheckCircle, Clock, X, Trash2, Loader2, AlertTriangle, Database,
} from 'lucide-react';

const navItems = [
  { label: 'Dashboard',      href: '/admin',                icon: LayoutDashboard },
  { label: 'Users',          href: '/admin/users',          icon: Users },
  { label: 'Proposals',      href: '/admin/proposals',      icon: FileText },
  { label: 'Knowledge Base', href: '/admin/knowledge-base', icon: Database },
  { label: 'Profile',        href: '/admin/profile',        icon: UserCog },
];

type AIFilter     = 'all' | 'evaluated' | 'awaiting';
type HumanFilter  = 'all' | 'reviewed' | 'awaiting';
type FormatFilter = 'all' | 'valid' | 'issues';

export default function ProposalManagement() {
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [loading, setLoading]     = useState(true);
  const [error, setError]         = useState<string | null>(null);
  const [search, setSearch]       = useState('');
  const [domainFilter, setDomainFilter] = useState('');
  const [aiFilter, setAIFilter]         = useState<AIFilter>('all');
  const [humanFilter, setHumanFilter]   = useState<HumanFilter>('all');
  const [formatFilter, setFormatFilter] = useState<FormatFilter>('all');

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState<Proposal | null>(null);
  const [deleting, setDeleting]         = useState(false);

  const load = () => {
    setLoading(true);
    setError(null);
    proposalsApi.getAllProposals()
      .then((data) => setProposals(data))
      .catch(() => setError('Failed to load proposals.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    const interval = setInterval(load, 5000);
    return () => clearInterval(interval);
  }, []);

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await proposalsApi.deleteProposal(deleteTarget._id);
      toast.success('Proposal deleted successfully');
      setProposals((prev) => prev.filter((p) => p._id !== deleteTarget._id));
      setDeleteTarget(null);
    } catch {
      toast.error('Failed to delete proposal');
    } finally {
      setDeleting(false);
    }
  };

  const domains = [...new Set(proposals.map((p) => p.domain))].sort();

  const filtered = proposals.filter((p) => {
    const matchSearch = !search ||
      p.title.toLowerCase().includes(search.toLowerCase()) ||
      p.researcher_email.toLowerCase().includes(search.toLowerCase()) ||
      p.domain.toLowerCase().includes(search.toLowerCase());

    const matchDomain = !domainFilter || p.domain === domainFilter;

    const matchAI =
      aiFilter === 'all'       ? true :
      aiFilter === 'evaluated' ? p.evaluation?.overall_score !== undefined && !p.evaluation?.error :
      /* awaiting */             p.evaluation?.overall_score === undefined && !p.evaluation?.error;

    const matchHuman =
      humanFilter === 'all'      ? true :
      humanFilter === 'reviewed' ? !!p.human_review :
      /* awaiting */               !p.human_review;

    const matchFormat =
      formatFilter === 'all'   ? true :
      formatFilter === 'valid'  ? p.format_check?.is_valid === true :
      /* issues */                p.format_check?.is_valid === false;

    return matchSearch && matchDomain && matchAI && matchHuman && matchFormat;
  });

  // Counts
  const aiEvaluated   = proposals.filter((p) => p.evaluation?.overall_score !== undefined && !p.evaluation?.error).length;
  const awaitingAI    = proposals.filter((p) => p.evaluation?.overall_score === undefined && !p.evaluation?.error).length;
  const humanReviewed = proposals.filter((p) => !!p.human_review).length;
  const awaitingHuman = proposals.filter((p) => p.evaluation?.overall_score !== undefined && !p.evaluation?.error && !p.human_review).length;

  const hasFilters = !!search || !!domainFilter || aiFilter !== 'all' || humanFilter !== 'all' || formatFilter !== 'all';

  const clearFilters = () => {
    setSearch('');
    setDomainFilter('');
    setAIFilter('all');
    setHumanFilter('all');
    setFormatFilter('all');
  };

  return (
    <DashboardLayout items={navItems} role="admin" pageTitle="Proposal Management">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-800">Proposal Management</h1>
        <p className="text-sm text-slate-500 mt-1">Monitor and manage all research proposals in the system.</p>
      </div>

      {/* Quick stats strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        {[
          { label: 'Total',             value: proposals.length,  icon: FileText,    cls: 'text-primary-600 bg-primary-50  border-primary-100'  },
          { label: 'AI Evaluated',      value: aiEvaluated,       icon: Brain,       cls: 'text-emerald-600 bg-emerald-50 border-emerald-100'  },
          { label: 'Awaiting AI',       value: awaitingAI,        icon: Clock,       cls: 'text-amber-600   bg-amber-50   border-amber-100'    },
          { label: 'Awaiting Review',   value: awaitingHuman,     icon: UserCheck,   cls: 'text-sky-600     bg-sky-50     border-sky-100'      },
        ].map(({ label, value, icon: Icon, cls }) => (
          <div key={label} className={`rounded-xl border p-3 flex items-center gap-3 ${cls}`}>
            <Icon className="w-4 h-4 flex-shrink-0 opacity-70" />
            <div>
              <p className="text-xl font-bold">{value}</p>
              <p className="text-xs opacity-75">{label}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Filter Toolbar */}
      <div className="card p-4 mb-5 space-y-3">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by title, researcher, or domain…"
              className="input-field pl-9"
            />
          </div>
          <select
            value={domainFilter}
            onChange={(e) => setDomainFilter(e.target.value)}
            className="input-field sm:w-52"
          >
            <option value="">All Domains</option>
            {domains.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
        </div>

        {/* Filter Pills */}
        <div className="flex flex-wrap items-center gap-4 pt-1 border-t border-slate-100">
          {/* AI Status filter */}
          <div className="flex items-center gap-2">
            <Brain className="w-3.5 h-3.5 text-slate-400" />
            <span className="text-xs font-semibold text-slate-500">AI:</span>
            {(['all', 'evaluated', 'awaiting'] as AIFilter[]).map((f) => (
              <button
                key={f}
                onClick={() => setAIFilter(f)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold transition-all ${
                  aiFilter === f
                    ? 'bg-primary-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {f === 'all' ? 'All' : f === 'evaluated' ? 'Evaluated' : 'Awaiting'}
              </button>
            ))}
          </div>

          {/* Human Review filter */}
          <div className="flex items-center gap-2">
            <UserCheck className="w-3.5 h-3.5 text-slate-400" />
            <span className="text-xs font-semibold text-slate-500">Review:</span>
            {(['all', 'reviewed', 'awaiting'] as HumanFilter[]).map((f) => (
              <button
                key={f}
                onClick={() => setHumanFilter(f)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold transition-all ${
                  humanFilter === f
                    ? 'bg-sky-500 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {f === 'all' ? 'All' : f === 'reviewed' ? 'Reviewed' : 'Awaiting'}
              </button>
            ))}
          </div>

          {/* Format filter */}
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-3.5 h-3.5 text-slate-400" />
            <span className="text-xs font-semibold text-slate-500">Format:</span>
            {(['all', 'valid', 'issues'] as FormatFilter[]).map((f) => (
              <button
                key={f}
                onClick={() => setFormatFilter(f)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold transition-all ${
                  formatFilter === f
                    ? 'bg-amber-500 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {f === 'all' ? 'All' : f === 'valid' ? 'Valid' : 'Issues'}
              </button>
            ))}
          </div>

          {hasFilters && (
            <button
              onClick={clearFilters}
              className="flex items-center gap-1 text-xs text-rose-500 hover:text-rose-600 font-semibold ml-auto"
            >
              <X className="w-3 h-3" /> Clear filters
            </button>
          )}
        </div>
      </div>

      {/* Results count */}
      {!loading && !error && (
        <div className="flex items-center gap-2 mb-3">
          <CheckCircle className="w-4 h-4 text-slate-400" />
          <p className="text-sm text-slate-500">
            Showing <span className="font-semibold text-slate-700">{filtered.length}</span> of {proposals.length} proposals
            {humanReviewed > 0 && <span className="ml-2 text-sky-600">· {humanReviewed} reviewed</span>}
          </p>
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-20"><LoadingSpinner size="lg" /></div>
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : filtered.length === 0 ? (
        proposals.length === 0 ? (
          <EmptyState
            title="No proposals yet"
            description="No proposals have been submitted to the system yet."
          />
        ) : (
          <EmptyState
            title="No matching proposals"
            description="Try adjusting your search or filter criteria."
          />
        )
      ) : (
        <ProposalTable
          proposals={filtered}
          role="admin"
          onDelete={(p) => setDeleteTarget(p)}
        />
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm px-4">
          <div className="bg-white rounded-2xl shadow-2xl p-6 max-w-sm w-full animate-slide-up">
            <div className="w-12 h-12 bg-rose-100 rounded-full flex items-center justify-center mb-4 mx-auto">
              <Trash2 className="w-6 h-6 text-rose-500" />
            </div>
            <h3 className="text-base font-bold text-slate-800 text-center mb-2">Delete Proposal</h3>
            <p className="text-sm text-slate-500 text-center mb-6">
              Are you sure you want to delete{' '}
              <span className="font-semibold text-slate-700">
                "{deleteTarget.title}"
              </span>
              ? This action cannot be undone.
            </p>
            <div className="flex gap-3">
              <button
                onClick={() => setDeleteTarget(null)}
                disabled={deleting}
                className="flex-1 btn-ghost text-slate-600 py-2.5 justify-center"
              >
                Cancel
              </button>
              <button
                onClick={confirmDelete}
                disabled={deleting}
                className="flex-1 bg-rose-500 hover:bg-rose-600 text-white rounded-xl py-2.5 text-sm font-semibold transition-colors flex items-center justify-center gap-2"
              >
                {deleting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
