import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";
import { ROUTES } from "../../utils/constants";

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" })
  : "—";
const money = (cents) => (Number(cents || 0) / 100).toLocaleString(undefined, { style: "currency", currency: "EUR" });
const isOverdue = (loan) => loan.status === "ACTIVE" && new Date(loan.due_at) < new Date();

function StudentDashboard() {
  const { user } = useAuth();
  const [loans, setLoans] = useState([]);
  const [fines, setFines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([api.get("/my/loans"), api.get("/my/fines")])
      .then(([loanResponse, fineResponse]) => {
        if (!active) return;
        setLoans(loanResponse.data.loans ?? []);
        setFines(fineResponse.data.fines ?? []);
      })
      .catch((err) => {
        if (active) setError(err.response?.data?.error || "Your dashboard data could not be loaded.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const activeLoans = useMemo(() => loans.filter((loan) => loan.status === "ACTIVE"), [loans]);
  const overdueCount = activeLoans.filter(isOverdue).length;
  const dueSoon = activeLoans.filter((loan) => {
    const days = (new Date(loan.due_at) - new Date()) / 86400000;
    return days >= 0 && days <= 5;
  }).length;
  const outstanding = fines.reduce((sum, fine) => sum + Number(fine.outstanding_amount_cents || 0), 0);
  const rows = activeLoans.slice(0, 5).map((loan) => ({
    id: loan.id,
    title: loan.book_title || "Book copy",
    copy: loan.accession_number || (loan.copy_id ? loan.copy_id.slice(-8) : "—"),
    borrowed: formatDate(loan.borrowed_at),
    due: formatDate(loan.due_at),
    status: isOverdue(loan) ? "overdue" : "active",
  }));
  const columns = [
    { key: "title", header: "Item" },
    { key: "copy", header: "Copy reference" },
    { key: "borrowed", header: "Borrowed On" },
    { key: "due", header: "Due Date" },
    { key: "status", header: "Status", render: (row) => <Badge status={row.status} /> },
  ];

  return (
    <div className="space-y-8">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft md:p-8">
        <p className="text-sm font-medium text-gold-light">Welcome back</p>
        <h1 className="mt-1 !text-cream text-3xl font-semibold md:text-4xl">{user?.name || "Student"}</h1>
        <div className="my-4 h-1 w-16 rounded bg-gold-gradient" />
        <p className="max-w-xl text-sm text-cream/90">Your library activity and account balances, directly from the library system.</p>
        <div className="mt-5 flex flex-wrap gap-3"><Link to={ROUTES.STUDENT_CATALOGUE} className="btn-gold">Browse the Catalogue</Link><Link to={ROUTES.STUDENT_ENTRY_BOOKING} className="rounded-lg border border-gold/70 px-4 py-2 text-sm font-semibold text-cream hover:bg-cream/10">Book Library Entry</Link></div>
      </section>

      {loading ? <Loader message="Loading your library activity..." /> : (
        <>
          {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Active Loans", value: activeLoans.length, note: "Currently checked out" },
              { label: "Due Soon", value: dueSoon, note: "Due within five days" },
              { label: "Overdue", value: overdueCount, note: "Past their due date" },
              { label: "Outstanding Fines", value: money(outstanding), note: "Remaining balance" },
            ].map((stat) => (
              <div key={stat.label} className="rounded-xl border border-brass/40 border-l-4 border-l-gold bg-white/70 p-5 shadow-soft">
                <p className="text-sm text-taupe">{stat.label}</p>
                <p className="mt-1 font-display text-3xl font-bold text-cocoa">{stat.value}</p>
                <p className="mt-1 text-xs text-brass-dark">{stat.note}</p>
              </div>
            ))}
          </section>
          <section>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-xl font-semibold">Current Loans</h2>
              <Link to={ROUTES.STUDENT_HISTORY} className="text-sm font-semibold text-brass-dark hover:text-cocoa">View full history</Link>
            </div>
            <Table columns={columns} data={rows} emptyMessage="You currently have no books checked out." />
            <p className="mt-2 text-xs text-taupe">Book titles and accession numbers are loaded from the associated catalogue records.</p>
          </section>
        </>
      )}
    </div>
  );
}

export default StudentDashboard;
