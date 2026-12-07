export type Role = "driver" | "operator" | "admin";
export type VehicleType = "car" | "moto" | "ev" | "truck";
export type SpotType = "standard" | "disabled" | "ev";
export type SpotStatus = "free" | "occupied" | "reserved" | "maintenance";
export type BookingStatus =
  | "pending_payment"
  | "confirmed"
  | "active"
  | "completed"
  | "cancelled"
  | "expired";
export type SessionStatus = "open" | "closed";
export type PaymentStatus = "pending" | "succeeded" | "failed" | "refunded";
export type PaymentType = "hold" | "charge" | "refund" | "overtime" | "charging" | "subscription";
export type GateDirection = "entry" | "exit";
export type GateStatus = "closed" | "open" | "error";
export type ViolationStatus = "open" | "resolved";
export type PricingStrategy = "base" | "dynamic";
export type ContractStatus = "active" | "expired" | "suspended";

export interface Vehicle {
  id: number;
  plate: string;
  brand: string;
  model?: string | null;
  vehicle_type: VehicleType;
  is_default: boolean;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone?: string | null;
  role: Role;
  is_active: boolean;
  created_at: string;
  vehicles: Vehicle[];
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Tariff {
  id: number;
  name: string;
  base_hourly_rate: number;
  overtime_hourly_rate: number;
  min_billing_minutes: number;
  max_daily_rate?: number | null;
  ev_kwh_rate: number;
  currency: string;
  dynamic_occupancy_threshold: number;
  dynamic_occupancy_multiplier: number;
  dynamic_peak_multiplier: number;
  dynamic_weather_multiplier: number;
}

export interface ParkingLot {
  id: number;
  name: string;
  address: string;
  description?: string | null;
  floors: number;
  latitude?: number | null;
  longitude?: number | null;
  pricing_strategy: PricingStrategy;
  is_active: boolean;
  tariff?: Tariff | null;
  total_spots: number;
  free_spots: number;
  hourly_rate?: number | null;
  distance_km?: number | null;
}

export interface ParkingSpot {
  id: number;
  code: string;
  spot_type: SpotType;
  status: SpotStatus;
  physical_status: SpotStatus;
  price_multiplier: number;
  has_charger: boolean;
  charger_power_kw?: number | null;
  sensor_online: boolean;
  row: number;
  col: number;
}

export interface ParkingZone {
  id: number;
  name: string;
  floor: number;
  description?: string | null;
  spots: ParkingSpot[];
}

export interface LotMap {
  lot: ParkingLot;
  zones: ParkingZone[];
  from_time: string;
  to_time: string;
  occupancy: number;
}

export interface SpotQuote {
  spot_id: number;
  spot_code: string;
  lot_id: number;
  duration_minutes: number;
  base_amount: number;
  total_amount: number;
  multiplier: number;
  currency: string;
  available: boolean;
}

export interface Booking {
  id: number;
  code: string;
  status: BookingStatus;
  spot_id: number;
  spot_code: string;
  zone_name: string;
  lot_id: number;
  lot_name: string;
  lot_address: string;
  vehicle_id: number;
  plate: string;
  vehicle_label: string;
  start_time: string;
  end_time: string;
  hold_expires_at?: string | null;
  base_amount: number;
  total_amount: number;
  paid_amount: number;
  qr_token?: string | null;
  currency: string;
  session_id?: number | null;
  created_at: string;
}

export interface ParkingSession {
  id: number;
  booking_id?: number | null;
  booking_code?: string | null;
  spot_id: number;
  spot_code: string;
  lot_id: number;
  lot_name: string;
  plate?: string | null;
  entry_time: string;
  exit_time?: string | null;
  status: SessionStatus;
  amount: number;
  overtime_amount: number;
  charging_kwh: number;
  charging_amount: number;
  payment_status: PaymentStatus;
  currency: string;
}

export interface AccessResult {
  allowed: boolean;
  reason: string;
  barrier: string;
  amount_due: number;
  access_type?: string | null;
  plate?: string | null;
  session?: ParkingSession | null;
  booking?: Booking | null;
  message: string;
}

export interface Gate {
  id: number;
  name: string;
  direction: GateDirection;
  status: GateStatus;
  is_online: boolean;
  last_plate?: string | null;
  last_action_at?: string | null;
  lot_id: number;
}

export interface SpotCounts {
  total: number;
  free: number;
  occupied: number;
  reserved: number;
  maintenance: number;
}

export interface Violation {
  id: number;
  spot_id?: number | null;
  spot_code?: string | null;
  session_id?: number | null;
  plate?: string | null;
  violation_type: string;
  description?: string | null;
  fine_amount: number;
  status: ViolationStatus;
  created_at: string;
}

export interface OperatorOverview {
  lot_id: number;
  lot_name: string;
  gates: Gate[];
  spot_counts: SpotCounts;
  occupancy: number;
  active_sessions: ParkingSession[];
  violations: Violation[];
}

export interface Payment {
  id: number;
  user_id?: number | null;
  booking_id?: number | null;
  session_id?: number | null;
  amount: number;
  payment_type: PaymentType;
  status: PaymentStatus;
  provider_ref?: string | null;
  description?: string | null;
  created_at: string;
}

export interface DailyRevenue {
  date: string;
  revenue: number;
  bookings: number;
}

export interface LotAnalytics {
  lot_id: number;
  lot_name: string;
  revenue: number;
  bookings: number;
  occupancy: number;
}

export interface Analytics {
  from_time: string;
  to_time: string;
  total_revenue: number;
  total_bookings: number;
  active_sessions: number;
  average_occupancy: number;
  daily: DailyRevenue[];
  by_lot: LotAnalytics[];
  currency: string;
}

export interface CorporateContract {
  id: number;
  organization: string;
  contact_email?: string | null;
  quota: number;
  allowed_plates: string[];
  valid_from: string;
  valid_to: string;
  monthly_fee: number;
  status: ContractStatus;
}

export interface UserAdmin extends User {
  vehicles_count: number;
  bookings_count: number;
}
