import { useEffect, useMemo, useState } from "react";
import SearchBar from "../../components/common/SearchBar";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { BORROW_POLICY } from "../../utils/constants";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function actionCategory(action) {
  if (action.includes("LOGIN") || action.includes("USER_")) return "Account";
  if (action.includes("PAYMENT") || action.includes("FINE")) return "Payment";
  if (action.includes("BOOK_ISSUED")) return "Issued";
  if (action.includes("BOOK_RETURNED")) return "Returned";
  if (action.includes("ENTRY_BOOKING")) return "Booking";
  if (action.includes("RESERVATION") || action.includes("BOOK_RESERVED")) return "Reservation";
  if (action.includes("BOOK_CREATED") || action.includes("BOOK_COPY")) return "Catalogue";
  if (action.includes("SETTING")) return "Settings";
  return "Other";
}

const ACTION_FILTERS = ["All", "Issued", "Returned", "Payment", "Catalogue", "Account", "Booking", "Reservation", "Settings", "Other"];

const ACTION_BADGE = {
  Issued: "borrowed",
  Returned: "returned",
  Payment: "paid",
  Catalogue: "active",
  Account: "inactive",
  Settings: "default",
  Other: "default",
  Booking: "default",
  Reservation: "reserved",
};

const LOG_COLUMNS = [
  { key: "time", header: "Time" },
  { key: "user", header: "User", render: (row) => <span className="font-medium">{row.user}</span> },
  { key: "action", header: "Action", render: (row) => <Badge status={ACTION_BADGE[row.action]}>{row.action}</Badge> },
  { key: "detail", header: "Details" },
];

function LogsAndSettings({ initialTab = "logs" }) {
  const [tab, setTab] = useState(initialTab);
  const [query, setQuery] = useState("");
  const [actionFilter, setActionFilter] = useState("All");
  const [logs, setLogs] = useState([]);
  const [logsLoading, setLogsLoading] = useState(false);
  const [logsError, setLogsError] = useState("");

  const [settings, setSettings] = useState({
    loanDays: String(BORROW_POLICY.LOAN_DAYS),
    finePerDay: String(BORROW_POLICY.FINE_PER_DAY),
  });
  const [errors, setErrors] = useState({});
  const [saved, setSaved] = useState(false);
  const [settingsLoading, setSettingsLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [settingsError, setSettingsError] = useState("");

  useEffect(() => {
    if (tab !== "logs") return undefined;
    let active = true;
    Promise.resolve().then(() => {
      setLogsLoading(true);
      setLogsError("");
      return api.get("/audit-logs?limit=100");
    })
      .then((response) => { if (active) setLogs(response.data.logs ?? []); })
      .catch((requestError) => { if (active) setLogsError(requestError.response?.data?.error || "Audit logs could not be loaded."); })
      .finally(() => { if (active) setLogsLoading(false); });
    return () => { active = false; };
  }, [tab]);

  const rows = useMemo(() => {
    const text = query.trim().toLowerCase();
    return logs.map((entry) => ({
      id: entry.id,
      time: formatDate(entry.occurred_at),
      user: entry.actor_user_id ? "User #" + entry.actor_user_id.slice(-6) : "System",
      action: actionCategory(entry.action),
      detail: entry.action.replaceAll("_", " ") + " · " + entry.entity_type + " #" + String(entry.entity_id).slice(-6),
    })).filter((entry) =>
      (actionFilter === "All" || entry.action === actionFilter) &&
      (!text || entry.user.toLowerCase().includes(text) || entry.detail.toLowerCase().includes(text))
    );
  }, [logs, query, actionFilter]);

  useEffect(() => {
    if (tab !== "settings") return undefined;
    let active = true;
    Promise.resolve().then(() => {
      setSettingsLoading(true);
      setSettingsError("");
      return api.get("/system-settings");
    })
      .then((response) => {
        if (!active) return;
        const values = response.data.settings;
        setSettings({ loanDays: String(values.loan_period_days), finePerDay: (values.fine_daily_rate_cents / 100).toFixed(2) });
      })
      .catch((requestError) => { if (active) setSettingsError(requestError.response?.data?.error || "System settings could not be loaded."); })
      .finally(() => { if (active) setSettingsLoading(false); });
    return () => { active = false; };
  }, [tab]);
  const handleChange = (event) => {
    const { name, value } = event.target;
    setSettings((previous) => ({ ...previous, [name]: value }));
    setErrors((previous) => ({ ...previous, [name]: "" }));
    setSaved(false);
  };

  const handleSave = async (event) => {
    event.preventDefault();
    const found = {};
    const loanDays = Number(settings.loanDays);
    const finePerDay = Number(settings.finePerDay);
    if (!Number.isInteger(loanDays) || loanDays < 1 || loanDays > 90) found.loanDays = "Enter a whole number from 1 to 90.";
    if (!Number.isFinite(finePerDay) || finePerDay < 0 || finePerDay > 100) found.finePerDay = "Enter an amount from €0.00 to €100.00.";
    setErrors(found); setSaved(false); setSettingsError("");
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      const response = await api.put("/system-settings", { loan_period_days: loanDays, fine_daily_rate_cents: Math.round(finePerDay * 100) });
      setSettings((previous) => ({ ...previous, loanDays: String(response.data.settings.loan_period_days), finePerDay: (response.data.settings.fine_daily_rate_cents / 100).toFixed(2) }));
      setSaved(true);
    } catch (requestError) {
      setSettingsError(requestError.response?.data?.error || "System settings could not be saved.");
    } finally { setSaving(false); }
  };

  const tabClass = (name) =>
    `rounded-full border px-5 py-2 text-sm font-medium transition ${
      tab === name ? "border-brass bg-cocoa text-gold-light shadow-brass" : "border-brass/40 bg-white/60 text-cocoa hover:bg-caramel/20"
    }`;

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Logs and Settings</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Review system activity and configure the borrowing policy.</p>
      </section>

      <div className="flex gap-2">
        <button type="button" className={tabClass("logs")} onClick={() => setTab("logs")}>Activity Logs</button>
        <button type="button" className={tabClass("settings")} onClick={() => setTab("settings")}>System Settings</button>
      </div>

      {tab === "logs" ? (
        <div className="space-y-4">
          {logsError && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{logsError}</div>}
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div className="flex flex-wrap gap-2">
              {ACTION_FILTERS.map((name) => (
                <button
                  key={name}
                  type="button"
                  onClick={() => setActionFilter(name)}
                  className={`rounded-full border px-4 py-1.5 text-sm font-medium transition ${
                    actionFilter === name
                      ? "border-brass bg-cocoa text-gold-light shadow-brass"
                      : "border-brass/40 bg-white/60 text-cocoa hover:bg-caramel/20"
                  }`}
                >
                  {name}
                </button>
              ))}
            </div>
            <div className="w-full md:max-w-xs">
              <SearchBar value={query} onChange={setQuery} placeholder="Search by user or detail" />
            </div>
          </div>
          {logsLoading ? <Loader message="Loading audit records..." /> : <Table columns={LOG_COLUMNS} data={rows} emptyMessage="No recorded activity matches your selection." />}
          <p className="text-xs text-taupe">Showing up to 100 real audit events. User identifiers are shortened because the audit API does not expose personal account details.</p>
        </div>
      ) : (
        <form onSubmit={handleSave} noValidate className="card max-w-2xl space-y-4">
          <h2 className="text-xl font-semibold">Borrowing Policy</h2>
          {settingsError && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800">{settingsError}</div>}
          {settingsLoading ? <Loader message="Loading saved policy settings..." /> : <>
          <Input label="Loan period (days)" name="loanDays" type="number" min="1" value={settings.loanDays} onChange={handleChange} error={errors.loanDays} helperText="Number of days a book may be kept." />
          <Input label="Fine per overdue day" name="finePerDay" type="number" min="0" step="0.01" value={settings.finePerDay} onChange={handleChange} error={errors.finePerDay} helperText="Amount charged for each day a book is late." />
          <p className="rounded-lg bg-caramel/10 px-3 py-2 text-xs text-taupe">The maximum active-loan limit remains fixed at {BORROW_POLICY.MAX_ACTIVE_LOANS} books. Loan duration and daily fine rate are stored in the database and applied to new transactions.</p>

          {saved && (
            <p className="rounded-lg border border-green-300 bg-green-100 px-3 py-2 text-sm text-green-800">
              The settings were saved successfully.
            </p>
          )}

          <Button type="submit" variant="gold" size="lg" disabled={saving || settingsLoading} loading={saving}>Save Settings</Button>
          </>}
        </form>
      )}
    </div>
  );
}

export default LogsAndSettings;