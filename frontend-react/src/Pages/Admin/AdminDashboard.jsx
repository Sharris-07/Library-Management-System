import { useEffect, useMemo, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const MONTH_COUNT = 6;

function monthKey(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function readableAction(action) {
  return String(action || "SYSTEM_EVENT").replaceAll("_", " ").toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function AdminDashboard() {
  const { user } = useAuth();
  const [dashboard, setDashboard] = useState({
    users: [], books: [], loans: [], fines: [], logs: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadDashboard() {
      setLoading(true);
      setError("");
      try {
        const [usersResponse, loansResponse, finesResponse, logsResponse] = await Promise.all([
          api.get("/users"),
          api.get("/loans"),
          api.get("/fines"),
          api.get("/audit-logs?limit=8"),
        ]);

        const books = [];
        let offset = 0;
        while (true) {
          const response = await api.get("/books", { params: { limit: 100, offset } });
          const page = response.data.books ?? [];
          books.push(...page);
          if (page.length < 100) break;
          offset += page.length;
          if (offset >= 10000) break;
        }

        if (active) {
          setDashboard({
            users: usersResponse.data.users ?? [],
            books,
            loans: loansResponse.data.loans ?? [],
            fines: finesResponse.data.fines ?? [],
            logs: logsResponse.data.logs ?? [],
          });
        }
      } catch (requestError) {
        if (active) {
          setError(requestError.response?.data?.error || "Dashboard data could not be loaded. Check the backend connection and your administrator session.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadDashboard();
    return () => { active = false; };
  }, []);

  const students = dashboard.users.filter((account) => account.role === "STUDENT");
  const activeLoans = dashboard.loans.filter((loan) => loan.status === "ACTIVE");
  const outstandingCents = dashboard.fines
    .filter((fine) => ["UNPAID", "PARTIALLY_PAID"].includes(fine.status))
    .reduce((total, fine) => total + (fine.outstanding_amount_cents ?? 0), 0);

  const monthlyBorrowing = useMemo(() => {
    const now = new Date();
    const months = [];
    for (let index = MONTH_COUNT - 1; index >= 0; index -= 1) {
      const date = new Date(now.getFullYear(), now.getMonth() - index, 1);
      months.push({
        key: monthKey(date),
        month: date.toLocaleString(undefined, { month: "short" }),
        value: 0,
      });
    }
    const lookup = new Map(months.map((month) => [month.key, month]));
    dashboard.loans.forEach((loan) => {
      if (!loan.borrowed_at) return;
      const month = lookup.get(monthKey(new Date(loan.borrowed_at)));
      if (month) month.value += 1;
    });
    return months;
  }, [dashboard.loans]);

  const catalogueCategories = useMemo(() => {
    const counts = new Map();
    dashboard.books.forEach((book) => {
      const category = book.category || "Uncategorised";
      counts.set(category, (counts.get(category) || 0) + 1);
    });
    return [...counts.entries()]
      .map(([name, count]) => ({ name, count, percent: dashboard.books.length ? Math.round((count / dashboard.books.length) * 100) : 0 }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 4);
  }, [dashboard.books]);

  const highestMonth = Math.max(1, ...monthlyBorrowing.map((item) => item.value));

  const recentRows = dashboard.logs.map((log) => ({
    id: log.id,
    action: `${readableAction(log.action)} · ${log.entity_type || "Record"} #${String(log.entity_id || "").slice(-6)}`,
    by: log.actor_user_id ? `User #${log.actor_user_id.slice(-6)}` : "System",
    time: formatDate(log.occurred_at),
    type: log.action?.toLowerCase().includes("deactiv") ? "inactive" : "active",
  }));

  const columns = [
    { key: "action", header: "Activity", render: (row) => <span className="font-medium">{row.action}</span> },
    { key: "by", header: "Performed By" },
    { key: "time", header: "Time" },
    { key: "type", header: "Type", render: (row) => <Badge status={row.type}>{row.type === "inactive" ? "Access change" : "Recorded"}</Badge> },
  ];

  return (
    <div className="space-y-8">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft md:p-8">
        <p className="text-sm font-medium text-gold-light">Administration</p>
        <h1 className="mt-1 !text-cream text-3xl font-semibold md:text-4xl">Welcome, {user.name}</h1>
        <div className="my-4 h-1 w-16 rounded bg-gold-gradient" />
        <p className="max-w-xl text-sm text-cream/90">
          Monitor the whole library, manage staff accounts, and review system activity.
        </p>
      </section>

      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      {loading ? <Loader message="Loading live library statistics..." /> : (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Total Members", value: students.length.toLocaleString(), note: "Student accounts" },
              { label: "Total Books", value: dashboard.books.length.toLocaleString(), note: "Titles in the catalogue" },
              { label: "Active Loans", value: activeLoans.length.toLocaleString(), note: "Currently borrowed" },
              { label: "Unpaid Fines", value: (outstandingCents / 100).toLocaleString(undefined, { style: "currency", currency: "EUR" }), note: "Outstanding amount" },
            ].map((stat) => (
              <div key={stat.label} className="rounded-xl border border-brass/40 border-l-4 border-l-gold bg-white/70 p-5 shadow-soft">
                <p className="text-sm text-taupe">{stat.label}</p>
                <p className="mt-1 font-display text-3xl font-bold text-cocoa">{stat.value}</p>
                <p className="mt-1 text-xs text-brass-dark">{stat.note}</p>
              </div>
            ))}
          </section>

          <section className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="card lg:col-span-2">
              <h2 className="text-xl font-semibold">Books Borrowed per Month</h2>
              <p className="mt-1 text-xs text-taupe">Based on recorded loan issue dates · last six months</p>
              <div className="mt-6 flex h-52 items-end gap-3">
                {monthlyBorrowing.map((item) => (
                  <div key={item.key} className="flex h-full flex-1 flex-col items-center justify-end gap-2">
                    <span className="text-xs font-semibold text-cocoa">{item.value}</span>
                    <div className="w-full rounded-t-md bg-gradient-to-t from-brass-dark via-brass to-gold shadow-brass" style={{ height: `${(item.value / highestMonth) * 100}%` }} />
                    <span className="text-xs text-taupe">{item.month}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="card">
              <h2 className="text-xl font-semibold">Catalogue by Category</h2>
              <p className="mt-1 text-xs text-taupe">Share of registered book titles</p>
              {catalogueCategories.length ? (
                <div className="mt-5 space-y-4">
                  {catalogueCategories.map((item) => (
                    <div key={item.name}>
                      <div className="mb-1 flex justify-between gap-2 text-sm">
                        <span className="truncate">{item.name}</span>
                        <span className="font-semibold text-brass-dark">{item.percent}%</span>
                      </div>
                      <div className="h-2.5 overflow-hidden rounded-full bg-taupe/20">
                        <div className="h-full rounded-full bg-gold-gradient" style={{ width: `${item.percent}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              ) : <p className="mt-5 text-sm text-taupe">No catalogue categories have been added yet.</p>}
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-xl font-semibold">Recent Activity</h2>
            <Table columns={columns} data={recentRows} emptyMessage="No recorded activity yet." />
          </section>
        </>
      )}
    </div>
  );
}

export default AdminDashboard;
