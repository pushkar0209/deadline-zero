"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell,
  Bot,
  Briefcase,
  Calendar,
  Compass,
  FileSearch,
  GraduationCap,
  Kanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Trophy,
  User,
  Users,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { ApiStatusPill } from "./api-status-pill";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ size?: number }>;
  badge?: number;
}

interface StudentShellProps {
  title: string;
  breadcrumb: string;
  userName?: string;
  userEmail?: string;
  userRole?: string;
  unreadNotifications?: number;
  onLogout?: () => void;
  children: React.ReactNode;
}

export function StudentShell({
  title,
  breadcrumb,
  userName = "Student",
  userEmail = "",
  userRole = "student",
  unreadNotifications = 0,
  onLogout,
  children,
}: StudentShellProps) {
  const pathname = usePathname();
  const [theme, setTheme] = useState<"light" | "dark">(() =>
    typeof window !== "undefined" && window.localStorage.getItem("dz_theme") === "dark"
      ? "dark"
      : "light"
  );
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    window.localStorage.setItem("dz_theme", next);
    document.documentElement.setAttribute("data-theme", next);
  }

  const discoverItems: NavItem[] = [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/opportunities", label: "Discover All", icon: Compass },
    { href: "/internships", label: "Internships", icon: Briefcase },
    { href: "/jobs", label: "Jobs", icon: Sparkles },
    { href: "/hackathons", label: "Hackathons", icon: Trophy },
    { href: "/scholarships", label: "Scholarships", icon: GraduationCap },
  ];

  const trackItems: NavItem[] = [
    { href: "/applications", label: "Applications", icon: Kanban },
    { href: "/calendar", label: "Deadline Calendar", icon: Calendar },
    { href: "/resume", label: "Resume Analyzer", icon: FileSearch },
    { href: "/skill-gap", label: "Skill Gap", icon: Sparkles },
    { href: "/roadmap", label: "Career Roadmap", icon: Compass },
    { href: "/interview-prep", label: "Interview Prep", icon: Bot },
    { href: "/assistant", label: "AI Assistant", icon: Bot },
  ];

  const connectedItems: NavItem[] = [
    { href: "/autopilot", label: "Autopilot", icon: Sparkles },
    { href: "/connected-accounts", label: "Connected Accounts", icon: Calendar },
    { href: "/teammates", label: "Find Teammates", icon: Users },
    { href: "/teams", label: "My Teams", icon: Users },
  ];

  const accountItems: NavItem[] = [
    { href: "/profile", label: "Student Profile", icon: User },
    {
      href: "/notifications",
      label: "Notifications",
      icon: Bell,
      badge: unreadNotifications > 0 ? unreadNotifications : undefined,
    },
    { href: "/settings", label: "Settings", icon: Settings },
  ];

  if (userRole === "admin" || userRole === "institution_admin" || userRole === "placement_officer") {
    accountItems.push({ href: "/college", label: "College Dashboard", icon: GraduationCap });
  }
  if (userRole === "admin") {
    accountItems.push({ href: "/admin", label: "Admin Console", icon: ShieldCheck });
  }

  const initials = userName
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("") || "DZ";

  function renderNavGroup(label: string, items: NavItem[]) {
    return (
      <>
        <div className="nav-label second-label">{label}</div>
        <nav className="nav-list" aria-label={label}>
          {items.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname?.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`nav-item ${active ? "active" : ""}`}
              >
                <Icon size={16} />
                <span>{item.label}</span>
                {item.badge !== undefined && <span className="nav-count">{item.badge}</span>}
              </Link>
            );
          })}
        </nav>
      </>
    );
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileOpen ? "block fixed inset-y-0 left-0 z-40" : ""}`}>
        <div className="brand-lockup justify-between">
          <div className="flex items-center gap-3">
            <div className="brand-mark">
              D<span>Z</span>
            </div>
            <div>
              <strong>DEADLINE ZERO</strong>
              <small>STUDENT INTELLIGENCE</small>
            </div>
          </div>
          {mobileOpen && (
            <button
              type="button"
              className="icon-button md:hidden"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation"
            >
              <X size={16} />
            </button>
          )}
        </div>

        {renderNavGroup("DISCOVER", discoverItems)}
        {renderNavGroup("CAREER & PREPARE", trackItems)}
        {renderNavGroup("CONNECTED OS", connectedItems)}
        {renderNavGroup("ACCOUNT", accountItems)}

        <div className="sidebar-bottom">
          <div className="profile-row">
            <div className="profile-avatar">{initials}</div>
            <div>
              <strong>{userName}</strong>
              <small>{userEmail || "Student Workspace"}</small>
            </div>
            {onLogout && (
              <button
                type="button"
                onClick={onLogout}
                className="icon-button"
                title="Sign out"
                aria-label="Sign out"
              >
                <LogOut size={14} />
              </button>
            )}
          </div>
        </div>
      </aside>

      <div className="main-panel">
        <header className="topbar">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="icon-button md:hidden"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label="Toggle navigation"
            >
              <Menu size={16} />
            </button>
            <div className="breadcrumb">
              DEADLINE ZERO <span>/</span> <strong>{breadcrumb}</strong>
            </div>
          </div>

          <div className="top-actions">
            <ApiStatusPill />
            <button
              type="button"
              onClick={toggleTheme}
              className="icon-button"
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              title={theme === "dark" ? "Light mode" : "Dark mode"}
            >
              {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
            </button>
            <Link href="/notifications" className="icon-button" aria-label="Notifications">
              <Bell size={15} />
              {unreadNotifications > 0 && <i />}
            </Link>
            <div className="top-avatar">{initials}</div>
          </div>
        </header>

        <main className="content-wrap">
          <div className="welcome-row">
            <div>
              <div className="eyebrow">
                STUDENT PLATFORM <span>/</span> {breadcrumb.toUpperCase()}
              </div>
              <h1>{title}</h1>
            </div>
          </div>
          {children}
        </main>
      </div>
    </div>
  );
}
