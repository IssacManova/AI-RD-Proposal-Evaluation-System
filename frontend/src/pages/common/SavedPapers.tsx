import { useCallback, useEffect, useMemo, useState } from 'react';
import toast from 'react-hot-toast';
import DashboardLayout from '../../components/layout/DashboardLayout';
import LoadingSpinner from '../../components/ui/LoadingSpinner';
import { libraryApi } from '../../api/library';
import { useAuth } from '../../context/AuthContext';
import type { BookmarkItem, UserRole } from '../../types';
import { formatDate } from '../../utils/format';
import { fetchAuthenticatedPdf } from '../../utils/downloadFile';
import {
  BookOpen,
  Bookmark,
  Database,
  Download,
  ExternalLink,
  FileText,
  LayoutDashboard,
  Trash2,
  Upload,
  User,
  UserCog,
  Users,
} from 'lucide-react';
import { Link } from 'react-router-dom';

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

export default function SavedPapers() {
  const { user } = useAuth();
  const role = (user?.role || 'common_user') as UserRole;
  const navItems = useMemo(() => getNavForRole(role), [role]);

  const [bookmarks, setBookmarks] = useState<BookmarkItem[]>([]);
  const [loading, setLoading] = useState(true);

  const loadBookmarks = useCallback(async () => {
    setLoading(true);
    try {
      const data = await libraryApi.getBookmarks();
      setBookmarks(data);
    } catch {
      toast.error('Failed to load saved papers');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBookmarks();
  }, [loadBookmarks]);

  const handleRemove = async (itemId: string) => {
    try {
      await libraryApi.removeBookmark(itemId);
      setBookmarks((prev) => prev.filter((b) => b.item_id !== itemId));
      toast.success('Removed from reading list');
    } catch {
      toast.error('Could not remove bookmark');
    }
  };

  return (
    <DashboardLayout items={navItems} role={role} pageTitle="Saved R&D Papers">
      <div className="mb-6 flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Saved Papers & Reading List</h1>
          <p className="text-sm text-slate-500 mt-1">
            Quick access to R&D white papers and approved proposals you bookmarked for reference.
          </p>
        </div>
        <Link to="/library" className="btn-secondary text-sm">
          <BookOpen className="w-4 h-4" /> Browse Library
        </Link>
      </div>

      {loading ? (
        <div className="flex justify-center py-20"><LoadingSpinner size="lg" /></div>
      ) : bookmarks.length === 0 ? (
        <div className="card p-12 text-center">
          <Bookmark className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <p className="text-sm font-bold text-slate-700">No Saved Papers Yet</p>
          <p className="text-xs text-slate-400 mt-1 mb-4">
            Save papers from the R&D Reference Library to build your reading list.
          </p>
          <Link to="/library" className="btn-primary text-xs inline-flex">
            Explore R&D Library
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {bookmarks.map((b) => (
            <div key={b._id} className="card p-5 flex items-center justify-between gap-4 flex-wrap">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 flex-wrap mb-1">
                  <span className="px-2 py-0.5 rounded-full bg-primary-50 text-primary-700 text-[11px] font-semibold">
                    {b.source}
                  </span>
                  {b.domain && (
                    <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 text-[11px] font-medium">
                      {b.domain}
                    </span>
                  )}
                  {b.year && <span className="text-xs text-slate-400">{b.year}</span>}
                </div>
                <p className="text-sm font-bold text-slate-800">{b.title}</p>
                <p className="text-xs text-slate-400 mt-1">Saved on {formatDate(b.saved_at)}</p>
              </div>
              <div className="flex items-center gap-2">
                {(b.source === 'public_proposal' || b.source === 'local_whitepaper') ? (
                  <>
                    <button
                      onClick={() =>
                        fetchAuthenticatedPdf(`/library/papers/${b.item_id}/download`, b.title, true)
                          .catch(() => toast.error('PDF file is unavailable on the server'))
                      }
                      className="btn-secondary text-xs py-1.5 px-3"
                    >
                      <ExternalLink className="w-3.5 h-3.5" /> View PDF
                    </button>
                    <button
                      onClick={() =>
                        fetchAuthenticatedPdf(`/library/papers/${b.item_id}/download`, b.title, false)
                          .catch(() => toast.error('PDF file is unavailable on the server'))
                      }
                      className="btn-secondary text-xs py-1.5 px-3"
                    >
                      <Download className="w-3.5 h-3.5" /> Download
                    </button>
                  </>
                ) : (
                  b.url && (
                    <a
                      href={b.url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn-secondary text-xs py-1.5 px-3"
                    >
                      <ExternalLink className="w-3.5 h-3.5" /> Open
                    </a>
                  )
                )}
                <button
                  onClick={() => handleRemove(b.item_id)}
                  className="p-2 rounded-lg bg-rose-50 text-rose-600 hover:bg-rose-100 transition-colors"
                  title="Remove bookmark"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </DashboardLayout>
  );
}
