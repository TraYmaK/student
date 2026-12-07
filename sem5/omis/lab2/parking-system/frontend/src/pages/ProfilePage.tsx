import { useEffect, useState, type ReactNode } from "react";
import { Car, Mail, Phone, Plus, ShieldCheck, Trash2, UserRound } from "lucide-react";
import { PageHeader } from "../components/Layout";
import { Alert, Badge, Button, Card, Field, Input, Select, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { clsx, vehicleTypeLabel } from "../lib/format";
import type { Booking, VehicleType } from "../types";

export function UI_UserProfile() {
  const { user, addVehicle, removeVehicle } = useAuth();
  const [form, setForm] = useState({
    plate: "",
    brand: "",
    model: "",
    vehicle_type: "car" as VehicleType,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [bookingsCount, setBookingsCount] = useState<number | null>(null);

  useEffect(() => {
    api
      .get<Booking[]>("/api/bookings/my")
      .then((data) => setBookingsCount(data.length))
      .catch(() => setBookingsCount(null));
  }, []);

  if (!user) return null;

  const submit = async () => {
    setBusy(true);
    setError("");
    try {
      await addVehicle({
        plate: form.plate,
        brand: form.brand,
        model: form.model || undefined,
        vehicle_type: form.vehicle_type,
        is_default: user.vehicles.length === 0,
      });
      setNotice(`Автомобиль ${form.plate.toUpperCase()} добавлен.`);
      setForm({ plate: "", brand: "", model: "", vehicle_type: "car" });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось добавить автомобиль");
    } finally {
      setBusy(false);
    }
  };

  const remove = async (id: number, plate: string) => {
    if (!window.confirm(`Удалить автомобиль ${plate}?`)) return;
    setBusy(true);
    setError("");
    try {
      await removeVehicle(id);
      setNotice(`Автомобиль ${plate} удалён.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось удалить автомобиль");
    } finally {
      setBusy(false);
    }
  };

  const roleLabel = {
    driver: "Водитель",
    operator: "Оператор парковки",
    admin: "Системный администратор",
  }[user.role];

  return (
    <div>
      <PageHeader
        title="Профиль и транспорт"
        subtitle="Управляйте личными данными и автомобилями, привязанными к бронированиям и проезду через КПП."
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

      <div className="grid gap-5 lg:grid-cols-[360px_1fr]">
        <Card className="overflow-hidden">
          <div className="bg-gradient-to-br from-brand-900 to-brand-700 px-5 py-6 text-white">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15 text-xl font-black">
              {user.full_name
                .split(" ")
                .slice(0, 2)
                .map((part) => part[0])
                .join("")}
            </div>
            <p className="mt-3 text-lg font-black">{user.full_name}</p>
            <Badge tone="blue" className="mt-2 border-white/20 bg-white/10 text-brand-100">
              <ShieldCheck size={12} /> {roleLabel}
            </Badge>
          </div>
          <div className="space-y-3 p-5 text-sm">
            <InfoRow icon={<Mail size={15} />} label="Email" value={user.email} />
            <InfoRow icon={<Phone size={15} />} label="Телефон" value={user.phone || "не указан"} />
            <InfoRow icon={<Car size={15} />} label="Автомобилей" value={String(user.vehicles.length)} />
            <InfoRow
              icon={<UserRound size={15} />}
              label="Бронирований"
              value={bookingsCount === null ? "—" : String(bookingsCount)}
            />
          </div>
        </Card>

        <div className="space-y-5">
          <Card className="p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Мои автомобили</h3>
              <Badge tone="slate">{user.vehicles.length} в профиле</Badge>
            </div>

            <div className="mt-4 space-y-3">
              {user.vehicles.length === 0 && (
                <p className="rounded-xl border border-dashed border-slate-200 px-4 py-6 text-center text-sm text-slate-400">
                  Добавьте автомобиль, чтобы бронировать места и проезжать через КПП.
                </p>
              )}
              {user.vehicles.map((vehicle) => (
                <div
                  key={vehicle.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
                >
                  <div className="flex items-center gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                      <Car size={18} />
                    </span>
                    <div>
                      <p className="font-mono text-base font-black text-slate-900">{vehicle.plate}</p>
                      <p className="text-xs text-slate-500">
                        {vehicle.brand} {vehicle.model ?? ""} · {vehicleTypeLabel[vehicle.vehicle_type]}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {vehicle.is_default && <Badge tone="green">Основной</Badge>}
                    <Button
                      size="sm"
                      variant="ghost"
                      className="text-rose-600"
                      onClick={() => remove(vehicle.id, vehicle.plate)}
                      disabled={busy}
                    >
                      <Trash2 size={15} /> Удалить
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-5">
            <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Plus size={18} className="text-brand-600" /> Добавить автомобиль
            </h3>
            <div className="mt-4 grid gap-3 md:grid-cols-2">
              <Field label="Госномер">
                <Input
                  placeholder="A123BC-7"
                  value={form.plate}
                  onChange={(event) => setForm({ ...form, plate: event.target.value })}
                />
              </Field>
              <Field label="Марка">
                <Input
                  placeholder="BMW"
                  value={form.brand}
                  onChange={(event) => setForm({ ...form, brand: event.target.value })}
                />
              </Field>
              <Field label="Модель">
                <Input
                  placeholder="320i"
                  value={form.model}
                  onChange={(event) => setForm({ ...form, model: event.target.value })}
                />
              </Field>
              <Field label="Тип транспортного средства">
                <Select
                  value={form.vehicle_type}
                  onChange={(event) =>
                    setForm({ ...form, vehicle_type: event.target.value as VehicleType })
                  }
                >
                  <option value="car">Легковой</option>
                  <option value="ev">Электромобиль</option>
                  <option value="moto">Мотоцикл</option>
                  <option value="truck">Грузовой</option>
                </Select>
              </Field>
            </div>
            <div className="mt-4 flex justify-end">
              <Button onClick={submit} disabled={busy || !form.plate || !form.brand}>
                {busy ? <Spinner /> : <Plus size={16} />} Добавить автомобиль
              </Button>
            </div>
          </Card>

          <Card className="p-5">
            <h3 className="text-base font-bold text-slate-900">Безопасность и доступ</h3>
            <div className="mt-3 grid gap-2 text-sm text-slate-600 sm:grid-cols-2">
              <p className="rounded-xl bg-slate-50 p-3">
                <span className="block text-xs font-semibold uppercase tracking-wide text-slate-400">Роль</span>
                {roleLabel}
              </p>
              <p className="rounded-xl bg-slate-50 p-3">
                <span className="block text-xs font-semibold uppercase tracking-wide text-slate-400">Статус</span>
                {user.is_active ? "Активна" : "Заблокирована"}
              </p>
            </div>
            <p className="mt-3 text-xs text-slate-400">
              Пароли хранятся в виде PBKDF2-хэша. В демо-версии смена пароля недоступна.
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default UI_UserProfile;

function InfoRow({
  icon,
  label,
  value,
}: {
  icon: ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-slate-100 pb-2 last:border-0">
      <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
        {icon} {label}
      </span>
      <span className="max-w-[60%] truncate text-right font-semibold text-slate-700">{value}</span>
    </div>
  );
}
