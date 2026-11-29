
import { useCallback, useEffect, useMemo, useState } from "react";
import { AuthContext } from "./AuthContext";
import User from "../models/User";
import api from "../utils/api";

function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  // Restore the authenticated user from the Flask session.
  useEffect(() => {
    let active = true;

    const restoreSession = async () => {
      try {
        const response = await api.get("/auth/me");

        if (active) {
          setUser(new User(response.data.user));
        }
      } catch {
        if (active) {
          setUser(null);
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    };

    restoreSession();

    return () => {
      active = false;
    };
  }, []);

  // Save the user returned by the backend after login.
  const login = useCallback((userData) => {
    const loggedInUser = new User(userData);
    setUser(loggedInUser);
    return loggedInUser;
  }, []);

  // End the backend session and clear frontend authentication state.
  const logout = useCallback(async () => {
    try {
      await api.post("/auth/logout");
    } finally {
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isLoading,
      login,
      logout,
    }),
    [user, isLoading, login, logout]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export default AuthProvider;
