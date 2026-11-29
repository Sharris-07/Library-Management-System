
import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { ROUTES } from "../../utils/constants";
import AuthBackground from "../../components/layout/AuthBackground";
import api from "../../utils/api";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function Login() {
  const { login, isAuthenticated, isLoading, user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [form, setForm] = useState({
    email: "",
    password: "",
  });

  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p>Checking your session...</p>
      </div>
    );
  }

  if (isAuthenticated) {
    return <Navigate to={user.getHomeRoute()} replace />;
  }

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));

    setErrors((previous) => ({
      ...previous,
      [name]: "",
    }));
  };

  const validate = () => {
    const found = {};

    if (!form.email.trim()) {
      found.email = "Email address is required.";
    } else if (!EMAIL_PATTERN.test(form.email)) {
      found.email = "Enter a valid email address.";
    }

    if (!form.password) {
      found.password = "Password is required.";
    }

    return found;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setServerError("");

    const found = validate();
    setErrors(found);

    if (Object.keys(found).length > 0) return;

    setSubmitting(true);

    try {
      const response = await api.post("/auth/login", {
        email: form.email.trim(),
        password: form.password,
      });

      const loggedInUser = login(response.data.user);

      const destination =
        location.state?.from?.pathname ??
        loggedInUser.getHomeRoute();

      navigate(destination, { replace: true });
    } catch (error) {
      setServerError(
        error.response?.data?.error ||
        "Login failed. Please check your details and try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthBackground>
      <div className="w-full rounded-2xl border border-brass/60 bg-cream/90 p-8 shadow-brass backdrop-blur-md">
        <h2 className="text-3xl font-semibold">Welcome back</h2>

        <p className="mb-6 mt-1 text-sm text-taupe">
          Log in to continue to your library account.
        </p>

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <Input
            label="Email address"
            name="email"
            type="email"
            placeholder="name@college.edu"
            value={form.email}
            onChange={handleChange}
            error={errors.email}
            autoComplete="email"
            required
          />

          <Input
            label="Password"
            name="password"
            type="password"
            placeholder="Enter your password"
            value={form.password}
            onChange={handleChange}
            error={errors.password}
            autoComplete="current-password"
            required
          />

          {serverError && (
            <p className="rounded-lg bg-red-100 px-3 py-2 text-sm text-red-800">
              {serverError}
            </p>
          )}

          <Button
            type="submit"
            variant="gold"
            size="lg"
            fullWidth
            loading={submitting}
          >
            Log in
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-taupe">
          New to the library?{" "}
          <Link
            to={ROUTES.REGISTER}
            className="font-semibold text-brass-dark hover:text-cocoa"
          >
            Create an account
          </Link>
        </p>
      </div>
    </AuthBackground>
  );
}

export default Login;
