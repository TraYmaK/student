import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, Car, KeyRound, Mail, Phone, UserRound } from "lucide-react";
import { useAuth } from "../lib/auth";
import { homeForRole } from "../components/ProtectedRoute";
import { Alert, Button, Field, Input, Spinner } from "../components/ui";

const demoAccounts = [
  { role: "Водитель", email: "driver@parkflow.by", password: "driver123" },
  { role: "Оператор", email: "operator@parkflow.by", password: "operator123" },
  { role: "Администратор", email: "admin@parkflow.by", password: "admin123" },
];

export function UI_Authorization() {
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const [mode, setMode] = useState<"login" | "register">("login");
  const rememberedEmail = localStorage.getItem("parkflow_remember_email");
  const [form, setForm] = useState({
    email: rememberedEmail || "driver@parkflow.by",
    password: rememberedEmail ? "" : "driver123",
    full_name: "",
    phone: "",
  });
  const [remember, setRemember] = useState(
    () => localStorage.getItem("parkflow_remember") === "1"
  );
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) {
    return <Navigate to={user.role === "driver" && from ? from : homeForRole(user.role)} replace />;
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const logged =
        mode === "login"
          ? await login(form.email, form.password)
          : await register({
              email: form.email,
              password: form.password,
              full_name: form.full_name,
              phone: form.phone || undefined,
            });
      if (remember) {
        localStorage.setItem("parkflow_remember", "1");
        localStorage.setItem("parkflow_remember_email", form.email);
      } else {
        localStorage.removeItem("parkflow_remember");
        localStorage.removeItem("parkflow_remember_email");
      }
      navigate(logged.role === "driver" && from ? from : homeForRole(logged.role), { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось выполнить вход");
    } finally {
      setBusy(false);
    }
  };

  const fillDemo = (email: string, password: string) => {
    setMode("login");
    setForm((value) => ({ ...value, email, password }));
    setError("");
  };

  return (
    <div className="login-screen">
      <div className="login-frame">
        <section className="login-brand-panel">
          <div className="login-brand">
            <span className="login-logo">P</span>
            <span className="font-bold">SmartParking</span>
          </div>
          <div className="login-pitch">
            <h1>Бронируйте места на парковках за пару кликов</h1>
            <p>
              Бесконтактный заезд по распознаванию госномера, гарантия свободного
              слота и прозрачные тарифы.
            </p>
          </div>
          <p className="login-copyright">
            © 2026 Единая платформа парковочных пространств
          </p>
        </section>

        <section className="login-form-panel">
          <div className="login-form-wrap">
            <h2>{mode === "login" ? "Вход в систему" : "Создание аккаунта"}</h2>
            <p className="login-subtitle">
              {mode === "login"
                ? "Войдите как водитель или сотрудник парковки"
                : "Зарегистрируйтесь как водитель"}
            </p>

            {error && (
              <div className="mb-3">
                <Alert tone="error" onClose={() => setError("")}>{error}</Alert>
              </div>
            )}

            <form onSubmit={submit} className="login-fields">
              {mode === "register" && (
                <Field label="ФИО">
                  <div className="relative">
                    <UserRound size={15} className="pointer-events-none absolute left-3 top-3 text-slate-400" />
                    <Input
                      className="login-input pl-9"
                      placeholder="Иван Петров"
                      value={form.full_name}
                      onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                      required
                    />
                  </div>
                </Field>
              )}
              <Field label="Номер телефона или Email">
                <div className="relative">
                  <Mail size={15} className="pointer-events-none absolute left-3 top-3 text-slate-400" />
                  <Input
                    className="login-input pl-9"
                    type="email"
                    placeholder="driver@parkflow.by"
                    value={form.email}
                    onChange={(event) => setForm({ ...form, email: event.target.value })}
                    required
                  />
                </div>
              </Field>
              <Field label="Пароль">
                <div className="relative">
                  <KeyRound size={15} className="pointer-events-none absolute left-3 top-3 text-slate-400" />
                  <Input
                    className="login-input pl-9"
                    type="password"
                    placeholder="Введите пароль"
                    value={form.password}
                    onChange={(event) => setForm({ ...form, password: event.target.value })}
                    required
                  />
                </div>
              </Field>
              {mode === "register" && (
                <Field label="Телефон">
                  <div className="relative">
                    <Phone size={15} className="pointer-events-none absolute left-3 top-3 text-slate-400" />
                    <Input
                      className="login-input pl-9"
                      placeholder="+375 (29) 000-00-00"
                      value={form.phone}
                      onChange={(event) => setForm({ ...form, phone: event.target.value })}
                    />
                  </div>
                </Field>
              )}
              <div className="flex items-center justify-between text-[11px] text-slate-500">
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    className="accent-blue-600"
                    checked={remember}
                    onChange={(event) => setRemember(event.target.checked)}
                  />{" "}
                  Запомнить меня
                </label>
                <button type="button" className="text-blue-600 hover:underline" onClick={() => setError("Для демо сброс пароля выполняет администратор.")}>
                  Забыли пароль?
                </button>
              </div>
              <Button type="submit" className="login-submit w-full" disabled={busy}>
                {busy ? <Spinner /> : null}
                {mode === "login" ? "Войти в личный кабинет" : "Создать новый аккаунт"}
                {!busy && <ArrowRight size={16} />}
              </Button>
              <button
                type="button"
                className="login-register-button"
                onClick={() => {
                  setMode(mode === "login" ? "register" : "login");
                  setError("");
                }}
              >
                {mode === "login" ? "Создать новый аккаунт" : "Уже есть аккаунт? Войти"}
              </button>
            </form>

            <details className="login-demo">
              <summary>Демо-аккаунты для проверки ролей</summary>
              <div className="mt-2 grid gap-1.5">
                {demoAccounts.map((account) => (
                  <button
                    key={account.email}
                    onClick={() => fillDemo(account.email, account.password)}
                    className="flex justify-between gap-2 rounded border border-slate-200 px-2.5 py-1.5 text-left text-[11px] hover:border-blue-300"
                  >
                    <span>{account.role}</span>
                    <span className="font-mono text-slate-500">{account.email} / {account.password}</span>
                  </button>
                ))}
              </div>
            </details>
          </div>
        </section>
      </div>
      <p className="mt-3 text-center text-[11px] text-slate-400 lg:hidden">
        <Car className="mr-1 inline" size={13} /> Система управления парковочными местами
      </p>
    </div>
  );
}

export default UI_Authorization;
