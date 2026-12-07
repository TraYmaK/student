import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowDownToLine,
  ArrowUpFromLine,
  Camera,
  CheckCircle2,
  CircleParking,
  Gauge,
  LayoutDashboard,
  RefreshCw,
  ScanLine,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { PageHeader } from "../components/Layout";
import { AppInjector } from "../components/BookingUI";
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
  fmtTime,
  spotStatusLabel,
} from "../lib/format";
import type {
  AccessResult,
  LotMap,
  OperatorOverview,
  ParkingLot,
  ParkingSession,
  Violation,
} from "../types";

const OperatorShellUI = new AppInjector().configure().getOperatorUI();

export function UI_OperatorPanel() {
  return (
    <OperatorShellUI>
      <OperatorDesk />
      <details className="operator-advanced">
        <summary>Дополнительные инструменты оператора: сессии, переназначение и нарушения</summary>
        <div className="operator-advanced-body">
          <OperatorPageLegacy />
        </div>
      </details>
    </OperatorShellUI>
  );
}

export default UI_OperatorPanel;

function OperatorDesk() {
  const [lots, setLots] = useState<ParkingLot[]>([]);
  const [lotId, setLotId] = useState<number | null>(null);
  const [overview, setOverview] = useState<OperatorOverview | null>(null);
  const [plate, setPlate] = useState("A123BC-7");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const loadLots = useCallback(async () => {
    const data = await api.get<ParkingLot[]>("/api/parking/lots");
    setLots(data);
    if (data.length && lotId === null) setLotId(data[0].id);
  }, [lotId]);

  const loadOverview = useCallback(async () => {
    if (!lotId) return;
    const data = await api.get<OperatorOverview>(`/api/operator/overview?lot_id=${lotId}`);
    setOverview(data);
  }, [lotId]);

  useEffect(() => { loadLots().catch(() => undefined); }, [loadLots]);
  useEffect(() => {
    if (!lotId) return;
    loadOverview().catch(() => undefined);
    const timer = window.setInterval(() => loadOverview().catch(() => undefined), 6000);
    return () => window.clearInterval(timer);
  }, [lotId, loadOverview]);

  const entryGate = overview?.gates.find((gate) => gate.direction === "entry");
  const exitGate = overview?.gates.find((gate) => gate.direction === "exit");

  const command = async (gateId: number | undefined, action: "open" | "close") => {
    if (!gateId) return;
    setBusy(true);
    try {
      await api.post(`/api/operator/gates/${gateId}/command`, { action });
      setMessage(action === "open" ? "Шлагбаум поднят вручную." : "Шлагбаум заблокирован.");
      await loadOverview();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Команда не выполнена.");
    } finally {
      setBusy(false);
    }
  };

  const simulate = async (direction: "entry" | "exit") => {
    if (!plate.trim()) {
      setMessage("Введите номер автомобиля для симуляции ANPR.");
      return;
    }
    setBusy(true);
    try {
      const result = await api.post<AccessResult>(`/api/access/${direction}`, {
        plate: plate.trim(),
        gate_id: direction === "entry" ? entryGate?.id : exitGate?.id,
      });
      setMessage(result.message);
      await loadOverview();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Не удалось проверить номер.");
    } finally {
      setBusy(false);
    }
  };

  const journal = [
    ...(overview?.gates ?? [])
      .filter((gate) => gate.last_plate || gate.last_action_at)
      .map((gate) => ({
        time: gate.last_action_at,
        plate: gate.last_plate || "—",
        action: gate.direction === "entry" ? "Въезд" : "Выезд",
      })),
    ...(overview?.active_sessions ?? []).map((session) => ({
      time: session.entry_time,
      plate: session.plate || "—",
      action: `→ Слот ${session.spot_code}`,
    })),
  ]
    .sort((a, b) => new Date(b.time || 0).getTime() - new Date(a.time || 0).getTime())
    .slice(0, 5);

  return (
    <div className="operator-desk">
      <div className="operator-desk-heading">
        <div>
          <p className="text-sm font-bold text-slate-800">{overview?.lot_name || "Парковка"}</p>
          <p className="text-xs text-slate-500">Рабочее место дежурного оператора парковки</p>
        </div>
        <div className="flex items-center gap-2">
          <Select
            className="h-9 w-auto min-w-[185px] text-xs"
            value={lotId ?? ""}
            onChange={(event) => setLotId(Number(event.target.value))}
          >
            {lots.map((lot) => <option key={lot.id} value={lot.id}>{lot.name}</option>)}
          </Select>
          <Button size="sm" variant="secondary" onClick={() => loadOverview()} disabled={busy}>
            Обновить
          </Button>
        </div>
      </div>

      <div className="operator-console-grid">
        <div className="operator-camera-column">
          <section className="operator-camera-card">
            <div className="operator-camera-header">
              <span className="camera-live-dot" />
              Камера ANPR въезда
              <span className="ml-auto font-mono text-[10px] text-slate-400">FPS: 25 · HD 1080p</span>
            </div>
            <div className="operator-camera-feed">
              <span className="operator-detected-plate">{plate || "A 123 BC 777"}</span>
              <span className="operator-recognition">Распознавание: 99.4% (демо)</span>
            </div>
            <div className="operator-plate-controls">
              <Field label="Распознанный госномер">
                <Input
                  className="h-9 border-slate-300 bg-white font-mono"
                  value={plate}
                  onChange={(event) => setPlate(event.target.value.toUpperCase())}
                />
              </Field>
              <Button size="sm" onClick={() => simulate("entry")} disabled={busy}>Проверить въезд</Button>
              <Button size="sm" variant="secondary" onClick={() => simulate("exit")} disabled={busy}>Проверить выезд</Button>
            </div>
          </section>

          <section className="operator-barrier-control">
            <div>
              <p className="text-[11px] text-slate-500">Текущее состояние КПП:</p>
              <b className={entryGate?.status === "open" ? "text-emerald-700" : "text-slate-700"}>
                {entryGate?.status === "open" ? "Шлагбаум открыт" : "Шлагбаум закрыт"}{" "}
                ({entryGate?.is_online ? "Автоматика активна" : "Нет связи"})
              </b>
            </div>
            <Button className="barrier-open" size="sm" onClick={() => command(entryGate?.id, "open")} disabled={busy}>
              Поднять стрелу (Ручной)
            </Button>
            <Button className="barrier-close" size="sm" onClick={() => command(entryGate?.id, "close")} disabled={busy}>
              Заблокировать
            </Button>
          </section>
          {message && <Alert tone="info" onClose={() => setMessage("")}>{message}</Alert>}
        </div>

        <aside className="operator-side-column">
          <section className="operator-status-card">
            <h2>Статус парковки:</h2>
            <div><span>Всего мест:</span><b>{overview?.spot_counts.total ?? "—"}</b></div>
            <div><span>Занято:</span><b>{overview?.spot_counts.occupied ?? "—"}</b></div>
            <div><span>Забронировано:</span><b>{overview?.spot_counts.reserved ?? "—"}</b></div>
            <div><span>Свободно:</span><b className="text-emerald-700">{overview?.spot_counts.free ?? "—"}</b></div>
          </section>
          <section className="operator-journal-card">
            <h2>Журнал въездов:</h2>
            {journal.length ? journal.map((item, index) => (
              <div className="operator-journal-row" key={`${item.plate}-${item.action}-${index}`}>
                <time>{item.time ? new Date(item.time).toLocaleTimeString("ru-RU") : "—"}</time>
                <b>{item.plate}</b><span>{item.action}</span>
              </div>
            )) : <p className="text-xs text-slate-400">Событий пока нет</p>}
          </section>
          <section className="operator-exit-control">
            <b>Выездной шлагбаум</b>
            <span>{exitGate?.status === "open" ? "Открыт" : "Закрыт"} · {exitGate?.is_online ? "online" : "offline"}</span>
            <div className="flex gap-2">
              <Button size="sm" onClick={() => command(exitGate?.id, "open")} disabled={busy}>Открыть</Button>
              <Button size="sm" variant="secondary" onClick={() => command(exitGate?.id, "close")} disabled={busy}>Закрыть</Button>
            </div>
          </section>
        </aside>
      </div>

      <div className="operator-live-summary">
        <span>Загрузка парковки: <b>{Math.round((overview?.occupancy ?? 0) * 100)}%</b></span>
        <span>Активных сессий: <b>{overview?.active_sessions.length ?? 0}</b></span>
        <span>Нарушений: <b>{overview?.violations.filter((item) => item.status === "open").length ?? 0}</b></span>
      </div>
    </div>
  );
}

function OperatorPageLegacy() {
  const [lots, setLots] = useState<ParkingLot[]>([]);
  const [lotId, setLotId] = useState<number | null>(null);
  const [overview, setOverview] = useState<OperatorOverview | null>(null);
  const [map, setMap] = useState<LotMap | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [plate, setPlate] = useState("");
  const [simBusy, setSimBusy] = useState(false);
  const [simResult, setSimResult] = useState<AccessResult | null>(null);
  const [reassignSession, setReassignSession] = useState<ParkingSession | null>(null);
  const [targetSpot, setTargetSpot] = useState("");
  const [violationModal, setViolationModal] = useState(false);
  const [violationForm, setViolationForm] = useState({
    plate: "",
    violation_type: "Несанкционированное занятие места",
    description: "",
    fine_amount: 50,
  });
  const [busy, setBusy] = useState(false);

  const loadLots = useCallback(async () => {
    try {
      const data = await api.get<ParkingLot[]>("/api/parking/lots");
      setLots(data);
      if (data.length && lotId === null) setLotId(data[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить парковки");
      setLoading(false);
    }
  }, [lotId]);

  const loadOverview = useCallback(async () => {
    if (!lotId) return;
    try {
      const [data, mapData] = await Promise.all([
        api.get<OperatorOverview>(`/api/operator/overview?lot_id=${lotId}`),
        api.get<LotMap>(`/api/parking/lots/${lotId}/map`),
      ]);
      setOverview(data);
      setMap(mapData);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить панель оператора");
    } finally {
      setLoading(false);
    }
  }, [lotId]);

  useEffect(() => {
    loadLots();
  }, [loadLots]);

  useEffect(() => {
    if (!lotId) return;
    setLoading(true);
    loadOverview();
    const timer = window.setInterval(loadOverview, 6000);
    return () => window.clearInterval(timer);
  }, [lotId, loadOverview]);

  const entryGate = overview?.gates.find((gate) => gate.direction === "entry");
  const exitGate = overview?.gates.find((gate) => gate.direction === "exit");

  const gateCommand = async (gateId: number, action: "open" | "close") => {
    setBusy(true);
    setError("");
    try {
      await api.post(`/api/operator/gates/${gateId}/command`, { action });
      setNotice(`Шлагбаум #${gateId}: команда «${action === "open" ? "открыть" : "закрыть"}» выполнена.`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Команда не выполнена");
    } finally {
      setBusy(false);
    }
  };

  const simulate = async (direction: "entry" | "exit") => {
    if (!plate.trim()) {
      setError("Введите государственный номер для симуляции ANPR");
      return;
    }
    setSimBusy(true);
    setError("");
    setSimResult(null);
    try {
      const result = await api.post<AccessResult>(`/api/access/${direction}`, {
        plate: plate.trim(),
        gate_id: direction === "entry" ? entryGate?.id : exitGate?.id,
      });
      setSimResult(result);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка симуляции");
    } finally {
      setSimBusy(false);
    }
  };

  const reassign = async () => {
    if (!reassignSession || !targetSpot) return;
    setBusy(true);
    setError("");
    try {
      await api.post(
        `/api/operator/sessions/${reassignSession.id}/reassign?spot_id=${targetSpot}`
      );
      setNotice(`Сессия #${reassignSession.id} переназначена на место ${targetSpot}.`);
      setReassignSession(null);
      setTargetSpot("");
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось переназначить место");
    } finally {
      setBusy(false);
    }
  };

  const createViolation = async () => {
    setBusy(true);
    setError("");
    try {
      await api.post("/api/operator/violations", {
        plate: violationForm.plate || undefined,
        violation_type: violationForm.violation_type,
        description: violationForm.description || undefined,
        fine_amount: Number(violationForm.fine_amount),
      });
      setNotice("Нарушение зафиксировано.");
      setViolationModal(false);
      setViolationForm({
        plate: "",
        violation_type: "Несанкционированное занятие места",
        description: "",
        fine_amount: 50,
      });
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось зафиксировать нарушение");
    } finally {
      setBusy(false);
    }
  };

  const resolveViolation = async (violation: Violation) => {
    setBusy(true);
    try {
      await api.post(`/api/operator/violations/${violation.id}/resolve`);
      setNotice(`Нарушение #${violation.id} закрыто.`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось закрыть нарушение");
    } finally {
      setBusy(false);
    }
  };

  const freeSpots = useMemo(() => {
    if (!map) return [];
    return map.zones.flatMap((zone) =>
      zone.spots
        .filter((spot) => spot.status === "free")
        .map((spot) => ({ ...spot, zoneName: zone.name }))
    );
  }, [map]);

  if (loading && !overview) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-brand-600">
        <Spinner className="h-8 w-8" />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Панель оператора парковки"
        subtitle="Мониторинг шлагбаумов, камер ANPR, занятости мест и нештатных ситуаций в реальном времени."
        actions={
          <>
            <Select
              className="w-auto min-w-[240px]"
              value={lotId ?? ""}
              onChange={(event) => setLotId(Number(event.target.value))}
            >
              {lots.map((lot) => (
                <option key={lot.id} value={lot.id}>
                  {lot.name}
                </option>
              ))}
            </Select>
            <Button variant="secondary" onClick={loadOverview}>
              <RefreshCw size={17} /> Обновить
            </Button>
          </>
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

      {overview && (
        <>
          <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Свободно мест"
              value={`${overview.spot_counts.free} / ${overview.spot_counts.total}`}
              hint={`Загрузка ${Math.round(overview.occupancy * 100)}%`}
              icon={<CircleParking size={20} />}
              tone="green"
            />
            <StatCard
              label="Занято"
              value={String(overview.spot_counts.occupied)}
              hint="Датчики занятости"
              icon={<Gauge size={20} />}
              tone="amber"
            />
            <StatCard
              label="Активные сессии"
              value={String(overview.active_sessions.length)}
              hint="Включая корпоративные"
              icon={<LayoutDashboard size={20} />}
              tone="blue"
            />
            <StatCard
              label="Открытые нарушения"
              value={String(overview.violations.filter((item) => item.status === "open").length)}
              hint="Требуют внимания"
              icon={<ShieldAlert size={20} />}
              tone="slate"
            />
          </div>

          <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
            <div className="space-y-5">
              <div className="grid gap-4 md:grid-cols-2">
                {overview.gates.map((gate) => (
                  <Card key={gate.id} className="overflow-hidden">
                    <div
                      className={clsx(
                        "flex items-center justify-between px-4 py-3 text-white",
                        gate.status === "open"
                          ? "bg-gradient-to-r from-emerald-600 to-emerald-500"
                          : gate.status === "error"
                          ? "bg-gradient-to-r from-rose-600 to-rose-500"
                          : "bg-gradient-to-r from-slate-700 to-slate-600"
                      )}
                    >
                      <div className="flex items-center gap-2">
                        {gate.direction === "entry" ? (
                          <ArrowDownToLine size={18} />
                        ) : (
                          <ArrowUpFromLine size={18} />
                        )}
                        <div>
                          <p className="text-sm font-bold">{gate.name}</p>
                          <p className="text-[11px] text-white/70">
                            {gate.direction === "entry" ? "Въезд" : "Выезд"} · {gate.is_online ? "online" : "offline"}
                          </p>
                        </div>
                      </div>
                      <Badge
                        tone="slate"
                        className="border-white/20 bg-white/15 text-white"
                      >
                        {gate.status === "open" ? "Открыт" : gate.status === "error" ? "Ошибка" : "Закрыт"}
                      </Badge>
                    </div>
                    <div className="p-4">
                      <div className="flex items-center justify-between text-xs text-slate-500">
                        <span className="flex items-center gap-1.5">
                          <Camera size={14} /> Последний номер
                        </span>
                        <span className="font-mono font-bold text-slate-800">{gate.last_plate || "—"}</span>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-xs text-slate-400">
                        <span>Действие</span>
                        <span>{fmtDateTime(gate.last_action_at)}</span>
                      </div>
                      <div className="mt-3 grid grid-cols-2 gap-2">
                        <Button size="sm" onClick={() => gateCommand(gate.id, "open")} disabled={busy}>
                          Открыть
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => gateCommand(gate.id, "close")}
                          disabled={busy}
                        >
                          Закрыть
                        </Button>
                      </div>
                    </div>
                  </Card>
                ))}
              </div>

              <Card className="overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
                  <div>
                    <p className="text-sm font-bold text-slate-800">Активные парковочные сессии</p>
                    <p className="text-xs text-slate-400">Фактически находящиеся на парковке автомобили</p>
                  </div>
                  <Badge tone="green">{overview.active_sessions.length} на территории</Badge>
                </div>
                {overview.active_sessions.length === 0 ? (
                  <div className="p-5">
                    <EmptyState title="Активных сессий нет" description="Все места свободны или забронированы на будущее." />
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[680px] text-sm">
                      <thead className="bg-slate-50 text-left text-[11px] uppercase tracking-wide text-slate-400">
                        <tr>
                          <th className="px-5 py-3">Автомобиль</th>
                          <th className="px-5 py-3">Место</th>
                          <th className="px-5 py-3">Въезд</th>
                          <th className="px-5 py-3">Сумма</th>
                          <th className="px-5 py-3 text-right">Действия</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {overview.active_sessions.map((session) => (
                          <tr key={session.id} className="hover:bg-slate-50/70">
                            <td className="px-5 py-3">
                              <p className="font-mono font-bold text-slate-900">{session.plate || "—"}</p>
                              <p className="text-xs text-slate-400">
                                {session.booking_code ? `бронь ${session.booking_code}` : "корпоративный въезд"}
                              </p>
                            </td>
                            <td className="px-5 py-3 font-semibold text-brand-700">{session.spot_code}</td>
                            <td className="px-5 py-3 text-slate-500">{fmtTime(session.entry_time)}</td>
                            <td className="px-5 py-3 font-semibold text-slate-800">
                              {fmtMoney(session.amount + session.overtime_amount + session.charging_amount, session.currency)}
                            </td>
                            <td className="px-5 py-3 text-right">
                              <Button
                                size="sm"
                                variant="secondary"
                                onClick={() => {
                                  setReassignSession(session);
                                  setTargetSpot("");
                                }}
                              >
                                <Wrench size={14} /> Переназначить
                              </Button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>

              <Card className="p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="flex items-center gap-2 text-sm font-bold text-slate-800">
                      <ScanLine size={17} className="text-brand-600" /> Симуляция ANPR / QR на КПП
                    </p>
                    <p className="mt-1 text-xs text-slate-400">
                      Введите госномер и проверьте право въезда или выезда через контроль доступа.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-end gap-2">
                    <Field label="Госномер">
                      <Input
                        className="w-44 font-mono"
                        placeholder="A123BC-7"
                        value={plate}
                        onChange={(event) => setPlate(event.target.value.toUpperCase())}
                      />
                    </Field>
                    <Button onClick={() => simulate("entry")} disabled={simBusy}>
                      {simBusy ? <Spinner className="h-4 w-4" /> : <ArrowDownToLine size={16} />} Въезд
                    </Button>
                    <Button variant="secondary" onClick={() => simulate("exit")} disabled={simBusy}>
                      <ArrowUpFromLine size={16} /> Выезд
                    </Button>
                  </div>
                </div>
                {simResult && (
                  <div className="mt-4">
                    <Alert tone={simResult.allowed ? "success" : "warning"} onClose={() => setSimResult(null)}>
                      <p className="font-semibold">{simResult.message}</p>
                      <p className="mt-1 text-xs">
                        Причина: {simResult.reason} · шлагбаум: {simResult.barrier}
                        {simResult.amount_due > 0 && ` · к оплате ${fmtMoney(simResult.amount_due)}`}
                      </p>
                    </Alert>
                  </div>
                )}
              </Card>
            </div>

            <div className="space-y-5">
              <Card className="p-5">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-slate-800">Карта занятости</h3>
                  <Badge tone="blue">{Math.round(overview.occupancy * 100)}%</Badge>
                </div>
                <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-slate-100">
                  <div
                    className={clsx(
                      "h-full rounded-full",
                      overview.occupancy > 0.8
                        ? "bg-rose-500"
                        : overview.occupancy > 0.5
                        ? "bg-amber-400"
                        : "bg-emerald-500"
                    )}
                    style={{ width: `${Math.min(100, overview.occupancy * 100)}%` }}
                  />
                </div>
                <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
                  {[
                    ["Свободно", overview.spot_counts.free, "bg-emerald-500"],
                    ["Занято", overview.spot_counts.occupied, "bg-rose-500"],
                    ["Бронь", overview.spot_counts.reserved, "bg-amber-400"],
                    ["Сервис", overview.spot_counts.maintenance, "bg-slate-400"],
                  ].map(([label, value, color]) => (
                    <div key={String(label)} className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2">
                      <span className={clsx("h-2.5 w-2.5 rounded-full", String(color))} />
                      <span className="text-slate-500">{label}</span>
                      <span className="ml-auto font-bold text-slate-800">{value}</span>
                    </div>
                  ))}
                </div>
                <div className="mt-4 max-h-52 space-y-2 overflow-y-auto pr-1">
                  {map?.zones.flatMap((zone) =>
                    zone.spots.map((spot) => (
                      <div key={spot.id} className="flex items-center justify-between text-xs">
                        <span className="font-mono font-semibold text-slate-600">{spot.code}</span>
                        <Badge
                          tone={
                            spot.status === "free"
                              ? "green"
                              : spot.status === "occupied"
                              ? "rose"
                              : spot.status === "reserved"
                              ? "amber"
                              : "slate"
                          }
                        >
                          {spotStatusLabel[spot.status]}
                        </Badge>
                      </div>
                    ))
                  )}
                </div>
              </Card>

              <Card className="p-5">
                <div className="flex items-center justify-between">
                  <h3 className="flex items-center gap-2 text-sm font-bold text-slate-800">
                    <AlertTriangle size={16} className="text-amber-500" /> Нарушения
                  </h3>
                  <Button size="sm" variant="secondary" onClick={() => setViolationModal(true)}>
                    Зафиксировать
                  </Button>
                </div>
                <div className="mt-3 space-y-2">
                  {overview.violations.length === 0 && (
                    <p className="rounded-xl border border-dashed border-slate-200 px-3 py-5 text-center text-xs text-slate-400">
                      Нарушений не зафиксировано
                    </p>
                  )}
                  {overview.violations.slice(0, 6).map((violation) => (
                    <div key={violation.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-semibold text-slate-800">{violation.violation_type}</p>
                        <Badge tone={violation.status === "open" ? "amber" : "green"}>
                          {violation.status === "open" ? "открыто" : "закрыто"}
                        </Badge>
                      </div>
                      <p className="mt-1 text-slate-500">
                        {violation.plate || "без номера"} · {fmtDateTime(violation.created_at)}
                      </p>
                      {violation.fine_amount > 0 && (
                        <p className="mt-1 font-semibold text-rose-600">Штраф {fmtMoney(violation.fine_amount)}</p>
                      )}
                      {violation.status === "open" && (
                        <Button
                          size="sm"
                          variant="ghost"
                          className="mt-2 text-emerald-700"
                          onClick={() => resolveViolation(violation)}
                          disabled={busy}
                        >
                          <CheckCircle2 size={14} /> Закрыть
                        </Button>
                      )}
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          </div>
        </>
      )}

      <Modal
        open={Boolean(reassignSession)}
        title="Переназначить парковочное место"
        onClose={() => setReassignSession(null)}
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-500">
            Сессия #{reassignSession?.id} · текущее место{" "}
            <span className="font-bold text-slate-800">{reassignSession?.spot_code}</span>
          </p>
          <Field label="Новое место">
            <Select value={targetSpot} onChange={(event) => setTargetSpot(event.target.value)}>
              <option value="">Выберите свободное место</option>
              {freeSpots.map((spot) => (
                <option key={spot.id} value={spot.id}>
                  {spot.zoneName} · {spot.code}
                </option>
              ))}
            </Select>
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setReassignSession(null)}>
              Отмена
            </Button>
            <Button onClick={reassign} disabled={!targetSpot || busy}>
              {busy ? <Spinner /> : <Wrench size={16} />} Переназначить
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={violationModal} title="Зафиксировать нарушение" onClose={() => setViolationModal(false)}>
        <div className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Госномер">
              <Input
                placeholder="A123BC-7"
                value={violationForm.plate}
                onChange={(event) =>
                  setViolationForm({ ...violationForm, plate: event.target.value.toUpperCase() })
                }
              />
            </Field>
            <Field label="Штраф, BYN">
              <Input
                type="number"
                value={violationForm.fine_amount}
                onChange={(event) =>
                  setViolationForm({ ...violationForm, fine_amount: Number(event.target.value) })
                }
              />
            </Field>
          </div>
          <Field label="Тип нарушения">
            <Select
              value={violationForm.violation_type}
              onChange={(event) =>
                setViolationForm({ ...violationForm, violation_type: event.target.value })
              }
            >
              <option>Несанкционированное занятие места</option>
              <option>Превышение времени стоянки</option>
              <option>Парковка на месте для маломобильных</option>
              <option>Блокировка проезда</option>
            </Select>
          </Field>
          <Field label="Описание">
            <Input
              placeholder="Комментарий оператора"
              value={violationForm.description}
              onChange={(event) =>
                setViolationForm({ ...violationForm, description: event.target.value })
              }
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setViolationModal(false)}>
              Отмена
            </Button>
            <Button onClick={createViolation} disabled={busy}>
              {busy ? <Spinner /> : <ShieldAlert size={16} />} Зафиксировать
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
