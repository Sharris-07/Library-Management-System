
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ROUTES } from "../utils/constants";

function ProtectedRoute({ allowedRoles = [] }) {
  const { user, isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  // Wait until the backend session check has finished.
  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p>Restoring your session...</p>
      </div>
    );
  }

  // Redirect visitors who are not logged in.
  if (!isAuthenticated) {
    return <Navigate to={ROUTES.LOGIN} state={{ from: location }} replace />;
  }

  // Redirect users who do not have permission for this page.
  if (allowedRoles.length > 0 && !user.hasRole(allowedRoles)) {
    return <Navigate to={user.getHomeRoute()} replace />;
  }

  return <Outlet />;
}

export default ProtectedRoute;
