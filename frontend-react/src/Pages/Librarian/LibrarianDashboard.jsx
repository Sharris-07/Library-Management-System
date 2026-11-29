import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Table from "../../components/common/Table";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";
import { ROUTES } from "../../utils/constants";

const ACTIONS = [
  { label: "Issue a Book", note: "Lend a book to a member", path: ROUTES.LIBRARIAN_ISSUE_RETURN },
  { label: "Process a Return", note: "Receive a returned book", path: ROUTES.LIBRARIAN_ISSUE_RETURN },
  { label: "Add a Book", note: "Register a new title", path: ROUTES.LIBRARIAN_BOOKS },
  { label: "Manage Entry Slots", note: "Create student visit times", path: ROUTES.LIBRARIAN_ENTRY_SLOTS },
  { label: "View Overdue", note: "Check late returns and fines", path: ROUTES.LIBRARIAN_OVERDUE },
];

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function readableAction(action) {
  return String(action || "SYSTEM_EVENT").replaceAll("_", " ").toLowerCase()
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function LibrarianDashboard() {
  const { user } = useAuth();
  const [data, setData] = useState({ books: [], loans: [], fines: [], logs: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [currentTime, setCurrentTime] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadDashboard() {
      setLoading(true);
      setError("");
      try {
        const [loansResponse, finesResponse, logsResponse] = await Promise.all([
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
          setCurrentTime(Date.now());
          setData({
            books,
            loans: loansResponse.data.loans ?? [],
            fines: finesResponse.data.fines ?? [],
            logs: logsResponse.data.logs ?? [],
          });
        }
      } catch (requestError) {
        if (active) {
          setError(requestError.response?.data?.error || "Dashboard data could not be loaded. Check the backend connection and your staff session.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadDashboard();
    return () => { active = false; };
  }, []);

  const activeLoans = data.loans.filter((loan) => loan.status === "ACTIVE");
  const overdueLoans = activeLoans.filter((loan) => loan.due_at && new Date(loan.due_at).getTime() < currentTime);
  const outstandingCents = data.fines
    .filter((fine) => ["UNPAID", "PARTIALLY_PAID"].includes(fine.status))
    .reduce((total, fine) => total + (fine.outstanding_amount_cents ?? 0), 0);

  const recentRows = data.logs.map((log) => ({
    id: log.id,
    activity: `${readableAction(log.action)} · ${log.entity_type || "Record"} #${String(log.entity_id || "").slice(-6)}`,
    by: log.actor_user_id ? `User #${log.actor_user_id.slice(-6)}` : "System",
    time: formatDate(log.occurred_at),
  }));

  const columns = [
    { key: "activity", header: "Activity", render: (row) => <span className="font-medium">{row.activity}</span> },
    { key: "by", header: "Performed By" },
    { key: "time", header: "Time" },
  ];

  return (
    <div className="space-y-8">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft md:p-8">
        <p className="text-sm font-medium text-gold-light">Librarian desk</p>
        <h1 className="mt-1 !text-cream text-3xl font-semibold md:text-4xl">Welcome, {user.name}</h1>
        <div className="my-4 h-1 w-16 rounded bg-gold-gradient" />
        <p className="max-w-xl text-sm text-cream/90">
          Manage the catalogue, issue and receive books, and keep track of overdue loans.
        </p>
      </section>

      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      {loading ? <Loader message="Loading live library operations..." /> : (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Total Books", value: data.books.length.toLocaleString(), note: "Titles in the catalogue" },
              { label: "Books Issued", value: activeLoans.length.toLocaleString(), note: "Currently on loan" },
              { label: "Overdue", value: overdueLoans.length.toLocaleString(), note: "Past their due date" },
              { label: "Outstanding Fines", value: (outstandingCents / 100).toLocaleString(undefined, { style: "currency", currency: "EUR" }), note: "Unpaid and partial balances" },
            ].map((stat) => (
              <div key={stat.label} className="rounded-xl border border-brass/40 border-l-4 border-l-gold bg-white/70 p-5 shadow-soft">
                <p className="text-sm text-taupe">{stat.label}</p>
                <p className="mt-1 font-display text-3xl font-bold text-cocoa">{stat.value}</p>
                <p className="mt-1 text-xs text-brass-dark">{stat.note}</p>
              </div>
            ))}
          </section>

          <section>
            <h2 className="mb-3 text-xl font-semibold">Quick Actions</h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {ACTIONS.map((action) => (
                <Link
                  key={action.label}
                  to={action.path}
                  className="group rounded-xl border border-brass/40 bg-cocoa p-5 shadow-soft transition hover:-translate-y-1 hover:shadow-brass"
                >
                  <p className="font-display text-lg font-semibold text-gold-light">{action.label}</p>
                  <p className="mt-1 text-sm text-cream/80">{action.note}</p>
                  <span className="mt-3 block h-0.5 w-8 rounded bg-gold transition-all group-hover:w-16" />
                </Link>
              ))}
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

export default LibrarianDashboard;
