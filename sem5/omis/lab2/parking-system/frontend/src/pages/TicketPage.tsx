import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { QRCodeSVG } from "qrcode.react";
import { CheckCircle2, LoaderCircle, QrCode } from "lucide-react";
import { Alert, Button, EmptyState, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { fmtDateTime, fmtMoney } from "../lib/format";
import type { AccessResult, Booking } from "../types";

export function UI_ElectronicTicket() {
  const { bookingId } = useParams();
  const navigate = useNavigate();
  const [booking, setBooking] = useState<Booking | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [simBusy, setSimBusy] = useState(false);
  const [simResult, setSimResult] = useState<AccessResult | null>(null);

  useEffect(() => {
    if (!bookingId) return;
    api.get<Booking>(`/api/bookings/${bookingId}`)
      .then(setBooking)
      .catch((err) => setError(err instanceof Error ? err.message : "Талон не найден"))
      .finally(() => setLoading(false));
  }, [bookingId]);

  const simulate = async (direction: "entry" | "exit") => {
    if (!booking) return;
    setSimBusy(true);
    setError("");
    setSimResult(null);
    try {
      const result = await api.post<AccessResult>(`/api/access/${direction}`, {
        qr_token: booking.qr_token,
        plate: booking.plate,
      });
      setSimResult(result);
      setBooking(await api.get<Booking>(`/api/bookings/${booking.id}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось выполнить демонстрацию проезда");
    } finally {
      setSimBusy(false);
    }
  };

  if (loading) return <div className="flex min-h-[45vh] items-center justify-center"><Spinner className="h-8 w-8" /></div>;
  if (!booking) return <EmptyState title="Талон не найден" description={error} action={<Button onClick={() => navigate("/bookings")}>Мои брони</Button>} />;
  if (booking.status === "pending_payment") {
    return <EmptyState title="Бронь ещё не оплачена" description="Талон создаётся после подтверждения оплаты." action={<Button onClick={() => navigate(`/checkout/${booking.id}`)}>Перейти к оплате</Button>} />;
  }

  const qrValue = booking.qr_token || booking.code;

  return (
    <div className="ticket-page">
      {error && <div className="mb-3"><Alert tone="error" onClose={() => setError("")}>{error}</Alert></div>}
      <section className="ticket-panel">
        <div className="ticket-success-banner">
          <div className="ticket-success-icon"><CheckCircle2 size={26} /></div>
          <h1>Бронирование успешно оплачено!</h1>
          <p>Талон № {booking.code} сформирован и зарегистрирован для проезда через шлагбаум</p>
        </div>
        <div className="ticket-qr-wrap">
          <div className="ticket-qr">
            <QRCodeSVG value={qrValue} size={188} level="M" includeMargin />
          </div>
        </div>
        <div className="ticket-details">
          <div><span>Автомобиль:</span><b>{booking.plate}</b></div>
          <div><span>Парковочное место:</span><b>{booking.lot_name} · {booking.spot_code}</b></div>
          <div><span>Период действия:</span><b>{fmtDateTime(booking.start_time)} — {fmtDateTime(booking.end_time)}</b></div>
          <div><span>Стоимость:</span><b>{fmtMoney(booking.total_amount, booking.currency)}</b></div>
          <p><b>Памятка:</b> На въезде камера КПП распознает госномер автоматически. Если номер не распознан, приложите этот экран с QR-кодом к сканеру стойки.</p>
          <small>Уникальный идентификатор: <code>{qrValue}</code></small>
        </div>
        <div className="ticket-actions">
          <Button className="ticket-home" onClick={() => navigate("/")}>Вернуться в главное меню</Button>
          <Button variant="secondary" className="ticket-save" onClick={() => window.print()}>Сохранить PDF</Button>
        </div>
      </section>

      <details className="ticket-demo-access">
        <summary><QrCode size={14} /> Демонстрация КПП (ANPR / QR)</summary>
        <p>Симуляция проверяет право въезда или выезда в тестовой системе.</p>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => simulate("entry")} disabled={simBusy}>
            {simBusy ? <LoaderCircle className="animate-spin" size={14} /> : null} Симулировать въезд
          </Button>
          <Button size="sm" variant="secondary" onClick={() => simulate("exit")} disabled={simBusy}>Симулировать выезд</Button>
        </div>
        {simResult && <div className="mt-3"><Alert tone={simResult.allowed ? "success" : "warning"}>{simResult.message}{simResult.amount_due > 0 ? ` К оплате: ${fmtMoney(simResult.amount_due)}` : ""}</Alert></div>}
      </details>
    </div>
  );
}

export default UI_ElectronicTicket;
