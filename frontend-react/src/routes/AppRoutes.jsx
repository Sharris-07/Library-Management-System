
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ROLES, ROUTES } from "../utils/constants";
import ProtectedRoute from "./ProtectedRoute";
import DashboardLayout from "../components/layout/DashboardLayout";
import Login from "../Pages/auth/Login";
import Register from "../Pages/auth/Register";
import PlaceholderPage from "../Pages/common/PlaceholderPage";
import StudentDashboard from "../Pages/student/StudentDashboard";
import Catalogue from "../Pages/student/catalogue";
import History from "../Pages/student/History";
import Fines from "../Pages/student/Fines";
import StudentReservations from "../Pages/student/Reservations";
import StudentEntryBooking from "../Pages/student/EntryBooking";
import ReceptionDashboard from "../Pages/Reception/ReceptionDashboard";
import LibrarianDashboard from "../Pages/Librarian/LibrarianDashboard";
import ManageBooks from "../Pages/Librarian/ManageBooks";
import EntrySlots from "../Pages/Librarian/EntrySlots";
import IssueReturn from "../Pages/Librarian/IssueReturn";
import OverdueBooks from "../Pages/Librarian/OverdueBooks";
import Members from "../Pages/Librarian/Members";
import Reservations from "../Pages/Librarian/Reservations";
import AdminDashboard from "../Pages/Admin/AdminDashboard";
import UserManagement from "../Pages/Admin/UserManagement";
import LogsAndSettings from "../Pages/Admin/LogsAndSettings";

// Student pages
const STUDENT_PAGES = [
  {
    path: ROUTES.STUDENT_DASHBOARD,
    title: "Student Dashboard",
    element: <StudentDashboard />,
  },
  {
    path: ROUTES.STUDENT_CATALOGUE,
    title: "Book Catalogue",
    element: <Catalogue />,
  },
  {
    path: ROUTES.STUDENT_HISTORY,
    title: "Borrowing History",
    element: <History />,
  },
  {
    path: ROUTES.STUDENT_FINES,
    title: "Fines and Due Dates",
    element: <Fines />,
  },
  {
    path: ROUTES.STUDENT_RESERVATIONS,
    title: "My Reservations",
    element: <StudentReservations />,
  },
  {
    path: ROUTES.STUDENT_ENTRY_BOOKING,
    title: "Library Entry Booking",
    element: <StudentEntryBooking />,
  },
];

// Reception pages
const RECEPTION_PAGES = [
  {
    path: ROUTES.RECEPTION_DASHBOARD,
    title: "Reception Dashboard",
    element: <ReceptionDashboard />,
  },
];

// Librarian pages
const LIBRARIAN_PAGES = [
  {
    path: ROUTES.LIBRARIAN_DASHBOARD,
    title: "Librarian Dashboard",
    element: <LibrarianDashboard />,
  },
  {
    path: ROUTES.LIBRARIAN_BOOKS,
    title: "Manage Books",
    element: <ManageBooks />,
  },
  {
    path: ROUTES.LIBRARIAN_ENTRY_SLOTS,
    title: "Entry Slots",
    element: <EntrySlots />,
  },
  {
    path: ROUTES.LIBRARIAN_ISSUE_RETURN,
    title: "Issue and Return",
    element: <IssueReturn />,
  },
  {
    path: ROUTES.LIBRARIAN_RESERVATIONS,
    title: "Reservations",
    element: <Reservations />,
  },
  {
    path: ROUTES.LIBRARIAN_OVERDUE,
    title: "Overdue Books",
    element: <OverdueBooks />,
  },
  {
    path: ROUTES.LIBRARIAN_MEMBERS,
    title: "Members",
    element: <Members />,
  },
];

// Administrator pages
const ADMIN_PAGES = [
  {
    path: ROUTES.ADMIN_DASHBOARD,
    title: "Administrator Dashboard",
    element: <AdminDashboard />,
  },
  {
    path: ROUTES.ADMIN_USERS,
    title: "User Management",
    element: <UserManagement />,
  },
  {
    path: ROUTES.ADMIN_LOGS,
    title: "Activity Logs",
    element: <LogsAndSettings initialTab="logs" />,
  },
  {
    path: ROUTES.ADMIN_SETTINGS,
    title: "System Settings",
    element: <LogsAndSettings initialTab="settings" />,
  },
];

// Shared authenticated layout
function AuthenticatedLayout() {
  const { user, logout } = useAuth();

  return <DashboardLayout user={user} onLogout={logout} />;
}

// Redirect visitors from the root address.
function RootRedirect() {
  const { isAuthenticated, isLoading, user } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p>Restoring your session...</p>
      </div>
    );
  }

  return (
    <Navigate
      to={isAuthenticated ? user.getHomeRoute() : ROUTES.LOGIN}
      replace
    />
  );
}

// Create protected routes for each role.
function renderRoleRoutes(role, pages) {
  return (
    <Route key={role} element={<ProtectedRoute allowedRoles={[role]} />}>
      <Route element={<AuthenticatedLayout />}>
        {pages.map((page) => (
          <Route
            key={page.path}
            path={page.path}
            element={page.element ?? <PlaceholderPage title={page.title} />}
          />
        ))}
      </Route>
    </Route>
  );
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<RootRedirect />} />

      {/* Public pages */}
      <Route path={ROUTES.LOGIN} element={<Login />} />
      <Route path={ROUTES.REGISTER} element={<Register />} />

      {/* Protected pages */}
      {renderRoleRoutes(ROLES.STUDENT, STUDENT_PAGES)}
      {renderRoleRoutes(ROLES.RECEPTION, RECEPTION_PAGES)}
      {renderRoleRoutes(ROLES.LIBRARIAN, LIBRARIAN_PAGES)}
      {renderRoleRoutes(ROLES.ADMIN, ADMIN_PAGES)}

      {/* Unknown addresses */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default AppRoutes;
