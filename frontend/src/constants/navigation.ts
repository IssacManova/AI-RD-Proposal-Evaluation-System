import {
  BookOpen,
  Bookmark,
  Database,
  FileText,
  LayoutDashboard,
  Upload,
  User,
  UserCog,
  Users,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { UserRole } from '../types';

export interface NavItem {
  label: string;
  href: string;
  icon: LucideIcon;
}

const NAVS_BY_ROLE: Record<UserRole, NavItem[]> = {
  researcher: [
    { label: 'Dashboard',       href: '/researcher',           icon: LayoutDashboard },
    { label: 'Upload Proposal', href: '/researcher/upload',    icon: Upload },
    { label: 'My Proposals',    href: '/researcher/proposals', icon: FileText },
    { label: 'R&D Library',     href: '/library',              icon: BookOpen },
    { label: 'Saved Papers',    href: '/library/bookmarks',    icon: Bookmark },
    { label: 'Profile',         href: '/researcher/profile',   icon: User },
  ],
  reviewer: [
    { label: 'Dashboard',            href: '/reviewer',           icon: LayoutDashboard },
    { label: 'Proposals for Review', href: '/reviewer/proposals', icon: FileText },
    { label: 'R&D Library',          href: '/library',            icon: BookOpen },
    { label: 'Saved Papers',         href: '/library/bookmarks',  icon: Bookmark },
    { label: 'Profile',              href: '/reviewer/profile',   icon: User },
  ],
  admin: [
    { label: 'Dashboard',      href: '/admin',                icon: LayoutDashboard },
    { label: 'Users',          href: '/admin/users',          icon: Users },
    { label: 'Proposals',      href: '/admin/proposals',      icon: FileText },
    { label: 'Knowledge Base', href: '/admin/knowledge-base', icon: Database },
    { label: 'R&D Library',    href: '/library',              icon: BookOpen },
    { label: 'Saved Papers',   href: '/library/bookmarks',    icon: Bookmark },
    { label: 'Profile',        href: '/admin/profile',        icon: UserCog },
  ],
  common_user: [
    { label: 'R&D Library',  href: '/library',           icon: BookOpen },
    { label: 'Saved Papers', href: '/library/bookmarks', icon: Bookmark },
    { label: 'Profile',      href: '/library/profile',   icon: User },
  ],
};

export function getNavItemsForRole(role?: string): NavItem[] {
  if (role && role in NAVS_BY_ROLE) {
    return NAVS_BY_ROLE[role as UserRole];
  }
  return NAVS_BY_ROLE.researcher;
}
