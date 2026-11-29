import { useEffect, useMemo, useState } from "react";
import SearchBar from "../../components/common/SearchBar";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" })
  : "—";
const isOverdue = (loan) => loan.status === "ACTIVE" && new Date(loan.due_at) < new Date();

const TABS = [
  { key: "all", label: "All" },
  { key: "active", label: "Active" },
  { key: "overdue", label: "Overdue" },
  { key: "returned", label: "Returned" },
];

function History() {
  const [query, setQuery] = useState("");
  const [tab, setTab] = useState("all");
  const [loans, setLoans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.get("/my/loans")
      .then((response) => { if (active) setLoans(response.data.loans ?? []); })
      .catch((err) => { if (active) setError(err.response?.data?.error || "Borrowing history could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const rows = useMemo(() => {
    const text = query.trim().toLowerCase();
    return loans.map((loan) => ({
      id: loan.id,
      copy: loan.copy_id || "",
      borrowed: formatDate(loan.borrowed_at),
      due: formatDate(loan.due_at),
      returned: formatDate(loan.returned_at),
      status: loan.status === "RETURNED" ? "returned" : isOverdue(loan) ? "overdue" : "active",
    })).filter((loan) =>
      (tab === "all" || loan.status === tab) &&
      (!text || loan.copy.toLowerCase().includes(text))
    );
  }, [loans, query, tab]);

  const columns = [
    { key: "copy", header: "Copy reference", render: (row) => <span className="font-medium">{row.copy || "—"}</span> },
    { key: "borrowed", header: "Borrowed On" },
    { key: "due", header: "Due Date" },
    { key: "returned", header: "Returned On" },
    { key: "status", header: "Status", render: (row) => <Badge status={row.status} /> },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Borrowing History</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">A live record of your loans from the library database.</p>
      </section>
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap gap-2">
          {TABS.map((item) => (
            <button key={item.key} type="button" onClick={() => setTab(item.key)}
              className={\`rounded-full border px-4 py-1.5 text-sm font-medium transition \${tab === item.key ? "border-brass bg-cocoa text-gold-light shadow-brass" : "border-brass/40 bg-white/60 text-cocoa hover:bg-caramel/20"}\`}>
              {item.label}
            </button>
          ))}
        </div>
        <div className="w-full md:max-w-xs"><SearchBar value={query} onChange={setQuery} placeholder="Search copy reference" /></div>
      </div>
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
      {loading ? <Loader message="Loading borrowing history..." /> : (
        <>
          <Table columns={columns} data={rows} emptyMessage="No loan records match your selection." />
          <p className="text-xs text-taupe">Loan API records currently include copy IDs, not book titles. The UI shows the real copy reference to avoid inventing titles.</p>
        </>
      )}
    </div>
  );
}

export default History;
