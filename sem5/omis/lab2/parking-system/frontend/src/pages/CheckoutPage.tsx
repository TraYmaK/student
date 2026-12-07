import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, LoaderCircle } from "lucide-react";
import { Alert, Button, EmptyState, Field, Input, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { fmtMoney } from "../lib/format";
import type { Booking } from "../types";

function useHoldCountdown(target?: string | null) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  if (!target) return null;
  const secondsLeft = Math.max(0, Math.floor((new Date(target).getTime() - now) / 1000));
  return {
    minutes: Math.floor(secondsLeft / 60),
    seconds: secondsLeft % 60,
    expired: secondsLeft <= 0,
  };
}

export function UI_BookingPayment() {
  const { bookingId } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [booking, setBooking] = useState<Booking | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    card_number: "4111 1111 1111 1111",
    card_holder: user?.full_name?.toUpperCase() || "PARKFLOW DRIVER",
    expiry: "12/29",
    cvv: "123",
  });
  const countdown = useHoldCountdown(booking?.hold_expires_at);

  useEffect(() => {
    if (!bookingId) return;
    api.get<Booking>(`/api/bookings/${bookingId}`)
      .then(setBooking)
      .catch((err) => setError(err instanceof Error ? err.message : "Бронирование не найдено"))
      .finally(() => setLoading(false));
  }, [bookingId]);

  const durationHours = useMemo(() => {
    if (!booking) return 0;
    return Math.max(1, Math.ceil(
      (new Date(booking.end_time).getTime() - new Date(booking.start_time).getTime()) / 3600000
    ));
  }, [booking]);

  const pay = async () => {
    if (!booking) return;
    setBusy(true);
    setError("");
    try {
      await api.post<Booking>(`/api/bookings/${booking.id}/pay`, form);
      navigate(`/tickets/${booking.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Платёж не прошёл");
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!booking) return;
    setBusy(true);
    setError("");
    try {
      await api.post(`/api/bookings/${booking.id}/cancel`);
      navigate("/bookings");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось отменить бронь");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="flex min-h-[45vh] items-center justify-center"><Spinner className="h-8 w-8" /></div>;
  if (!booking) {
    return <EmptyState title="Бронирование не найдено" description={error} action={<Button onClick={() => navigate("/")}>В каталог</Button>} />;
  }
  if (["confirmed", "active", "completed"].includes(booking.status)) {
    return <EmptyState title="Бронь уже оплачена" description={`Бронирование ${booking.code} уже подтверждено.`} action={<Button onClick={() => navigate(`/tickets/${booking.id}`)}>Открыть талон</Button>} />;
  }

  const expired = countdown?.expired || booking.status === "expired";
  const mapUrl = `/lots/${booking.lot_id}?start=${encodeURIComponent(booking.start_time.slice(0, 16))}&end=${encodeURIComponent(booking.end_time.slice(0, 16))}`;

  return (
    <div className="checkout-page">
      <div className="checkout-titlebar">
        <button type="button" onClick={() => navigate(mapUrl)} className="checkout-back">
          <ArrowLeft size={14} /> Назад к схеме
        </button>
        <b>Оплата бронирования</b>
        <span className={expired ? "hold-expired" : ""}>
          Холд: {countdown ? `${countdown.minutes}:${String(countdown.seconds).padStart(2, "0")} мин` : "15:00 мин"}
        </span>
      </div>

      {error && <div className="checkout-alert"><Alert tone="error" onClose={() => setError("")}>{error}</Alert></div>}
      {expired && (
        <div className="checkout-alert">
          <Alert tone="warning">Удержание истекло. Место будет освобождено; создайте бронь заново.</Alert>
        </div>
      )}

      <div className="checkout-card">
        <div className="checkout-summary">
          <div className="checkout-summary-row">
            <span>Парковочный комплекс:</span>
            <b>{booking.lot_name}</b>
          </div>
          <div className="checkout-summary-row">
            <span>Слот и автомобиль:</span>
            <b>Место {booking.spot_code} ({booking.plate})</b>
          </div>
          <div className="checkout-summary-row">
            <span>Время стоянки:</span>
            <b>{durationHours} {durationHours === 1 ? "час" : "часа"} ({new Date(booking.start_time).toLocaleTimeString("ru-RU", {hour:"2-digit",minute:"2-digit"})} – {new Date(booking.end_time).toLocaleTimeString("ru-RU", {hour:"2-digit",minute:"2-digit"})})</b>
          </div>
          <div className="checkout-summary-total">
            <b>Сумма к оплате:</b>
            <strong>{fmtMoney(booking.total_amount, booking.currency)}</strong>
          </div>
        </div>

        <form className="checkout-form" onSubmit={(event) => { event.preventDefault(); pay(); }}>
          <Field label="Номер банковской карты">
            <Input
              className="checkout-input font-mono"
              inputMode="numeric"
              autoComplete="cc-number"
              value={form.card_number}
              onChange={(event) => setForm({ ...form, card_number: event.target.value })}
              required
            />
          </Field>
          <input type="hidden" name="card_holder" value={form.card_holder} />
          <div className="grid grid-cols-2 gap-3">
            <Field label="Срок действия">
              <Input
                className="checkout-input text-center"
                autoComplete="cc-exp"
                value={form.expiry}
                onChange={(event) => setForm({ ...form, expiry: event.target.value })}
                required
              />
            </Field>
            <Field label="CVC / CVV">
              <Input
                className="checkout-input text-center"
                type="password"
                autoComplete="cc-csc"
                value={form.cvv}
                onChange={(event) => setForm({ ...form, cvv: event.target.value })}
                required
              />
            </Field>
          </div>
          <div className="checkout-actions">
            <Button type="submit" className="checkout-pay" disabled={busy || expired}>
              {busy ? <LoaderCircle className="animate-spin" size={15} /> : null}
              Оплатить {fmtMoney(booking.total_amount, booking.currency)}
            </Button>
            <Button type="button" variant="secondary" className="checkout-cancel" onClick={cancel} disabled={busy}>
              Отмена
            </Button>
          </div>
          <p className="checkout-disclaimer">
            Демо-эквайринг: 4111 1111 1111 1111 · 12/29 · CVV 123. Реквизиты карты не сохраняются.
          </p>
        </form>
      </div>
    </div>
  );
}

export default UI_BookingPayment;
