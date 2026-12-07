import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { LocateFixed, Search } from "lucide-react";
import { Alert, Button, Field, Input, Select, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import {
  defaultInterval,
  fmtMoney,
  fromLocalInput,
} from "../lib/format";
import type { ParkingLot, VehicleType } from "../types";

export function UI_ParkingSearch() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const interval = useMemo(defaultInterval, []);
  const [filters, setFilters] = useState({
    lotId: "",
    start: interval.start,
    end: interval.end,
    plate: "",
  });
  const [lots, setLots] = useState<ParkingLot[]>([]);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const [coords, setCoords] = useState<{ latitude: number; longitude: number } | null>(null);

  const vehicles = user?.vehicles ?? [];
  const lotsForDisplay = filters.lotId
    ? lots.filter((lot) => String(lot.id) === filters.lotId)
    : lots;

  useEffect(() => {
    loadLots();
    // Load the public catalogue without requiring authentication.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (user?.vehicles.length && !filters.plate) {
      const selectedId = localStorage.getItem("parkflow_vehicle_id");
      const vehicle =
        user.vehicles.find((item) => String(item.id) === selectedId) ??
        user.vehicles.find((item) => item.is_default) ??
        user.vehicles[0];
      const next = { ...filters, plate: vehicle.plate };
      setFilters(next);
      localStorage.setItem("parkflow_vehicle_id", String(vehicle.id));
      loadLots(next, coords, false);
    }
  }, [user, filters, coords]);

  const loadLots = async (
    next = filters,
    nextCoords = coords,
    showSpinner = true
  ) => {
    if (showSpinner) setSearching(true);
    setError("");
    try {
      const params = new URLSearchParams({
        start_time: fromLocalInput(next.start),
        end_time: fromLocalInput(next.end),
      });
      if (nextCoords) {
        params.set("latitude", String(nextCoords.latitude));
        params.set("longitude", String(nextCoords.longitude));
      }
      const vehicle = vehicles.find(
        (item) => item.plate.toUpperCase() === next.plate.trim().toUpperCase()
      );
      if (vehicle) params.set("vehicle_type", vehicle.vehicle_type);
      const data = await api.get<ParkingLot[]>(`/api/parking/lots?${params}`);
      setLots(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить парковки");
    } finally {
      setLoading(false);
      if (showSpinner) setSearching(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    loadLots(filters, coords);
  };

  const detectLocation = () => {
    if (!navigator.geolocation) {
      setError("Браузер не поддерживает геолокацию.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const next = {
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        };
        setCoords(next);
        loadLots(filters, next);
      },
      () => setError("Не удалось определить местоположение. Проверьте разрешение браузера."),
      { timeout: 8000 }
    );
  };

  const openLot = (lot: ParkingLot) => {
    const params = new URLSearchParams({
      start: filters.start,
      end: filters.end,
      plate: filters.plate,
    });
    navigate(`/lots/${lot.id}?${params.toString()}`);
  };

  return (
    <div className="catalog-page">
      <section className="catalog-search-panel">
        <h1>Параметры поиска стоянки</h1>
        <form onSubmit={submit}>
          <div className="catalog-filter-grid">
            <Field label="Парковочный комплекс">
              <Select
                value={filters.lotId}
                onChange={(event) => setFilters({ ...filters, lotId: event.target.value })}
              >
                <option value="">Все парковки</option>
                {lots.map((lot) => (
                  <option value={lot.id} key={lot.id}>{lot.name}</option>
                ))}
              </Select>
            </Field>
            <Field label="Время заезда">
              <Input
                type="datetime-local"
                value={filters.start}
                onChange={(event) => setFilters({ ...filters, start: event.target.value })}
                required
              />
            </Field>
            <Field label="Время выезда">
              <Input
                type="datetime-local"
                value={filters.end}
                onChange={(event) => setFilters({ ...filters, end: event.target.value })}
                required
              />
            </Field>
            <Field label="Госномер авто">
              <Input
                placeholder="A 123 BC 777"
                value={filters.plate}
                onChange={(event) =>
                  setFilters({ ...filters, plate: event.target.value.toUpperCase() })
                }
              />
            </Field>
          </div>
          <div className="catalog-search-actions">
            <Button type="submit" className="catalog-search-button" disabled={searching}>
              {searching ? <Spinner className="h-4 w-4" /> : <Search size={15} />}
              Найти свободные места
            </Button>
            <button
              type="button"
              onClick={detectLocation}
              className="catalog-location-button"
              title="Найти рядом со мной"
              aria-label="Найти рядом со мной"
            >
              <LocateFixed size={15} /> Рядом со мной
            </button>
          </div>
        </form>
      </section>

      {error && (
        <div className="mt-4">
          <Alert tone="error" onClose={() => setError("")}>{error}</Alert>
        </div>
      )}

      <div className="catalog-results-heading">
        <h2>Доступные парковки по вашему запросу:</h2>
        {!user && <span>Гостевой поиск · вход понадобится для бронирования</span>}
      </div>

      {loading ? (
        <div className="catalog-loading"><Spinner /></div>
      ) : lotsForDisplay.length === 0 ? (
        <div className="catalog-empty">По выбранным параметрам парковки не найдены.</div>
      ) : (
        <div className="catalog-lot-grid">
          {lotsForDisplay.map((lot) => (
            <article key={lot.id} className="catalog-lot-card">
              <div className="catalog-lot-top">
                <span className="free-count">Свободно {lot.free_spots} мест</span>
                <span className="lot-kind">
                  {lot.floors > 1 ? `Крытый этаж ${lot.floors}` : "Открытый сектор"}
                </span>
              </div>
              <h3>{lot.name} — Паркинг</h3>
              <p className="catalog-lot-address">{lot.address}</p>
              <p className="catalog-lot-description">
                {lot.description || "Парковка с контролем доступа и онлайн-учётом свободных мест."}
              </p>
              <div className="catalog-lot-price">
                {fmtMoney(lot.hourly_rate, lot.tariff?.currency)} / час
              </div>
              {lot.distance_km != null && (
                <span className="catalog-distance">{lot.distance_km} км от вас</span>
              )}
              <Button
                className="catalog-lot-button"
                disabled={lot.free_spots <= 0}
                onClick={() => openLot(lot)}
              >
                {lot.free_spots > 0 ? "Выбрать место на схеме" : "Свободных мест нет"}
              </Button>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

export default UI_ParkingSearch;
