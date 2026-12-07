import { Navigate, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";
import { AppInjector } from "./components/BookingUI";
import { ProtectedRoute } from "./components/ProtectedRoute";
import AdminPage from "./pages/AdminPage";
import BookingsPage from "./pages/BookingsPage";
import CatalogPage from "./pages/CatalogPage";
import CheckoutPage from "./pages/CheckoutPage";
import LoginPage from "./pages/LoginPage";
import OperatorPage from "./pages/OperatorPage";
import ParkingMapPage from "./pages/ParkingMapPage";
import ProfilePage from "./pages/ProfilePage";
import TicketPage from "./pages/TicketPage";
import type { Role } from "./types";

const appInjector = new AppInjector().configure();
const BookingShellUI = appInjector.getBookingUI();

function Shell({
  roles,
  title,
  backTo,
  publicPage,
  children,
}: {
  roles?: Role[];
  title: string;
  backTo?: string;
  publicPage?: boolean;
  children: ReactNode;
}) {
  const page = <BookingShellUI title={title} backTo={backTo}>{children}</BookingShellUI>;
  if (publicPage) return page;
  return (
    <ProtectedRoute roles={roles}>
      {page}
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route
        path="/"
        element={
          <Shell title="Поиск парковочных мест" publicPage>
            <CatalogPage />
          </Shell>
        }
      />
      <Route
        path="/lots/:lotId"
        element={
          <Shell title="Схема парковки" backTo="/" publicPage>
            <ParkingMapPage />
          </Shell>
        }
      />
      <Route
        path="/checkout/:bookingId"
        element={
          <Shell title="Оплата бронирования" roles={["driver", "admin"]} backTo="/">
            <CheckoutPage />
          </Shell>
        }
      />
      <Route
        path="/tickets/:bookingId"
        element={
          <Shell title="Электронный парковочный талон" roles={["driver", "admin"]} backTo="/bookings">
            <TicketPage />
          </Shell>
        }
      />
      <Route
        path="/bookings"
        element={
          <Shell title="Мои бронирования" roles={["driver", "admin"]}>
            <BookingsPage />
          </Shell>
        }
      />
      <Route
        path="/profile"
        element={
          <Shell title="Профиль пользователя">
            <ProfilePage />
          </Shell>
        }
      />
      <Route
        path="/operator"
        element={
          <Shell title="АРМ оператора КПП" roles={["operator", "admin"]}>
            <OperatorPage />
          </Shell>
        }
      />
      <Route
        path="/admin"
        element={
          <Shell title="Администрирование системы" roles={["admin"]}>
            <AdminPage />
          </Shell>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
