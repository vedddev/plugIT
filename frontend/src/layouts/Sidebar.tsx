import { NavLink } from "react-router-dom";
import {
  BarChart3, BookOpen, Boxes, KeyRound, LayoutDashboard, ListOrdered, LogOut,
  MessageSquare, Server, Settings as SettingsIcon, UserPlus, X, type LucideIcon,
} from "lucide-react";
import { Brand } from "../components/Brand";
import { StatusDot } from "../components/StatusDot";
import { useGatewayHealth } from "../hooks/useGatewayHealth";
import { useAuth } from "../services/AuthContext";
import { useToast } from "../services/toast";
import { getUserDisplayName, getUserInitials } from "../services/user";

interface NavItem { to: string; label: string; icon: LucideIcon; adminOnly?: boolean }

const groups: { name?: string; items: NavItem[] }[] = [
  { items: [{ to: "/playground", label: "Playground", icon: MessageSquare }] },
  {
    name: "Traffic",
    items: [
      { to: "/overview", label: "Overview", icon: LayoutDashboard },
      { to: "/usage", label: "Usage", icon: BarChart3 },
      { to: "/requests", label: "Requests", icon: ListOrdered },
    ],
  },
  {
    name: "Gateway",
    items: [
      { to: "/api-keys", label: "API keys", icon: KeyRound },
      { to: "/invites", label: "Invites", icon: UserPlus, adminOnly: true },
      { to: "/models", label: "Models", icon: Boxes },
      { to: "/providers", label: "Providers", icon: Server },
      { to: "/settings", label: "Settings", icon: SettingsIcon },
    ],
  },
];

const HEALTH = {
  checking: { status: "neutral", label: "Checking gateway…" },
  online: { status: "ok", label: "Gateway online" },
  offline: { status: "down", label: "Gateway not responding" },
} as const;

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { user, signOut } = useAuth();
  const toast = useToast();
  const health = HEALTH[useGatewayHealth()];

  return (
    <aside className={`sidebar${open ? " sidebar--open" : ""}`}>
      <div className="sidebar__head">
        <Brand />
        <button className="icon-btn sidebar__close" type="button" aria-label="Close menu" onClick={onClose}><X size={20} /></button>
      </div>
      <nav className="sidebar__nav" aria-label="Main">
        {groups.map((group) => (
          <div className="sidebar__group" key={group.name ?? "top"}>
            {group.name && <div className="sidebar__group-name">{group.name}</div>}
            {group.items.filter((item) => !item.adminOnly || user?.role === "admin").map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                title={label}
                onClick={onClose}
                className={({ isActive }) => `sidebar__link${isActive ? " sidebar__link--active" : ""}`}
              >
                <Icon size={19} className="sidebar__icon" />
                <span className="sidebar__label">{label}</span>
              </NavLink>
            ))}
          </div>
        ))}
        <a className="sidebar__link" href="/docs" title="Documentation" target="_blank" rel="noreferrer">
          <BookOpen size={19} className="sidebar__icon" />
          <span className="sidebar__label">Documentation</span>
        </a>
      </nav>
      <div className="sidebar__footer">
        <div className="sidebar__health" role="status" title={health.label}><StatusDot status={health.status} label={health.label} /></div>
        {user && (
          <div className="sidebar__profile">
            <span className="sidebar__avatar" aria-hidden="true">{getUserInitials(user)}</span>
            <div className="sidebar__person"><strong>{getUserDisplayName(user)}</strong><span title={user.email}>{user.email}</span></div>
            <button
              className="icon-btn"
              type="button"
              aria-label="Sign out"
              title="Sign out"
              onClick={() => void signOut().then(() => toast.show("info", "Signed out", "Your session has ended."))}
            >
              <LogOut size={17} />
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}
