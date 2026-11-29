import { useCallback, useEffect, useMemo, useState } from "react";
import SearchBar from "../../components/common/SearchBar";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Modal from "../../components/common/Modal";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const ROLE_OPTIONS = [
  { value: "LIBRARIAN", label: "Librarian" },
  { value: "RECEPTION", label: "Reception" },
];

const FILTERS = [
  { key: "all", label: "All" },
  { key: "ADMIN", label: "Administrators" },
  { key: "LIBRARIAN", label: "Librarians" },
  { key: "RECEPTION", label: "Reception" },
  { key: "STUDENT", label: "Students" },
];

function UserManagement() {
  const [users, setUsers] = useState([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "LIBRARIAN" });
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadUsers = useCallback(async () => {
    const response = await api.get("/users");
    const rows = response.data.users ?? [];
    setUsers(rows);
    return rows;
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve()
      .then(() => loadUsers())
      .catch((err) => { if (active) setError(err.response?.data?.error || "User accounts could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadUsers]);

  const rows = useMemo(() => {
    const text = query.trim().toLowerCase();
    return users.filter((account) =>
      (filter === "all" || account.role === filter) &&
      (!text || account.full_name.toLowerCase().includes(text) || account.email.toLowerCase().includes(text))
    );
  }, [users, query, filter]);

  const openForm = () => {
    setForm({ full_name: "", email: "", password: "", role: "LIBRARIAN" });
    setErrors({});
    setError("");
    setFormOpen(true);
  };

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((previous) => ({ ...previous, [name]: value }));
    setErrors((previous) => ({ ...previous, [name]: "" }));
  };

  const handleCreate = async () => {
    const found = {};
    if (form.full_name.trim().length < 2) found.full_name = "Enter the staff member's full name.";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) found.email = "Enter a valid email address.";
    if (form.password.length < 12) found.password = "Password must contain at least 12 characters.";
    setErrors(found);
    if (Object.keys(found).length) return;

    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const response = await api.post("/users/staff", {
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        password: form.password,
        role: form.role,
      });
      setNotice(response.data.message || "Staff account created.");
      setFormOpen(false);
      await loadUsers();
    } catch (err) {
      setError(err.response?.data?.error || "Staff account could not be created.");
    } finally {
      setSubmitting(false);
    }
  };

  const toggleStatus = async (account) => {
    setError("");
    setNotice("");
    try {
      const response = await api.patch(`/users/${account.id}/status`, { is_active: !account.is_active });
      setUsers((previous) => previous.map((item) => item.id === account.id ? response.data.user : item));
      setNotice(response.data.message || "Account status updated.");
    } catch (err) {
      setError(err.response?.data?.error || "Account status could not be updated.");
    }
  };

  const columns = [
    { key: "full_name", header: "Name", render: (row) => <span className="font-medium">{row.full_name}</span> },
    { key: "email", header: "Email" },
    { key: "role", header: "Role", render: (row) => row.role },
    { key: "is_active", header: "Status", render: (row) => <Badge status={row.is_active ? "active" : "inactive"}>{row.is_active ? "Active" : "Inactive"}</Badge> },
    {
      key: "actions",
      header: "Action",
      render: (row) => row.role === "ADMIN" ? <span className="text-xs text-taupe">Administrator</span> : (
        <Button size="sm" variant={row.is_active ? "danger" : "gold"} onClick={() => toggleStatus(row)}>
          {row.is_active ? "Deactivate" : "Activate"}
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-4 rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="!text-cream text-3xl font-semibold">User Management</h1>
          <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
          <p className="text-sm text-cream/90">Create librarian and reception accounts and manage staff access.</p>
        </div>
        <Button variant="gold" size="lg" onClick={openForm}>Add Staff Account</Button>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap gap-2">
          {FILTERS.map((item) => (
            <button key={item.key} type="button" onClick={() => setFilter(item.key)} className={`rounded-full border px-4 py-1.5 text-sm font-medium transition ${filter === item.key ? "border-brass bg-cocoa text-gold-light shadow-brass" : "border-brass/40 bg-white/60 text-cocoa hover:bg-caramel/20"}`}>
              {item.label}
            </button>
          ))}
        </div>
        <div className="w-full md:max-w-xs">
          <SearchBar value={query} onChange={setQuery} placeholder="Search by name or email" />
        </div>
      </div>

      {loading ? <Loader message="Loading user accounts..." /> : <Table columns={columns} data={rows} emptyMessage="No accounts match your selection." />}

      <Modal
        isOpen={formOpen}
        onClose={() => { if (!submitting) setFormOpen(false); }}
        title="Create Staff Account"
        footer={
          <>
            <Button variant="secondary" disabled={submitting} onClick={() => setFormOpen(false)}>Cancel</Button>
            <Button variant="gold" loading={submitting} disabled={submitting} onClick={handleCreate}>Create Account</Button>
          </>
        }
      >
        <div className="space-y-4">
          <Input label="Full name" name="full_name" value={form.full_name} onChange={handleChange} error={errors.full_name} required />
          <Input label="Email address" name="email" type="email" value={form.email} onChange={handleChange} error={errors.email} required />
          <Input label="Initial password" name="password" type="password" value={form.password} onChange={handleChange} error={errors.password} helperText="At least 12 characters. Give the password to the staff member securely." required />
          <div>
            <label htmlFor="new-role" className="mb-1 block text-sm font-medium text-cocoa">Role</label>
            <select id="new-role" name="role" value={form.role} onChange={handleChange} className="input-field">
              {ROLE_OPTIONS.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
            </select>
          </div>
          <p className="rounded-lg border border-brass/40 bg-caramel/10 px-3 py-2 text-xs text-taupe">
            Staff accounts are created by an administrator only. Public registration cannot select a staff role.
          </p>
        </div>
      </Modal>
    </div>
  );
}

export default UserManagement;
