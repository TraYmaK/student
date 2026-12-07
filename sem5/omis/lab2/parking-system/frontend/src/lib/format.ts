import type { BookingStatus, PaymentType, SpotStatus, VehicleType } from "../types";

export function clsx(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

export function fmtMoney(value: number | null | undefined, currency = "BYN"): string {
  const amount = Number(value ?? 0);
  return new Intl.NumberFormat("ru-RU", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount) + ` ${currency}`;
}

export function fmtNumber(value: number | null | undefined, digits = 0): string {
  return new Intl.NumberFormat("ru-RU", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Number(value ?? 0));
}

export function fmtDateTime(value?: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function fmtTime(value?: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("ru-RU", { hour: "2-digit", minute: "2-digit" }).format(
    new Date(value)
  );
}

export function fmtDate(value?: string | null): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(new Date(value));
}

export function fmtDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (hours && rest) return `${hours} ч ${rest} мин`;
  if (hours) return `${hours} ч`;
  return `${rest} мин`;
}

export function toLocalInput(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

export function fromLocalInput(value: string): string {
  return new Date(value).toISOString();
}

export function defaultInterval(): { start: string; end: string } {
  const start = new Date();
  start.setMinutes(Math.ceil(start.getMinutes() / 15) * 15, 0, 0);
  const end = new Date(start.getTime() + 2 * 60 * 60 * 1000);
  return { start: toLocalInput(start), end: toLocalInput(end) };
}

export const spotStatusLabel: Record<SpotStatus, string> = {
  free: "Свободно",
  occupied: "Занято",
  reserved: "Забронировано",
  maintenance: "Обслуживание",
};

export const spotStatusClass: Record<SpotStatus, string> = {
  free: "bg-emerald-50 text-emerald-700 border-emerald-200",
  occupied: "bg-rose-50 text-rose-700 border-rose-200",
  reserved: "bg-amber-50 text-amber-700 border-amber-200",
  maintenance: "bg-slate-100 text-slate-500 border-slate-200",
};

export const bookingStatusLabel: Record<BookingStatus, string> = {
  pending_payment: "Ожидает оплаты",
  confirmed: "Подтверждена",
  active: "Активная сессия",
  completed: "Завершена",
  cancelled: "Отменена",
  expired: "Истекла",
};

export const bookingStatusClass: Record<BookingStatus, string> = {
  pending_payment: "bg-amber-50 text-amber-700 border-amber-200",
  confirmed: "bg-brand-50 text-brand-700 border-brand-200",
  active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  completed: "bg-slate-100 text-slate-600 border-slate-200",
  cancelled: "bg-rose-50 text-rose-700 border-rose-200",
  expired: "bg-slate-100 text-slate-500 border-slate-200",
};

export const vehicleTypeLabel: Record<VehicleType, string> = {
  car: "Легковой",
  moto: "Мотоцикл",
  ev: "Электромобиль",
  truck: "Грузовой",
};

export const paymentTypeLabel: Record<PaymentType, string> = {
  hold: "Холд",
  charge: "Оплата",
  refund: "Возврат",
  overtime: "Овертайм",
  charging: "Зарядка",
  subscription: "Абонемент",
};
