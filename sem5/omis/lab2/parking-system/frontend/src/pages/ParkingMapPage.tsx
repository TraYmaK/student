import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Accessibility, Car, Check, Clock3, Zap } from "lucide-react";
import { Alert, Button, Field, Input, Modal, Select, Spinner } from "../components/ui";
import { api, wsUrl } from "../lib/api";
import { useAuth } from "../lib/auth";
import { fmtMoney, fromLocalInput, toLocalInput, defaultInterval } from "../lib/format";
import type { LotMap, ParkingSpot, SpotQuote, Vehicle, VehicleType } from "../types";

type SpotRow = ParkingSpot[];

function splitRows(spots: ParkingSpot[], columns: number): SpotRow[] {
  const grouped = new Map<number, ParkingSpot[]>();
  for (const spot of spots) {
    const row = grouped.get(spot.row) ?? [];
    row.push(spot);
    grouped.set(spot.row, row);
  }
  return [...grouped.entries()]
    .sort(([a], [b]) => a - b)
    .map(([, row]) => row.sort((a, b) => (a.col - b.col) || a.code.localeCompare(b.code)));
}

function formatLocalTime(value: string) {
  return new Date(value).toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function UI_ParkingMap() {
  const { lotId } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { user, addVehicle } = useAuth();
  const initial = useMemo(defaultInterval, []);
  const [interval, setInterval] = useState({
    start: searchParams.get("start") || initial.start,
    end: searchParams.get("end") || initial.end,
  });
  const [map, setMap] = useState<LotMap | null>(null);
  const [selectedSpot, setSelectedSpot] = useState<ParkingSpot | null>(null);
  const [quote, setQuote] = useState<SpotQuote | null>(null);
  const [quoteLoading, setQuoteLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [vehicleModal, setVehicleModal] = useState(false);
  const [vehicleId, setVehicleId] = useState(localStorage.getItem("parkflow_vehicle_id") || "");
  const [vehicleForm, setVehicleForm] = useState({
    plate: searchParams.get("plate") || "",
    brand: "",
    model: "",
    vehicle_type: "car" as VehicleType,
  });
  const [live, setLive] = useState(false);
  const socketRef = useRef<WebSocket | null>(null);

  const vehicles = user?.vehicles ?? [];
  const plateFromSearch = searchParams.get("plate")?.trim().toUpperCase();
  const selectedVehicle = plateFromSearch
    ? vehicles.find((vehicle) => vehicle.plate.toUpperCase() === plateFromSearch)
    : vehicles.find((vehicle) => String(vehicle.id) === vehicleId) ??
      vehicles.find((vehicle) => vehicle.is_default);

  const loadMap = useCallback(async () => {
    if (!lotId) return;
    try {
      const params = new URLSearchParams({
        start_time: fromLocalInput(interval.start),
        end_time: fromLocalInput(interval.end),
      });
      const data = await api.get<LotMap>(`/api/parking/lots/${lotId}/map?${params}`);
      setMap(data);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить схему парковки");
    } finally {
      setLoading(false);
    }
  }, [lotId, interval.start, interval.end]);

  useEffect(() => {
    setLoading(true);
    setSelectedSpot(null);
    setQuote(null);
    loadMap();
  }, [loadMap]);

  useEffect(() => {
    if (!lotId) return;
    const socket = new WebSocket(wsUrl(Number(lotId)));
    socketRef.current = socket;
    socket.onopen = () => setLive(true);
    socket.onclose = () => setLive(false);
    socket.onmessage = () => loadMap();
    return () => {
      setLive(false);
      socket.close();
    };
  }, [lotId, loadMap]);

  useEffect(() => {
    if (!map) return;
    const pending = sessionStorage.getItem("parkflow_pending_spot");
    if (!pending) return;
    const spot = map.zones.flatMap((zone) => zone.spots).find((item) => item.id === Number(pending));
    if (spot) setSelectedSpot(spot);
    sessionStorage.removeItem("parkflow_pending_spot");
  }, [map]);

  useEffect(() => {
    if (!selectedSpot) {
      setQuote(null);
      return;
    }
    let cancelled = false;
    setQuoteLoading(true);
    const params = new URLSearchParams({
      start_time: fromLocalInput(interval.start),
      end_time: fromLocalInput(interval.end),
    });
    api.get<SpotQuote>(`/api/parking/spots/${selectedSpot.id}/quote?${params}`)
      .then((data) => { if (!cancelled) setQuote(data); })
      .catch(() => { if (!cancelled) setQuote(null); })
      .finally(() => { if (!cancelled) setQuoteLoading(false); });
    return () => { cancelled = true; };
  }, [selectedSpot, interval.start, interval.end]);

  const createBooking = async (vehicle: Vehicle) => {
    if (!selectedSpot) return;
    setBusy(true);
    setError("");
    try {
      localStorage.setItem("parkflow_vehicle_id", String(vehicle.id));
      const booking = await api.post<{ id: number }>("/api/bookings", {
        spot_id: selectedSpot.id,
        vehicle_id: vehicle.id,
        start_time: fromLocalInput(interval.start),
        end_time: fromLocalInput(interval.end),
      });
      navigate(`/checkout/${booking.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось создать бронирование");
      loadMap();
    } finally {
      setBusy(false);
    }
  };

  const book = async () => {
    if (!selectedSpot) return;
    if (!user) {
      sessionStorage.setItem("parkflow_pending_spot", String(selectedSpot.id));
      navigate("/login", { state: { from: `${location.pathname}${location.search}` } });
      return;
    }
    if (!selectedVehicle) {
      setVehicleModal(true);
      return;
    }
    await createBooking(selectedVehicle);
  };

  const addVehicleAndBook = async () => {
    setBusy(true);
    setError("");
    try {
      const vehicle = await addVehicle({
        plate: vehicleForm.plate,
        brand: vehicleForm.brand,
        model: vehicleForm.model || undefined,
        vehicle_type: vehicleForm.vehicle_type,
        is_default: vehicles.length === 0,
      });
      setVehicleId(String(vehicle.id));
      setVehicleModal(false);
      await createBooking(vehicle);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось добавить автомобиль");
      setBusy(false);
    }
  };

  const zones = map?.zones ?? [];
  const allSpots = zones.flatMap((zone) => zone.spots);
  const freeCount = allSpots.filter((spot) => spot.status === "free").length;
  const columns = Math.max(
    1,
    ...zones.map((zone) => Math.max(1, ...zone.spots.map((spot) => spot.col + 1)))
  );
  const intervalLabel = `${formatLocalTime(interval.start)} – ${formatLocalTime(interval.end)}`;

  if (loading) return <div className="flex min-h-[50vh] items-center justify-center"><Spinner className="h-8 w-8" /></div>;
  if (!map) {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-8 text-center">
        <h2 className="font-bold">Парковка недоступна</h2>
        <p className="mt-2 text-sm text-slate-500">{error || "Не удалось получить схему парковки."}</p>
        <Button className="mt-4" onClick={() => navigate("/")}>Вернуться к поиску</Button>
      </div>
    );
  }

  return (
    <div className="map-page">
      <div className="map-toolbar">
        <button type="button" className="map-back-link" onClick={() => navigate("/")}>
          ← Назад к поиску
        </button>
        <div>
          <p className="map-lot-title">{map.lot.name} — Схема парковки</p>
          <p className="map-lot-subtitle">{map.lot.address} · {map.lot.floors} ур.</p>
        </div>
        <span className="map-hourly-rate">
          Тариф: {fmtMoney(map.lot.hourly_rate, map.lot.tariff?.currency)} / час
        </span>
      </div>

      <section className="map-legend" aria-label="Обозначения">
        <strong>Обозначения:</strong>
        <span><i className="legend-dot free" /> Свободно</span>
        <span><i className="legend-dot busy" /> Занято</span>
        <span><i className="legend-dot selected" /> Выбрано вами</span>
        <span><i className="legend-dot ev" /> ⚡ С электрозарядкой</span>
        <span className="map-live">{live ? "● Онлайн" : "○ Демо"}</span>
      </section>

      <section className="map-filter-row">
        <Field label="Время заезда">
          <Input
            type="datetime-local"
            value={interval.start}
            onChange={(event) => setInterval({ ...interval, start: event.target.value })}
          />
        </Field>
        <Field label="Время выезда">
          <Input
            type="datetime-local"
            value={interval.end}
            onChange={(event) => setInterval({ ...interval, end: event.target.value })}
          />
        </Field>
        <Button variant="secondary" onClick={loadMap}>Применить интервал</Button>
      </section>

      {error && <div className="my-3"><Alert tone="error" onClose={() => setError("")}>{error}</Alert></div>}

      <section className="parking-diagram">
        <div className="parking-gate-label">ВЪЕЗДНОЙ ШЛАГБАУМ КПП-1</div>
        {zones.map((zone, zoneIndex) => {
          const rows = splitRows(zone.spots, columns);
          return (
            <div className="parking-zone" key={zone.id}>
              <div className="parking-zone-heading">
                <b>{zone.name}</b>
                <span>Этаж {zone.floor} · {zone.spots.filter((s) => s.status === "free").length} свободно</span>
              </div>
              {rows.map((row, rowIndex) => (
                <div key={`${zone.id}-${rowIndex}`}>
                  <div
                    className="parking-row"
                    style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}
                  >
                    {row.map((spot) => (
                      <SpotButton
                        key={spot.id}
                        spot={spot}
                        selected={selectedSpot?.id === spot.id}
                        onClick={() => spot.status === "free" && setSelectedSpot(spot)}
                      />
                    ))}
                  </div>
                  {rowIndex === 0 && rows.length > 1 && (
                    <div className="parking-aisle">ПРОЕЗЖАЯ ЧАСТЬ ПАРКИНГА</div>
                  )}
                </div>
              ))}
            </div>
          );
        })}
      </section>

      <section className="map-booking-summary">
        <div className="map-summary-copy">
          {selectedSpot ? (
            <>
              <b>Выбрано место: {zones.find((z) => z.spots.some((s) => s.id === selectedSpot.id))?.name}, слот {selectedSpot.code}</b>
              <span>Период: {intervalLabel} · Итого: {quoteLoading ? "расчёт…" : fmtMoney(quote?.total_amount, quote?.currency)}</span>
              {quote && quote.multiplier !== 1 && <small>Динамический тариф ×{quote.multiplier.toFixed(2)}</small>}
            </>
          ) : (
            <>
              <b>Выберите свободное место на схеме</b>
              <span>{map.lot.name} · свободно {freeCount} из {allSpots.length} мест · {intervalLabel}</span>
            </>
          )}
        </div>
        <Button
          className="map-continue-button"
          disabled={!selectedSpot || !quote?.available || quoteLoading || busy}
          onClick={book}
        >
          {busy ? <Spinner className="h-4 w-4" /> : <Check size={15} />}
          {selectedSpot && quote ? `Перейти к оплате (${fmtMoney(quote.total_amount, quote.currency)}) →` : "Перейти к оплате"}
        </Button>
      </section>

      <p className="map-hold-note">
        <Clock3 size={14} /> После создания брони место удерживается 15 минут. Неоплаченная бронь освободится автоматически.
      </p>

      <Modal open={vehicleModal} title="Добавить автомобиль для бронирования" onClose={() => setVehicleModal(false)}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Госномер">
            <Input value={vehicleForm.plate} onChange={(e) => setVehicleForm({ ...vehicleForm, plate: e.target.value.toUpperCase() })} />
          </Field>
          <Field label="Марка">
            <Input value={vehicleForm.brand} onChange={(e) => setVehicleForm({ ...vehicleForm, brand: e.target.value })} />
          </Field>
          <Field label="Модель">
            <Input value={vehicleForm.model} onChange={(e) => setVehicleForm({ ...vehicleForm, model: e.target.value })} />
          </Field>
          <Field label="Тип">
            <Select value={vehicleForm.vehicle_type} onChange={(e) => setVehicleForm({ ...vehicleForm, vehicle_type: e.target.value as VehicleType })}>
              <option value="car">Легковой автомобиль</option>
              <option value="ev">Электромобиль</option>
              <option value="moto">Мотоцикл</option>
              <option value="truck">Грузовой автомобиль</option>
            </Select>
          </Field>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setVehicleModal(false)}>Отмена</Button>
          <Button disabled={busy || !vehicleForm.plate || !vehicleForm.brand} onClick={addVehicleAndBook}>
            {busy ? <Spinner /> : <Check size={15} />} Добавить и продолжить
          </Button>
        </div>
      </Modal>
    </div>
  );
}

export default UI_ParkingMap;

function SpotButton({
  spot,
  selected,
  onClick,
}: {
  spot: ParkingSpot;
  selected: boolean;
  onClick: () => void;
}) {
  const disabled = spot.status !== "free";
  const typeIcon = spot.has_charger
    ? <Zap size={13} />
    : spot.spot_type === "disabled"
    ? <Accessibility size={13} />
    : <Car size={13} />;
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className={`parking-slot ${spot.status} ${selected ? "is-selected" : ""} ${spot.has_charger ? "has-charger" : ""}`}
      title={`${spot.code}: ${spot.status}${spot.has_charger ? " · электрозарядка" : ""}`}
      aria-pressed={selected}
    >
      {typeIcon}
      <b>{spot.code}</b>
      <small>{spot.status === "free" ? (spot.has_charger ? "Зарядка" : "Свободно") : spot.status === "reserved" ? "Бронь" : spot.status === "maintenance" ? "Сервис" : "Занято"}</small>
    </button>
  );
}
