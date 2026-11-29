import { useEffect, useMemo, useState } from "react";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";
import { BORROW_POLICY } from "../../utils/constants";

const money = (cents) => (Number(cents || 0) / 100).toLocaleString(undefined, { style: "currency", currency: "EUR" });
const formatDate = (value) => value
  ? new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" })
  : "—";

function Fines() {
  const [fines, setFines] = useState([]);
  const [loans, setLoans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([api.get("/my/fines"), api.get("/my/loans")])
      .then(([fineResponse, loanResponse]) => {
        if (!active) return;
        setFines(fineResponse.data.fines ?? []);
        setLoans(loanResponse.data.loans ?? []);
      })
      .catch((err) => { if (active) setError(err.response?.data?.error || "Fine information could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const outstanding = fines.reduce((sum, fine) => sum + Number(fine.outstanding_amount_cents || 0), 0);
  const paid = fines.reduce((sum, fine) => sum + Number(fine.amount_paid_cents || 0), 0);
  const overdue = useMemo(() => loans.filter((loan) =>
    loan.status === "ACTIVE" && new Date(loan.due_at) < new Date()
  ), [loans]);
  const rows = fines.map((fine) => ({
    id: fine.id,
    loan: fine.loan_id ? fine.loan_id.slice(-8) : "—",
    days: fine.days_overdue ?? 0,
    assessed: money(fine.assessed_amount_cents),
    outstanding: money(fine.outstanding_amount_cents),
    status: String(fine.status || "UNPAID").toLowerCase(),
    created: formatDate(fine.created_at),
  }));
  const columns = [
    { key: "loan", header: "Loan reference" },
    { key: "days", header: "Days Overdue" },
    { key: "assessed", header: "Assessed Amount" },
    { key: "outstanding", header: "Outstanding" },
    { key: "created", header: "Assessed On" },
    { key: "status", header: "Status", render: (row) => <Badge status={row.status} /> },
  ];

  return (
    <div className="space-y-8">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Fines and Due Dates</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">The configured fine rate is {money(BORROW_POLICY.FINE_PER_DAY * 100)} per overdue day. Fine records are assessed by library staff.</p>
      </section>
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
      {loading ? <Loader message="Loading fines and due dates..." /> : (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {[
              { label: "Outstanding Fines", value: money(outstanding), note: "Remaining balance" },
              { label: "Payments Recorded", value: money(paid), note: "Paid toward assessed fines" },
              { label: "Overdue Loans", value: overdue.length, note: "Return these books promptly" },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-brass/40 border-l-4 border-l-gold bg-white/70 p-5 shadow-soft">
                <p className="text-sm text-taupe">{item.label}</p>
                <p className="mt-1 font-display text-3xl font-bold text-cocoa">{item.value}</p>
                <p className="mt-1 text-xs text-brass-dark">{item.note}</p>
              </div>
            ))}
          </section>
          <section>
            <h2 className="mb-3 text-xl font-semibold">Upcoming Due Dates</h2>
            {overdue.length === 0 ? <div className="card py-6 text-center text-taupe">You have no currently overdue loans.</div> : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {overdue.map((loan) => (
                  <div key={loan.id} className="card flex items-center justify-between gap-3">
                    <div><p className="font-semibold">Book copy {loan.copy_id?.slice(-8) || "—"}</p><p className="text-sm text-taupe">Due on {formatDate(loan.due_at)}</p></div>
                    <Badge status="overdue">Overdue</Badge>
                  </div>
                ))}
              </div>
            )}
          </section>
          <section>
            <h2 className="mb-3 text-xl font-semibold">Fine Records</h2>
            <Table columns={columns} data={rows} emptyMessage="There are no assessed fines on your account." />
            <p className="mt-3 text-xs text-taupe">Payments are recorded at the library desk. This page displays the assessed and outstanding amounts from your account.</p>
          </section>
        </>
      )}
    </div>
  );
}

export default Fines;
