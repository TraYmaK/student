import { useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import {
  BarChart3,
  CalendarCheck,
  Car,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  UserRound,
  X,
} from "lucide-react";
import { useAuth } from "../lib/auth";
import { clsx } from "../lib/format";

const roleLabel: Record<string, string> = {
  driver: "Водитель",
  operator: "Оператор парковки",
  admin: "Системный администратор",
};

const navByRole: Record<string, Array<{ to: string; label: string; icon: ReactNode }>> = {
  driver: [
    { to: "/", label: "Каталог парковок", icon: <Car size={18} /> },
    { to: "/bookings", label: "Мои брони", icon: <CalendarCheck size={18} /> },
    { to: "/profile", label: "Профиль и авто", icon: <UserRound size={18} /> },
  ],
  operator: [
    { to: "/operator", label: "Панель оператора", icon: <LayoutDashboard size={18} /> },
    { to: "/", label: "Каталог парковок", icon: <Car size={18} /> },
    { to: "/profile", label: "Профиль", icon: <UserRound size={18} /> },
  ],
  admin: [
    { to: "/admin", label: "Администрирование", icon: <BarChart3 size={18} /> },
    { to: "/operator", label: "Панель оператора", icon: <LayoutDashboard size={18} /> },
    { to: "/", label: "Каталог парковок", icon: <Car size={18} /> },
    { to: "/bookings", label: "Мои брони", icon: <CalendarCheck size={18} /> },
    { to: "/profile", label: "Профиль", icon: <UserRound size={18} /> },
  ],
};

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const { user, logout } = useAuth();
  const items = user ? navByRole[user.role] : [];

  return (
    <div className="flex h-full flex-col">
      <Link to="/" onClick={onNavigate} className="flex items-center gap-3 px-6 py-6">
        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white text-lg font-black text-brand-700 shadow-lg shadow-brand-950/30">
          P
        </span>
        <span>
          <span className="block text-lg font-black tracking-tight text-white">ParkFlow</span>
          <span className="block text-[11px] font-medium uppercase tracking-[0.18em] text-brand-300">
            parking platform
          </span>
        </span>
      </Link>

      <nav className="mt-2 flex-1 space-y-1 px-3">
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            onClick={onNavigate}
            className={({ isActive }) =>
              clsx(
                "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition",
                isActive
                  ? "bg-white text-brand-800 shadow-sm"
                  : "text-brand-100/80 hover:bg-white/10 hover:text-white"
              )
            }
          >
            {item.icon}
            {item.label}
          </NavLink>
        ))}
      </nav>

      {user && (
        <div className="m-3 rounded-2xl bg-white/10 p-4">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-400/30 text-sm font-bold text-white">
              {user.full_name
                .split(" ")
                .slice(0, 2)
                .map((part) => part[0])
                .join("")}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-white">{user.full_name}</p>
              <p className="truncate text-[11px] text-brand-200">{roleLabel[user.role]}</p>
            </div>
          </div>
          <button
            onClick={logout}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-white/10 px-3 py-2 text-xs font-semibold text-white transition hover:bg-white/20"
          >
            <LogOut size={14} /> Выйти
          </button>
        </div>
      )}
    </div>
  );
}

export function Layout({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user } = useAuth();
  const location = useLocation();

  return (
    <div className="min-h-screen bg-[#f4f6fb]">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 bg-gradient-to-b from-brand-950 via-brand-900 to-brand-800 md:block">
        <SidebarContent />
      </aside>

      <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/90 px-4 backdrop-blur md:hidden">
        <Link to="/" className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 font-black text-white">
            P
          </span>
          <span className="font-black text-slate-900">ParkFlow</span>
        </Link>
        <button
          onClick={() => setMobileOpen((value) => !value)}
          className="rounded-lg border border-slate-200 p-2 text-slate-600"
          aria-label="Меню"
        >
          {mobileOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-slate-950/40" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-gradient-to-b from-brand-950 via-brand-900 to-brand-800">
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <main className="md:pl-64">
        <div key={location.pathname} className="animate-fade-up mx-auto max-w-[1400px] px-4 py-6 md:px-8 md:py-8">
          {children}
        </div>
        <footer className="mx-auto max-w-[1400px] px-4 pb-8 text-xs text-slate-400 md:px-8">
          <div className="flex flex-col justify-between gap-2 border-t border-slate-200 pt-4 md:flex-row">
            <span>ParkFlow · система управления и бронирования парковочных мест</span>
            <span className="flex items-center gap-1">
              <ShieldCheck size={13} /> Демо-стенд · данные обновляются в реальном времени
            </span>
          </div>
        </footer>
      </main>

      {user && user.role === "driver" && (
        <div className="fixed bottom-4 right-4 z-20 hidden md:block">
          <span className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-semibold text-slate-500 shadow-sm">
            {user.vehicles.length} авто в профиле
          </span>
        </div>
      )}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col justify-between gap-4 md:flex-row md:items-end">
      <div>
        <h1 className="text-2xl font-black tracking-tight text-slate-900 md:text-3xl">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
