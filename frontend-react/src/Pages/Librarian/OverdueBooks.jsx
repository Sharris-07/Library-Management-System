import { useCallback, useEffect, useMemo, useState } from "react";
import SearchBar from "../../components/common/SearchBar";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Modal from "../../components/common/Modal";
import Input from "../../components/common/Input";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const money = (cents) => new Intl.NumberFormat("de-DE", {
  style: "currency", currency: "EUR",
}).format((cents || 0) / 100);

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" })
  : "—";

const daysLate = (dueAt) => Math.max(0, Math.floor((Date.now() - new Date(dueAt).getTime()) / 86400000));

function OverdueBooks() {
  const [loans, setLoans] = useState([]);
  const [returnedLoans, setReturnedLoans] = useState([]);
  const [fines, setFines] = useState([]);
  const [query, setQuery] = useState("");
  const [paying, setPaying] = useState(null);
  const [waiving, setWaiving] = useState(null);
  const [waiverReason, setWaiverReason] = useState("");
  const [amount, setAmount] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    const [loanResponse, returnedResponse, fineResponse] = await Promise.all([
      api.get("/loans", { params: { status: "ACTIVE" } }),
      api.get("/loans", { params: { status: "RETURNED" } }),
      api.get("/fines"),
    ]);
    setLoans(loanResponse.data.loans ?? []);
    setReturnedLoans(returnedResponse.data.loans ?? []);
    setFines(fineResponse.data.fines ?? []);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve()
      .then(() => loadData())
      .catch((err) => { if (active) setError(err.response?.data?.error || "Overdue records could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadData]);

  const overdueLoans = useMemo(() => {
    const text = query.trim().toLowerCase();
    return loans.filter((loan) => daysLate(loan.due_at) > 0)
      .filter((loan) => !text || loan.user_id.toLowerCase().includes(text) || loan.copy_id.toLowerCase().includes(text) || (loan.book_title || "").toLowerCase().includes(text) || (loan.accession_number || "").toLowerCase().includes(text));
  }, [loans, query]);

  const visibleFines = useMemo(() => {
    const text = query.trim().toLowerCase();
    return fines.filter((fine) => fine.outstanding_amount_cents > 0)
      .filter((fine) => {
        const loan = returnedLoans.find((item) => item.id === fine.loan_id);
        return !text || fine.user_id.toLowerCase().includes(text) || fine.loan_id.toLowerCase().includes(text)
          || (loan?.book_title || "").toLowerCase().includes(text);
      });
  }, [fines, query, returnedLoans]);

  const unassessedReturned = returnedLoans.filter((loan) => {
    const overdueDays = loan.returned_at
      ? Math.floor((new Date(loan.returned_at) - new Date(loan.due_at)) / 86400000)
      : 0;
    return overdueDays > 0 && !fines.some((fine) => fine.loan_id === loan.id);
  });

  const assessFine = async (loan) => {
    setSubmitting(true); setError(""); setNotice("");
    try {
      const response = await api.post("/loans/" + loan.id + "/fine");
      setNotice(response.data.message || "Overdue fine assessed.");
      await loadData();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Fine could not be assessed.");
    } finally { setSubmitting(false); }
  };
  const outstandingTotal = fines.reduce((sum, fine) => sum + (fine.outstanding_amount_cents || 0), 0);

  const submitPayment = async () => {
    if (!paying) return;
    const cents = Math.round(Number(amount) * 100);
    if (!Number.isFinite(cents) || cents <= 0) {
      setError("Enter a valid payment amount greater than zero.");
      return;
    }
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const response = await api.post(`/fines/${paying.id}/payments`, {
        amount_cents: cents,
        idempotency_key: `cash-${paying.id}-${Date.now()}`,
      });
      setNotice(response.data.message || "Cash payment recorded.");
      setPaying(null);
      setAmount("");
      await loadData();
    } catch (err) {
      setError(err.response?.data?.error || "Payment could not be recorded.");
    } finally {
      setSubmitting(false);
    }
  };

  const submitWaiver = async () => {
    if (!waiving || !waiverReason.trim()) { setError("Enter a reason for waiving this fine."); return; }
    setSubmitting(true); setError(""); setNotice("");
    try {
      const response = await api.post("/fines/" + waiving.id + "/waive", { reason: waiverReason.trim() });
      setNotice(response.data.message || "Outstanding fine waived.");
      setWaiving(null); setWaiverReason("");
      await loadData();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Fine could not be waived.");
    } finally { setSubmitting(false); }
  };
  const overdueColumns = [
    { key: "user_id", header: "Student reference", render: (row) => <span className="font-mono text-xs">{row.user_id.slice(-8)}</span> },
    { key: "copy_id", header: "Book / Copy", render: (row) => <div><p className="font-medium">{row.book_title || "Book copy"}</p><p className="text-xs text-taupe">{row.accession_number || row.copy_id.slice(-8)}</p></div> },
    { key: "due_at", header: "Due date", render: (row) => formatDate(row.due_at) },
    { key: "days", header: "Days overdue", render: (row) => <Badge status="overdue">{daysLate(row.due_at)} days</Badge> },
    { key: "fine", header: "Fine status", render: () => <span className="text-xs text-taupe">Assessed after return</span> },
  ];

  const fineColumns = [
    { key: "user_id", header: "Student ID", render: (row) => <span className="font-mono text-xs">{row.user_id}</span> },
    { key: "loan_id", header: "Book / Loan", render: (row) => { const loan = returnedLoans.find((item) => item.id === row.loan_id); return <div><p className="font-medium">{loan?.book_title || "Book loan"}</p><p className="text-xs text-taupe">{loan?.accession_number || row.loan_id.slice(-8)}</p></div>; } },
    { key: "days_overdue", header: "Days overdue" },
    { key: "assessed_amount_cents", header: "Assessed", render: (row) => money(row.assessed_amount_cents) },
    { key: "outstanding_amount_cents", header: "Outstanding", render: (row) => money(row.outstanding_amount_cents) },
    { key: "status", header: "Status", render: (row) => <Badge status={String(row.status).toLowerCase()}>{row.status}</Badge> },
    { key: "actions", header: "Action", render: (row) => (
      <div className="flex flex-wrap gap-2"><Button size="sm" variant="gold" disabled={submitting} onClick={() => { setPaying(row); setAmount((row.outstanding_amount_cents / 100).toFixed(2)); }}>Record payment</Button><Button size="sm" variant="danger" disabled={submitting} onClick={() => { setWaiving(row); setWaiverReason(""); }}>Waive balance</Button></div>
    ) },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Overdue Books and Fines</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Monitor active overdue loans and record real cash payments against assessed fines.</p>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        {[
          { label: "Active overdue loans", value: overdueLoans.length },
          { label: "Outstanding fine records", value: visibleFines.length },
          { label: "Total outstanding", value: money(outstandingTotal) },
        ].map((stat) => (
          <div key={stat.label} className="rounded-xl border border-brass/40 border-l-4 border-l-gold bg-white/70 p-5 shadow-soft">
            <p className="text-sm text-taupe">{stat.label}</p>
            <p className="mt-1 font-display text-3xl font-bold text-cocoa">{stat.value}</p>
          </div>
        ))}
      </section>

      <div className="md:max-w-md">
        <SearchBar value={query} onChange={setQuery} placeholder="Search by student, copy or loan ID" />
      </div>

      {loading ? <Loader message="Loading overdue loans and fines..." /> : (
        <>
          <section className="space-y-3">
            <h2 className="text-xl font-semibold text-cocoa">Active overdue loans</h2>
            <Table columns={overdueColumns} data={overdueLoans} emptyMessage="There are no active overdue loans." />
            <p className="text-xs text-taupe">The backend assesses a fine only after a loan is returned. Active overdue loans are listed separately and are not assigned a fabricated fine amount.</p>
          </section>
          <section className="space-y-3">
            <h2 className="text-xl font-semibold text-cocoa">Returned overdue loans awaiting fine assessment</h2>
            <Table
              columns={[
                { key: "book_title", header: "Book", render: (row) => <div><p className="font-medium">{row.book_title || "Book copy"}</p><p className="text-xs text-taupe">{row.accession_number || row.copy_id.slice(-8)}</p></div> },
                { key: "user_id", header: "Student reference", render: (row) => row.user_id.slice(-8) },
                { key: "returned_at", header: "Returned", render: (row) => formatDate(row.returned_at) },
                { key: "days", header: "Days late", render: (row) => <Badge status="overdue">{Math.floor((new Date(row.returned_at) - new Date(row.due_at)) / 86400000)} days</Badge> },
                { key: "action", header: "Action", render: (row) => <Button size="sm" variant="gold" disabled={submitting} loading={submitting} onClick={() => assessFine(row)}>Assess fine</Button> },
              ]}
              data={unassessedReturned}
              emptyMessage="No returned overdue loans are awaiting fine assessment."
            />
            <p className="text-xs text-taupe">Fine assessment is a staff-controlled action and uses the daily rate currently stored in System Settings.</p>
          </section>
          <section className="space-y-3">
            <h2 className="text-xl font-semibold text-cocoa">Assessed fines</h2>
            <Table columns={fineColumns} data={visibleFines} emptyMessage="There are no outstanding assessed fines." />
          </section>
        </>
      )}

      <Modal
        isOpen={Boolean(paying)}
        onClose={() => { if (!submitting) setPaying(null); }}
        title="Record cash payment"
        size="sm"
        footer={
          <>
            <Button variant="secondary" disabled={submitting} onClick={() => setPaying(null)}>Cancel</Button>
            <Button variant="gold" loading={submitting} disabled={submitting} onClick={submitPayment}>Confirm payment</Button>
          </>
        }
      >
        {paying && (
          <div className="space-y-3">
            <p className="text-sm text-taupe">Outstanding balance: <strong>{money(paying.outstanding_amount_cents)}</strong></p>
            <Input label="Amount received (€)" type="number" min="0.01" step="0.01" value={amount} onChange={(event) => setAmount(event.target.value)} required />
            <p className="text-xs text-taupe">Payment is recorded as cash in the backend. Amounts above the outstanding balance are rejected.</p>
          </div>
        )}
      </Modal>
      <Modal
        isOpen={Boolean(waiving)}
        onClose={() => { if (!submitting) setWaiving(null); }}
        title="Waive outstanding fine"
        size="sm"
        footer={<>
          <Button variant="secondary" disabled={submitting} onClick={() => setWaiving(null)}>Cancel</Button>
          <Button variant="danger" loading={submitting} disabled={submitting || !waiverReason.trim()} onClick={submitWaiver}>Confirm waiver</Button>
        </>}
      >
        {waiving && <div className="space-y-3">
          <p className="text-sm text-taupe">Outstanding balance: <strong>{money(waiving.outstanding_amount_cents)}</strong></p>
          <Input label="Reason for waiver" value={waiverReason} onChange={(event) => setWaiverReason(event.target.value)} required helperText="A reason is required and will be retained in the audit record." />
        </div>}
      </Modal>
    </div>
  );
}

export default OverdueBooks;
