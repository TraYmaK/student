import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { LogOut, UserRound } from "lucide-react";
import { useAuth } from "../lib/auth";

const roleLabel: Record<string, string> = {
  driver: "Водитель",
  operator: "Оператор КПП",
  admin: "Системный администратор",
};

export function BookingUI({
  title,
  backTo,
  children,
}: {
  title: string;
  backTo?: string;
  children: ReactNode;
}) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const isOperator = title.includes("оператора КПП");
  const hideHeader = [
    "Схема парковки",
    "Оплата бронирования",
    "Электронный парковочный талон",
  ].includes(title);
  const navItems = user?.role === "admin"
    ? [
        { href: "/admin", label: "Администрирование" },
        { href: "/operator", label: "КПП" },
        { href: "/", label: "Парковки" },
      ]
    : user?.role === "operator"
    ? [
        { href: "/operator", label: "КПП" },
        { href: "/", label: "Парковки" },
        { href: "/profile", label: "Профиль" },
      ]
    : user?.role === "driver"
    ? [
        { href: "/", label: "Парковки" },
        { href: "/bookings", label: "Мои брони" },
        { href: "/profile", label: "Профиль" },
      ]
    : [{ href: "/", label: "Поиск парковок" }];

  return (
    <div className="min-h-screen bg-[#f4f7fa] text-slate-900">
      {!hideHeader && <header className={`sticky top-0 z-30 min-h-[58px] text-white shadow-sm ${isOperator ? "bg-[#08785f]" : "bg-[#0d1426]"}`}>
        <div className="mx-auto flex h-full max-w-[1180px] items-center gap-4 px-4">
          {backTo ? (
            <Link
              to={backTo}
              className="shrink-0 text-xs font-medium text-slate-300 transition hover:text-white"
            >
              ← Назад
            </Link>
          ) : null}
          <Link to="/" className="flex shrink-0 items-center gap-2.5">
            <span className={`flex h-8 w-8 items-center justify-center rounded-md text-[10px] font-black text-white ${isOperator ? "bg-white/15" : "bg-[#2360e8]"}`}>
              {isOperator ? "КПП" : "P"}
            </span>
            <span className="text-sm font-bold tracking-tight">{isOperator ? "АРМ оператора КПП" : "SmartParking"}</span>
          </Link>
          <span className="hidden h-6 w-px bg-white/15 sm:block" />
          <span className="min-w-0 flex-1 truncate text-xs text-slate-300 sm:text-sm">
            {isOperator ? "Система управления парковочными местами" : title}
          </span>
          <nav className="hidden shrink-0 items-center gap-3 xl:flex">
            {navItems.map((item) => (
              <Link
                key={item.href}
                to={item.href}
                className="text-[11px] font-medium text-white/75 hover:text-white"
              >
                {item.label}
              </Link>
            ))}
          </nav>
          {user ? (
            <div className="flex shrink-0 items-center gap-2 text-xs">
              <UserRound size={14} className="hidden text-slate-400 sm:block" />
              <span className="hidden text-slate-300 sm:inline">
                {roleLabel[user.role]}: <b className="text-white">{user.full_name}</b>
              </span>
              <button
                onClick={logout}
                title="Выйти"
                aria-label="Выйти"
                className="rounded px-2 py-1 text-rose-300 transition hover:bg-white/10 hover:text-rose-200"
              >
                <span className="hidden sm:inline">Выйти</span>
                <LogOut size={15} className="sm:hidden" />
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              state={{ from: `${location.pathname}${location.search}` }}
              className="shrink-0 rounded px-2 py-1 text-xs font-semibold text-rose-300 transition hover:bg-white/10"
            >
              Войти
            </Link>
          )}
        </div>
      </header>}

      <main className="mx-auto max-w-[1180px] px-4 py-6 md:py-7">
        {children}
      </main>

    </div>
  );
}

export function OperatorUI({ children }: { children: ReactNode }) {
  return <div className="operator-ui-root">{children}</div>;
}

/** UI-side factory counterpart of the AppInjector in the class diagram. */
export class AppInjector {
  configure() {
    return this;
  }

  getBookingUI() {
    return BookingUI;
  }

  getOperatorUI() {
    return OperatorUI;
  }
}
