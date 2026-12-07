import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import {
  BarChart3,
  Building2,
  CalendarDays,
  Car,
  CircleDollarSign,
  CreditCard,
  Gauge,
  Plus,
  RefreshCw,
  Settings2,
  ShieldCheck,
  Users,
  Wallet,
} from "lucide-react";
import { PageHeader } from "../components/Layout";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Input,
  Modal,
  Select,
  Spinner,
  StatCard,
} from "../components/ui";
import { api } from "../lib/api";
import {
  clsx,
  fmtDateTime,
  fmtMoney,
  fmtNumber,
  paymentTypeLabel,
} from "../lib/format";
import type {
  Analytics,
  CorporateContract,
  LotMap,
  ParkingLot,
  Payment,
  PricingStrategy,
  SpotType,
  Tariff,
  UserAdmin,
} from "../types";

type Tab = "overview" | "tariffs" | "users" | "contracts" | "transactions" | "lots";

const tabs: Array<{ id: Tab; label: string; icon: ReactNode }> = [
  { id: "overview", label: "Обзор", icon: <BarChart3 size={16} /> },
  { id: "tariffs", label: "Тарифы", icon: <Settings2 size={16} /> },
  { id: "users", label: "Пользователи", icon: <Users size={16} /> },
  { id: "contracts", label: "Контракты", icon: <Building2 size={16} /> },
  { id: "transactions", label: "Транзакции", icon: <CreditCard size={16} /> },
  { id: "lots", label: "Парковки", icon: <Car size={16} /> },
];

export function UI_Administration() {
  const [tab, setTab] = useState<Tab>("overview");
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [transactions, setTransactions] = useState<Payment[]>([]);
  const [users, setUsers] = useState<UserAdmin[]>([]);
  const [contracts, setContracts] = useState<CorporateContract[]>([]);
  const [lots, setLots] = useState<ParkingLot[]>([]);
  const [maps, setMaps] = useState<Record<number, LotMap>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const [tariffEdit, setTariffEdit] = useState<{ lot: ParkingLot; tariff: Tariff } | null>(null);
  const [tariffForm, setTariffForm] = useState({ base: 0, overtime: 0, min: 30, ev: 0.45 });
  const [staffModal, setStaffModal] = useState(false);
  const [staffForm, setStaffForm] = useState({
    email: "",
    password: "",
    full_name: "",
    role: "operator" as "operator" | "admin",
  });
  const [contractModal, setContractModal] = useState(false);
  const [contractForm, setContractForm] = useState({
    organization: "",
    contact_email: "",
    quota: 10,
    allowed_plates: "",
    valid_to: "",
    monthly_fee: 0,
  });
  const [lotModal, setLotModal] = useState(false);
  const [lotForm, setLotForm] = useState({
    name: "",
    address: "",
    floors: 1,
    base_hourly_rate: 3,
    overtime_hourly_rate: 6,
    pricing_strategy: "base" as PricingStrategy,
  });
  const [zoneModal, setZoneModal] = useState<ParkingLot | null>(null);
  const [zoneForm, setZoneForm] = useState({ name: "", floor: 1 });
  const [spotModal, setSpotModal] = useState<{ lot: ParkingLot; zoneId: number } | null>(null);
  const [spotForm, setSpotForm] = useState({
    code: "",
    spot_type: "standard" as SpotType,
    price_multiplier: 1,
    has_charger: false,
    charger_power_kw: 22,
  });

  const loadAll = useCallback(async () => {
    try {
      const [analyticsData, transactionsData, usersData, contractsData, lotsData] = await Promise.all([
        api.get<Analytics>("/api/admin/analytics"),
        api.get<Payment[]>("/api/admin/transactions?limit=100"),
        api.get<UserAdmin[]>("/api/admin/users"),
        api.get<CorporateContract[]>("/api/admin/contracts"),
        api.get<ParkingLot[]>("/api/parking/lots"),
      ]);
      setAnalytics(analyticsData);
      setTransactions(transactionsData);
      setUsers(usersData);
      setContracts(contractsData);
      setLots(lotsData);
      const mapEntries = await Promise.all(
        lotsData.map(async (lot) => {
          const map = await api.get<LotMap>(`/api/parking/lots/${lot.id}/map`);
          return [lot.id, map] as const;
        })
      );
      setMaps(Object.fromEntries(mapEntries));
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить данные администратора");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const zones = useMemo(
    () => Object.values(maps).flatMap((map) => map.zones.map((zone) => ({ ...zone, lot: map.lot }))),
    [maps]
  );

  const openTariff = (lot: ParkingLot) => {
    if (!lot.tariff) return;
    setTariffEdit({ lot, tariff: lot.tariff });
    const round2 = (value: number) => Math.round(value * 100) / 100;
    setTariffForm({
      base: round2(lot.tariff.base_hourly_rate),
      overtime: round2(lot.tariff.overtime_hourly_rate),
      min: lot.tariff.min_billing_minutes,
      ev: round2(lot.tariff.ev_kwh_rate),
    });
  };

  const saveTariff = async () => {
    if (!tariffEdit) return;
    setBusy(true);
    setError("");
    try {
      await api.put(`/api/admin/tariffs/${tariffEdit.tariff.id}`, {
        base_hourly_rate: Number(tariffForm.base),
        overtime_hourly_rate: Number(tariffForm.overtime),
        min_billing_minutes: Number(tariffForm.min),
        ev_kwh_rate: Number(tariffForm.ev),
      });
      setNotice(`Тариф парковки «${tariffEdit.lot.name}» обновлён.`);
      setTariffEdit(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось обновить тариф");
    } finally {
      setBusy(false);
    }
  };

  const createStaff = async () => {
    setBusy(true);
    setError("");
    try {
      await api.post("/api/admin/users", staffForm);
      setNotice("Учётная запись сотрудника создана.");
      setStaffModal(false);
      setStaffForm({ email: "", password: "", full_name: "", role: "operator" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать пользователя");
    } finally {
      setBusy(false);
    }
  };

  const toggleUser = async (user: UserAdmin) => {
    setBusy(true);
    try {
      await api.patch(`/api/admin/users/${user.id}/active?is_active=${!user.is_active}`);
      setNotice(`Пользователь ${user.email} ${user.is_active ? "заблокирован" : "разблокирован"}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось изменить статус");
    } finally {
      setBusy(false);
    }
  };

  const createContract = async () => {
    setBusy(true);
    setError("");
    try {
      await api.post("/api/admin/contracts", {
        organization: contractForm.organization,
        contact_email: contractForm.contact_email || undefined,
        quota: Number(contractForm.quota),
        allowed_plates: contractForm.allowed_plates
          .split(",")
          .map((plate) => plate.trim())
          .filter(Boolean),
        valid_to: new Date(contractForm.valid_to).toISOString(),
        monthly_fee: Number(contractForm.monthly_fee),
      });
      setNotice("Корпоративный контракт создан.");
      setContractModal(false);
      setContractForm({
        organization: "",
        contact_email: "",
        quota: 10,
        allowed_plates: "",
        valid_to: "",
        monthly_fee: 0,
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать контракт");
    } finally {
      setBusy(false);
    }
  };

  const setContractStatus = async (contract: CorporateContract, status: string) => {
    setBusy(true);
    try {
      await api.patch(`/api/admin/contracts/${contract.id}/status?status_value=${status}`);
      setNotice(`Статус контракта «${contract.organization}» изменён.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось изменить статус контракта");
    } finally {
      setBusy(false);
    }
  };

  const refundPayment = async (payment: Payment) => {
    if (!window.confirm(`Оформить возврат по транзакции #${payment.id} на ${fmtMoney(payment.amount)}?`)) return;
    setBusy(true);
    setError("");
    try {
      await api.post(`/api/admin/transactions/${payment.id}/refund`);
      setNotice(`Возврат по транзакции #${payment.id} зарегистрирован.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось выполнить возврат");
    } finally {
      setBusy(false);
    }
  };

  const createLot = async () => {
    setBusy(true);
    setError("");
    try {
      await api.post("/api/admin/lots", {
        ...lotForm,
        floors: Number(lotForm.floors),
        base_hourly_rate: Number(lotForm.base_hourly_rate),
        overtime_hourly_rate: Number(lotForm.overtime_hourly_rate),
      });
      setNotice("Парковка создана. Добавьте зоны и места.");
      setLotModal(false);
      setLotForm({
        name: "",
        address: "",
        floors: 1,
        base_hourly_rate: 3,
        overtime_hourly_rate: 6,
        pricing_strategy: "base",
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать парковку");
    } finally {
      setBusy(false);
    }
  };

  const createZone = async () => {
    if (!zoneModal) return;
    setBusy(true);
    try {
      await api.post(`/api/admin/lots/${zoneModal.id}/zones`, {
        name: zoneForm.name,
        floor: Number(zoneForm.floor),
      });
      setNotice(`Зона «${zoneForm.name}» добавлена.`);
      setZoneModal(null);
      setZoneForm({ name: "", floor: 1 });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать зону");
    } finally {
      setBusy(false);
    }
  };

  const createSpot = async () => {
    if (!spotModal) return;
    setBusy(true);
    try {
      await api.post(`/api/admin/zones/${spotModal.zoneId}/spots`, {
        code: spotForm.code,
        spot_type: spotForm.spot_type,
        price_multiplier: Number(spotForm.price_multiplier),
        has_charger: spotForm.has_charger,
        charger_power_kw: spotForm.has_charger ? Number(spotForm.charger_power_kw) : undefined,
      });
      setNotice(`Место ${spotForm.code} добавлено.`);
      setSpotModal(null);
      setSpotForm({
        code: "",
        spot_type: "standard",
        price_multiplier: 1,
        has_charger: false,
        charger_power_kw: 22,
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать место");
    } finally {
      setBusy(false);
    }
  };

  const maxDailyRevenue = Math.max(1, ...(analytics?.daily.map((item) => item.revenue) ?? [0]));

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-brand-600">
        <Spinner className="h-8 w-8" />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Администрирование системы"
        subtitle="Аналитика загрузки и доходности, тарифы, пользователи, корпоративные абонементы и парковочная инфраструктура."
        actions={
          <Button variant="secondary" onClick={loadAll}>
            <RefreshCw size={17} /> Обновить
          </Button>
        }
      />

      {error && (
        <div className="mb-4">
          <Alert tone="error" onClose={() => setError("")}>
            {error}
          </Alert>
        </div>
      )}
      {notice && (
        <div className="mb-4">
          <Alert tone="success" onClose={() => setNotice("")}>
            {notice}
          </Alert>
        </div>
      )}

      <div className="mb-5 flex gap-2 overflow-x-auto pb-1">
        {tabs.map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={clsx(
              "flex shrink-0 items-center gap-2 rounded-xl border px-4 py-2 text-sm font-semibold transition",
              tab === item.id
                ? "border-brand-600 bg-brand-600 text-white shadow-sm"
                : "border-slate-200 bg-white text-slate-600 hover:border-brand-300"
            )}
          >
            {item.icon} {item.label}
          </button>
        ))}
      </div>

      {tab === "overview" && analytics && (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Выручка за период"
              value={fmtMoney(analytics.total_revenue, analytics.currency)}
              hint={`${fmtDateTime(analytics.from_time)} — ${fmtDateTime(analytics.to_time)}`}
              icon={<Wallet size={20} />}
              tone="green"
            />
            <StatCard
              label="Бронирований"
              value={fmtNumber(analytics.total_bookings)}
              hint="Создано за период"
              icon={<CalendarDays size={20} />}
              tone="blue"
            />
            <StatCard
              label="Активные сессии"
              value={fmtNumber(analytics.active_sessions)}
              hint="Автомобилей на парковках"
              icon={<Car size={20} />}
              tone="amber"
            />
            <StatCard
              label="Средняя загрузка"
              value={`${Math.round(analytics.average_occupancy * 100)}%`}
              hint="По всем комплексам"
              icon={<Gauge size={20} />}
              tone="slate"
            />
          </div>

          <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <Card className="p-5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-slate-800">Выручка по дням</h3>
                <Badge tone="blue">{fmtMoney(analytics.total_revenue, analytics.currency)}</Badge>
              </div>
              <div className="mt-6 flex h-56 items-end gap-2">
                {analytics.daily.map((day) => (
                  <div key={day.date} className="flex flex-1 flex-col items-center justify-end gap-2">
                    <span className="text-[10px] font-semibold text-slate-500">
                      {day.revenue ? fmtNumber(day.revenue, 0) : ""}
                    </span>
                    <div
                      className="w-full rounded-t-lg bg-gradient-to-t from-brand-700 to-brand-400 transition-all hover:from-brand-800"
                      style={{ height: `${Math.max(4, (day.revenue / maxDailyRevenue) * 180)}px` }}
                      title={`${day.date}: ${fmtMoney(day.revenue)}`}
                    />
                    <span className="text-[10px] text-slate-400">{day.date.slice(5)}</span>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="p-5">
              <h3 className="text-sm font-bold text-slate-800">Доходность по парковкам</h3>
              <div className="mt-4 space-y-3">
                {analytics.by_lot.map((lot) => (
                  <div key={lot.lot_id} className="rounded-xl border border-slate-100 p-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-800">{lot.lot_name}</p>
                        <p className="text-xs text-slate-400">
                          {lot.bookings} броней · загрузка {Math.round(lot.occupancy * 100)}%
                        </p>
                      </div>
                      <p className="text-sm font-black text-slate-900">
                        {fmtMoney(lot.revenue, analytics.currency)}
                      </p>
                    </div>
                    <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-brand-500"
                        style={{
                          width: `${
                            analytics.total_revenue
                              ? Math.max(2, (Math.max(0, lot.revenue) / analytics.total_revenue) * 100)
                              : 0
                          }%`,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}

      {tab === "tariffs" && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {lots.map((lot) => (
            <Card key={lot.id} className="p-5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-bold text-slate-900">{lot.name}</p>
                  <p className="text-xs text-slate-400">{lot.address}</p>
                </div>
                <Badge tone={lot.pricing_strategy === "dynamic" ? "amber" : "blue"}>
                  {lot.pricing_strategy === "dynamic" ? "динамический" : "базовый"}
                </Badge>
              </div>
              {lot.tariff ? (
                <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                  <Metric label="Час" value={fmtMoney(lot.tariff.base_hourly_rate, lot.tariff.currency)} />
                  <Metric label="Овертайм" value={fmtMoney(lot.tariff.overtime_hourly_rate, lot.tariff.currency)} />
                  <Metric label="Мин. биллинг" value={`${lot.tariff.min_billing_minutes} мин`} />
                  <Metric label="EV, кВт·ч" value={fmtMoney(lot.tariff.ev_kwh_rate, lot.tariff.currency)} />
                  <div className="col-span-2 mt-1 rounded-lg bg-slate-50 p-2 text-[11px] text-slate-500">
                    Динамика: порог {Math.round(lot.tariff.dynamic_occupancy_threshold * 100)}% · ×
                    {lot.tariff.dynamic_occupancy_multiplier} · час пик ×{lot.tariff.dynamic_peak_multiplier}
                  </div>
                </div>
              ) : (
                <p className="mt-3 text-xs text-slate-400">Тариф не настроен</p>
              )}
              <Button size="sm" variant="secondary" className="mt-4 w-full" onClick={() => openTariff(lot)}>
                <Settings2 size={15} /> Изменить тариф
              </Button>
            </Card>
          ))}
        </div>
      )}

      {tab === "users" && (
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
            <div>
              <h3 className="text-sm font-bold text-slate-800">Учётные записи</h3>
              <p className="text-xs text-slate-400">Водители, операторы и администраторы</p>
            </div>
            <Button size="sm" onClick={() => setStaffModal(true)}>
              <Plus size={15} /> Сотрудник
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-sm">
              <thead className="bg-slate-50 text-left text-[11px] uppercase tracking-wide text-slate-400">
                <tr>
                  <th className="px-5 py-3">Пользователь</th>
                  <th className="px-5 py-3">Роль</th>
                  <th className="px-5 py-3">Авто</th>
                  <th className="px-5 py-3">Брони</th>
                  <th className="px-5 py-3">Статус</th>
                  <th className="px-5 py-3 text-right">Действие</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((user) => (
                  <tr key={user.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3">
                      <p className="font-semibold text-slate-900">{user.full_name}</p>
                      <p className="text-xs text-slate-400">{user.email}</p>
                    </td>
                    <td className="px-5 py-3">
                      <Badge tone={user.role === "admin" ? "blue" : user.role === "operator" ? "amber" : "slate"}>
                        {user.role === "admin" ? "администратор" : user.role === "operator" ? "оператор" : "водитель"}
                      </Badge>
                    </td>
                    <td className="px-5 py-3 text-slate-600">{user.vehicles_count}</td>
                    <td className="px-5 py-3 text-slate-600">{user.bookings_count}</td>
                    <td className="px-5 py-3">
                      <Badge tone={user.is_active ? "green" : "rose"}>
                        {user.is_active ? "активен" : "заблокирован"}
                      </Badge>
                    </td>
                    <td className="px-5 py-3 text-right">
                      <Button
                        size="sm"
                        variant="ghost"
                        className={user.is_active ? "text-rose-600" : "text-emerald-700"}
                        onClick={() => toggleUser(user)}
                        disabled={busy}
                      >
                        {user.is_active ? "Заблокировать" : "Разблокировать"}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === "contracts" && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <Button onClick={() => setContractModal(true)}>
              <Plus size={16} /> Новый контракт
            </Button>
          </div>
          {contracts.length === 0 ? (
            <EmptyState title="Контрактов нет" description="Создайте корпоративный контракт с квотой мест." />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {contracts.map((contract) => (
                <Card key={contract.id} className="p-5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-base font-bold text-slate-900">{contract.organization}</p>
                      <p className="text-xs text-slate-400">{contract.contact_email || "без email"}</p>
                    </div>
                    <Badge tone={contract.status === "active" ? "green" : contract.status === "suspended" ? "amber" : "slate"}>
                      {contract.status === "active" ? "активен" : contract.status === "suspended" ? "приостановлен" : "истёк"}
                    </Badge>
                  </div>
                  <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                    <Metric label="Квота" value={`${contract.quota} мест`} />
                    <Metric label="Абонемент" value={fmtMoney(contract.monthly_fee)} />
                    <Metric label="Действует до" value={fmtDateTime(contract.valid_to)} />
                    <Metric label="Автомобилей" value={String(contract.allowed_plates.length)} />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1">
                    {contract.allowed_plates.map((plate) => (
                      <span key={plate} className="rounded-md bg-slate-100 px-2 py-1 font-mono text-[11px] font-semibold text-slate-600">
                        {plate}
                      </span>
                    ))}
                  </div>
                  <div className="mt-4 flex gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setContractStatus(contract, contract.status === "active" ? "suspended" : "active")}
                      disabled={busy}
                    >
                      {contract.status === "active" ? "Приостановить" : "Активировать"}
                    </Button>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "transactions" && (
        <Card className="overflow-hidden">
          <div className="border-b border-slate-100 px-5 py-4">
            <h3 className="text-sm font-bold text-slate-800">Финансовые транзакции</h3>
            <p className="text-xs text-slate-400">Оплаты, возвраты, овертайм и зарядные сессии</p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-sm">
              <thead className="bg-slate-50 text-left text-[11px] uppercase tracking-wide text-slate-400">
                <tr>
                  <th className="px-5 py-3">ID</th>
                  <th className="px-5 py-3">Дата</th>
                  <th className="px-5 py-3">Тип</th>
                  <th className="px-5 py-3">Описание</th>
                  <th className="px-5 py-3">Провайдер</th>
                  <th className="px-5 py-3 text-right">Сумма</th>
                  <th className="px-5 py-3 text-right">Спор / возврат</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {transactions.map((payment) => (
                  <tr key={payment.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-mono text-xs text-slate-400">#{payment.id}</td>
                    <td className="px-5 py-3 text-slate-500">{fmtDateTime(payment.created_at)}</td>
                    <td className="px-5 py-3">
                      <Badge tone={payment.amount < 0 ? "rose" : payment.payment_type === "refund" ? "amber" : "green"}>
                        {paymentTypeLabel[payment.payment_type]}
                      </Badge>
                    </td>
                    <td className="px-5 py-3 text-slate-600">{payment.description || "—"}</td>
                    <td className="px-5 py-3 font-mono text-xs text-slate-400">{payment.provider_ref || "—"}</td>
                    <td className={clsx("px-5 py-3 text-right font-bold", payment.amount < 0 ? "text-rose-600" : "text-slate-900")}>
                      {fmtMoney(payment.amount)}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {payment.payment_type === "charge" && payment.amount > 0 && payment.status === "succeeded" ? (
                        <Button size="sm" variant="secondary" disabled={busy} onClick={() => refundPayment(payment)}>
                          Оформить возврат
                        </Button>
                      ) : payment.status === "refunded" ? (
                        <Badge tone="amber">Возвращено</Badge>
                      ) : <span className="text-xs text-slate-400">—</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === "lots" && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <Button onClick={() => setLotModal(true)}>
              <Plus size={16} /> Новая парковка
            </Button>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            {lots.map((lot) => (
              <Card key={lot.id} className="p-5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-base font-bold text-slate-900">{lot.name}</p>
                    <p className="text-xs text-slate-400">{lot.address}</p>
                  </div>
                  <Badge tone={lot.pricing_strategy === "dynamic" ? "amber" : "blue"}>
                    {lot.pricing_strategy === "dynamic" ? "динамика" : "базовый"}
                  </Badge>
                </div>
                <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
                  <Metric label="Мест" value={String(lot.total_spots)} />
                  <Metric label="Свободно" value={String(lot.free_spots)} />
                  <Metric label="Уровней" value={String(lot.floors)} />
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setZoneModal(lot)}>
                    <Plus size={14} /> Зона
                  </Button>
                  <Select
                    className="h-9 w-auto min-w-[190px] text-xs"
                    defaultValue=""
                    onChange={(event) => {
                      if (event.target.value) setSpotModal({ lot, zoneId: Number(event.target.value) });
                      event.target.value = "";
                    }}
                  >
                    <option value="">+ Место в зоне…</option>
                    {maps[lot.id]?.zones.map((zone) => (
                      <option key={zone.id} value={zone.id}>
                        {zone.name} (уровень {zone.floor})
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="mt-3 flex flex-wrap gap-1">
                  {maps[lot.id]?.zones.map((zone) => (
                    <span key={zone.id} className="rounded-md bg-slate-100 px-2 py-1 text-[11px] font-semibold text-slate-600">
                      {zone.name}: {zone.spots.length}
                    </span>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}

      <Modal open={Boolean(tariffEdit)} title="Настройка тарифа" onClose={() => setTariffEdit(null)}>
        <div className="space-y-4">
          <p className="text-sm text-slate-500">{tariffEdit?.lot.name}</p>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Базовая ставка, BYN/час">
              <Input
                type="number"
                step="0.1"
                value={tariffForm.base}
                onChange={(event) => setTariffForm({ ...tariffForm, base: Number(event.target.value) })}
              />
            </Field>
            <Field label="Овертайм, BYN/час">
              <Input
                type="number"
                step="0.1"
                value={tariffForm.overtime}
                onChange={(event) => setTariffForm({ ...tariffForm, overtime: Number(event.target.value) })}
              />
            </Field>
            <Field label="Мин. биллинг, мин">
              <Input
                type="number"
                value={tariffForm.min}
                onChange={(event) => setTariffForm({ ...tariffForm, min: Number(event.target.value) })}
              />
            </Field>
            <Field label="Зарядка, BYN/кВт·ч">
              <Input
                type="number"
                step="0.01"
                value={tariffForm.ev}
                onChange={(event) => setTariffForm({ ...tariffForm, ev: Number(event.target.value) })}
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setTariffEdit(null)}>
              Отмена
            </Button>
            <Button onClick={saveTariff} disabled={busy}>
              {busy ? <Spinner /> : <Settings2 size={16} />} Сохранить
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={staffModal} title="Создать учётную запись сотрудника" onClose={() => setStaffModal(false)}>
        <div className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="ФИО">
              <Input
                value={staffForm.full_name}
                onChange={(event) => setStaffForm({ ...staffForm, full_name: event.target.value })}
              />
            </Field>
            <Field label="Роль">
              <Select
                value={staffForm.role}
                onChange={(event) =>
                  setStaffForm({ ...staffForm, role: event.target.value as "operator" | "admin" })
                }
              >
                <option value="operator">Оператор</option>
                <option value="admin">Администратор</option>
              </Select>
            </Field>
            <Field label="Email">
              <Input
                type="email"
                value={staffForm.email}
                onChange={(event) => setStaffForm({ ...staffForm, email: event.target.value })}
              />
            </Field>
            <Field label="Пароль">
              <Input
                type="password"
                value={staffForm.password}
                onChange={(event) => setStaffForm({ ...staffForm, password: event.target.value })}
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setStaffModal(false)}>
              Отмена
            </Button>
            <Button onClick={createStaff} disabled={busy || !staffForm.email || !staffForm.full_name || !staffForm.password}>
              {busy ? <Spinner /> : <Plus size={16} />} Создать
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={contractModal} title="Новый корпоративный контракт" onClose={() => setContractModal(false)}>
        <div className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Организация">
              <Input
                value={contractForm.organization}
                onChange={(event) => setContractForm({ ...contractForm, organization: event.target.value })}
              />
            </Field>
            <Field label="Email">
              <Input
                type="email"
                value={contractForm.contact_email}
                onChange={(event) => setContractForm({ ...contractForm, contact_email: event.target.value })}
              />
            </Field>
            <Field label="Квота мест">
              <Input
                type="number"
                value={contractForm.quota}
                onChange={(event) => setContractForm({ ...contractForm, quota: Number(event.target.value) })}
              />
            </Field>
            <Field label="Абонемент, BYN/мес">
              <Input
                type="number"
                value={contractForm.monthly_fee}
                onChange={(event) => setContractForm({ ...contractForm, monthly_fee: Number(event.target.value) })}
              />
            </Field>
            <Field label="Действует до">
              <Input
                type="date"
                value={contractForm.valid_to}
                onChange={(event) => setContractForm({ ...contractForm, valid_to: event.target.value })}
              />
            </Field>
            <Field label="Госномера через запятую" className="md:col-span-2">
              <Input
                placeholder="7777AI-7, 1234TT-7"
                value={contractForm.allowed_plates}
                onChange={(event) => setContractForm({ ...contractForm, allowed_plates: event.target.value })}
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setContractModal(false)}>
              Отмена
            </Button>
            <Button onClick={createContract} disabled={busy || !contractForm.organization || !contractForm.valid_to}>
              {busy ? <Spinner /> : <Building2 size={16} />} Создать
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={lotModal} title="Новая парковка" onClose={() => setLotModal(false)}>
        <div className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Название">
              <Input
                value={lotForm.name}
                onChange={(event) => setLotForm({ ...lotForm, name: event.target.value })}
              />
            </Field>
            <Field label="Адрес">
              <Input
                value={lotForm.address}
                onChange={(event) => setLotForm({ ...lotForm, address: event.target.value })}
              />
            </Field>
            <Field label="Уровней">
              <Input
                type="number"
                value={lotForm.floors}
                onChange={(event) => setLotForm({ ...lotForm, floors: Number(event.target.value) })}
              />
            </Field>
            <Field label="Стратегия тарифа">
              <Select
                value={lotForm.pricing_strategy}
                onChange={(event) =>
                  setLotForm({ ...lotForm, pricing_strategy: event.target.value as PricingStrategy })
                }
              >
                <option value="base">Базовая</option>
                <option value="dynamic">Динамическая</option>
              </Select>
            </Field>
            <Field label="Ставка, BYN/час">
              <Input
                type="number"
                step="0.1"
                value={lotForm.base_hourly_rate}
                onChange={(event) =>
                  setLotForm({ ...lotForm, base_hourly_rate: Number(event.target.value) })
                }
              />
            </Field>
            <Field label="Овертайм, BYN/час">
              <Input
                type="number"
                step="0.1"
                value={lotForm.overtime_hourly_rate}
                onChange={(event) =>
                  setLotForm({ ...lotForm, overtime_hourly_rate: Number(event.target.value) })
                }
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setLotModal(false)}>
              Отмена
            </Button>
            <Button onClick={createLot} disabled={busy || !lotForm.name || !lotForm.address}>
              {busy ? <Spinner /> : <Plus size={16} />} Создать
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={Boolean(zoneModal)} title="Новая зона" onClose={() => setZoneModal(null)}>
        <div className="space-y-4">
          <p className="text-sm text-slate-500">{zoneModal?.name}</p>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Название зоны">
              <Input
                placeholder="Зона C"
                value={zoneForm.name}
                onChange={(event) => setZoneForm({ ...zoneForm, name: event.target.value })}
              />
            </Field>
            <Field label="Уровень">
              <Input
                type="number"
                value={zoneForm.floor}
                onChange={(event) => setZoneForm({ ...zoneForm, floor: Number(event.target.value) })}
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setZoneModal(null)}>
              Отмена
            </Button>
            <Button onClick={createZone} disabled={busy || !zoneForm.name}>
              {busy ? <Spinner /> : <Plus size={16} />} Добавить
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={Boolean(spotModal)} title="Новое парковочное место" onClose={() => setSpotModal(null)}>
        <div className="space-y-4">
          <p className="text-sm text-slate-500">{spotModal?.lot.name}</p>
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Код места">
              <Input
                placeholder="C-01"
                value={spotForm.code}
                onChange={(event) => setSpotForm({ ...spotForm, code: event.target.value })}
              />
            </Field>
            <Field label="Тип">
              <Select
                value={spotForm.spot_type}
                onChange={(event) => {
                  const type = event.target.value as SpotType;
                  setSpotForm({
                    ...spotForm,
                    spot_type: type,
                    has_charger: type === "ev",
                  });
                }}
              >
                <option value="standard">Стандартное</option>
                <option value="disabled">Для маломобильных</option>
                <option value="ev">С электрозарядкой</option>
              </Select>
            </Field>
            <Field label="Коэффициент цены">
              <Input
                type="number"
                step="0.1"
                value={spotForm.price_multiplier}
                onChange={(event) =>
                  setSpotForm({ ...spotForm, price_multiplier: Number(event.target.value) })
                }
              />
            </Field>
            <Field label="Мощность зарядки, кВт">
              <Input
                type="number"
                value={spotForm.charger_power_kw}
                disabled={!spotForm.has_charger}
                onChange={(event) =>
                  setSpotForm({ ...spotForm, charger_power_kw: Number(event.target.value) })
                }
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setSpotModal(null)}>
              Отмена
            </Button>
            <Button onClick={createSpot} disabled={busy || !spotForm.code}>
              {busy ? <Spinner /> : <Plus size={16} />} Добавить
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export default UI_Administration;

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-0.5 font-bold text-slate-800">{value}</p>
    </div>
  );
}
