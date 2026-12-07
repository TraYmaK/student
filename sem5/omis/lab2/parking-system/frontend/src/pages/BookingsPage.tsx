import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowRight,
  CalendarClock,
  CalendarX2,
  Clock3,
  CreditCard,
  MapPin,
  Plus,
  RefreshCw,
  Ticket,
  Timer,
} from "lucide-react";
import { PageHeader } from "../components/Layout";
import { Alert, Badge, Button, Card, EmptyState, Spinner } from "../components/ui";
import { api } from "../lib/api";
import {
  bookingStatusClass,
  bookingStatusLabel,
  clsx,
  fmtDateTime,
  fmtMoney,
} from "../lib/format";
import type { Booking, BookingStatus } from "../types";

type Filter = "all" | "active" | "upcoming" | "history";

export function UI_BookingHistory() {
  const navigate = useNavigate();
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [filter, setFilter] = useState<Filter>("all");

  const load = async () => {
    try {
      const data = await api.get<Booking[]>("/api/bookings/my");
      setBookings(data);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось загрузить брони");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const filtered = useMemo(() => {
    if (filter === "all") return bookings;
    if (filter === "active") return bookings.filter((item) => item.status === "active");
    if (filter === "upcoming")
      return bookings.filter((item) => ["pending_payment", "confirmed"].includes(item.status));
    return bookings.filter((item) => ["completed", "cancelled", "expired"].includes(item.status));
  }, [bookings, filter]);

  const cancel = async (booking: Booking) => {
    if (!window.confirm(`Отменить бронирование ${booking.code}?`)) return;
    setBusyId(booking.id);
    setError("");
    try {
      await api.post(`/api/bookings/${booking.id}/cancel`);
      setNotice(`Бронирование ${booking.code} отменено.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось отменить бронь");
    } finally {
      setBusyId(null);
    }
  };

  const extend = async (booking: Booking, hours: number) => {
    setBusyId(booking.id);
    setError("");
    try {
      const newEnd = new Date(new Date(booking.end_time).getTime() + hours * 3600 * 1000).toISOString();
      const updated = await api.post<Booking>(`/api/bookings/${booking.id}/extend`, {
        new_end_time: newEnd,
      });
      setNotice(
        `Бронь ${booking.code} продлена до ${fmtDateTime(updated.end_time)}. Доплата: ${fmtMoney(
          updated.total_amount - booking.total_amount,
          updated.currency
        )}.`
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось продлить бронь");
    } finally {
      setBusyId(null);
    }
  };

  const counts = useMemo(
    () => ({
      all: bookings.length,
      active: bookings.filter((item) => item.status === "active").length,
      upcoming: bookings.filter((item) => ["pending_payment", "confirmed"].includes(item.status)).length,
      history: bookings.filter((item) => ["completed", "cancelled", "expired"].includes(item.status))
        .length,
    }),
    [bookings]
  );

  return (
    <div>
      <PageHeader
        title="Мои бронирования"
        subtitle="Активные парковочные сессии, предстоящие брони и история завершённых поездок."
        actions={
          <>
            <Button variant="secondary" onClick={load}>
              <RefreshCw size={17} /> Обновить
            </Button>
            <Button onClick={() => navigate("/")}>
              <Plus size={17} /> Новая бронь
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

      <div className="mb-5 flex flex-wrap gap-2">
        {(
          [
            ["all", "Все", counts.all],
            ["active", "Активные", counts.active],
            ["upcoming", "Предстоящие", counts.upcoming],
            ["history", "История", counts.history],
          ] as Array<[Filter, string, number]>
        ).map(([value, label, count]) => (
          <button
            key={value}
            onClick={() => setFilter(value)}
            className={clsx(
              "rounded-xl border px-4 py-2 text-sm font-semibold transition",
              filter === value
                ? "border-brand-600 bg-brand-600 text-white shadow-sm"
                : "border-slate-200 bg-white text-slate-600 hover:border-brand-300"
            )}
          >
            {label} <span className={clsx("ml-1 text-xs", filter === value ? "text-brand-100" : "text-slate-400")}>{count}</span>
          </button>
        ))}
      </div>

      {loading ? (
        <div className="flex min-h-[40vh] items-center justify-center text-brand-600">
          <Spinner className="h-8 w-8" />
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          title="Броней пока нет"
          description="Выберите парковку в каталоге, укажите время и забронируйте место."
          action={<Button onClick={() => navigate("/")}>Перейти в каталог</Button>}
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {filtered.map((booking) => (
            <BookingCard
              key={booking.id}
              booking={booking}
              busy={busyId === booking.id}
              onPay={() => navigate(`/checkout/${booking.id}`)}
              onTicket={() => navigate(`/tickets/${booking.id}`)}
              onCancel={() => cancel(booking)}
              onExtend={(hours) => extend(booking, hours)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default UI_BookingHistory;

function BookingCard({
  booking,
  busy,
  onPay,
  onTicket,
  onCancel,
  onExtend,
}: {
  booking: Booking;
  busy: boolean;
  onPay: () => void;
  onTicket: () => void;
  onCancel: () => void;
  onExtend: (hours: number) => void;
}) {
  const canExtend = booking.status === "confirmed" || booking.status === "active";
  const canCancel = booking.status === "pending_payment" || booking.status === "confirmed";

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div>
          <p className="font-mono text-sm font-black text-slate-900">{booking.code}</p>
          <p className="mt-0.5 text-xs text-slate-400">
            создана {fmtDateTime(booking.created_at)}
          </p>
        </div>
        <Badge
          tone={
            booking.status === "active"
              ? "green"
              : booking.status === "confirmed"
              ? "blue"
              : booking.status === "pending_payment"
              ? "amber"
              : booking.status === "cancelled"
              ? "rose"
              : "slate"
          }
        >
          {bookingStatusLabel[booking.status]}
        </Badge>
      </div>

      <div className="grid gap-3 p-5 sm:grid-cols-2">
        <div>
          <p className="flex items-center gap-1.5 text-sm font-bold text-slate-800">
            <MapPin size={14} className="text-brand-600" /> {booking.lot_name}
          </p>
          <p className="mt-0.5 pl-5 text-xs text-slate-400">{booking.lot_address}</p>
        </div>
        <div className="sm:text-right">
          <p className="text-xs text-slate-400">Место</p>
          <p className="text-xl font-black text-brand-700">{booking.spot_code}</p>
        </div>
        <div>
          <p className="flex items-center gap-1.5 text-xs text-slate-400">
            <CalendarClock size={13} /> Интервал
          </p>
          <p className="mt-0.5 text-sm font-semibold text-slate-700">
            {fmtDateTime(booking.start_time)} — {fmtDateTime(booking.end_time)}
          </p>
        </div>
        <div className="sm:text-right">
          <p className="text-xs text-slate-400">Стоимость</p>
          <p className="text-lg font-black text-slate-900">{fmtMoney(booking.total_amount, booking.currency)}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 bg-slate-50/60 px-5 py-3">
        {booking.status === "pending_payment" && (
          <Button size="sm" onClick={onPay}>
            <CreditCard size={15} /> Оплатить
          </Button>
        )}
        {["confirmed", "active", "completed"].includes(booking.status) && (
          <Button size="sm" variant="secondary" onClick={onTicket}>
            <Ticket size={15} /> Талон
          </Button>
        )}
        {canExtend && (
          <>
            <Button size="sm" variant="secondary" onClick={() => onExtend(1)} disabled={busy}>
              <Timer size={15} /> +1 час
            </Button>
            <Button size="sm" variant="secondary" onClick={() => onExtend(2)} disabled={busy}>
              <Timer size={15} /> +2 часа
            </Button>
          </>
        )}
        {canCancel && (
          <Button size="sm" variant="ghost" onClick={onCancel} disabled={busy} className="ml-auto text-rose-600">
            <CalendarX2 size={15} /> Отменить
          </Button>
        )}
        {booking.status === "active" && (
          <span className="ml-auto flex items-center gap-1.5 text-xs font-semibold text-emerald-600">
            <Clock3 size={14} /> автомобиль на парковке
          </span>
        )}
      </div>
    </Card>
  );
}
