import { useCallback, useEffect, useMemo, useState } from "react";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" })
  : "—";

const isOverdue = (loan) => loan.status === "ACTIVE" && new Date(loan.due_at) < new Date();

function IssueReturn() {
  const [tab, setTab] = useState("issue");
  const [copies, setCopies] = useState([]);
  const [loans, setLoans] = useState([]);
  const [members, setMembers] = useState([]);
  const [studentSearch, setStudentSearch] = useState("");
  const [studentId, setStudentId] = useState("");
  const [copyId, setCopyId] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    const [bookResponse, loanResponse, memberResponse] = await Promise.all([
      api.get("/books", { params: { limit: 100 } }),
      api.get("/loans", { params: { status: "ACTIVE" } }),
      api.get("/members"),
    ]);
    const bookRows = bookResponse.data.books ?? [];
    const detailRows = await Promise.all(bookRows.map(async (book) => {
      const response = await api.get(`/books/${book.id}`);
      return response.data.book;
    }));
    setCopies(detailRows.flatMap((book) => (book.copies ?? []).map((copy) => ({
      ...copy,
      book_title: book.title,
    }))));
    setLoans(loanResponse.data.loans ?? []);
    setMembers(memberResponse.data.members ?? []);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve()
      .then(() => loadData())
      .catch((err) => { if (active) setError(err.response?.data?.error || "Circulation data could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadData]);

  const availableCopies = useMemo(() => copies.filter((copy) => copy.status === "AVAILABLE"), [copies]);
  const matchingMembers = useMemo(() => {
    const query = studentSearch.trim().toLowerCase();
    if (!query) return members;
    return members.filter((member) => [member.full_name, member.email, member.student_id, member.id]
      .some((value) => String(value || "").toLowerCase().includes(query)));
  }, [members, studentSearch]);

  const handleIssue = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      const response = await api.post("/loans/issue", {
        student_id: studentId.trim(),
        copy_id: copyId,
      });
      setNotice(response.data.message || "Book issued successfully.");
      setStudentId("");
      setStudentSearch("");
      setCopyId("");
      await loadData();
    } catch (err) {
      setError(err.response?.data?.error || "Book could not be issued. Verify the student ID and copy selection.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleReturn = async (loan) => {
    setError("");
    setNotice("");
    setSubmitting(true);
    try {
      const response = await api.post(`/loans/${loan.id}/return`);
      setNotice(response.data.message || "Book returned successfully.");
      await loadData();
    } catch (err) {
      setError(err.response?.data?.error || "Book could not be returned.");
    } finally {
      setSubmitting(false);
    }
  };

  const columns = [
    { key: "copy_id", header: "Book / Copy", render: (row) => { const copy = copies.find((item) => item.id === row.copy_id); return copy ? <div><p className="font-medium">{copy.book_title}</p><p className="text-xs text-taupe">{copy.accession_number}</p></div> : <span className="font-mono text-xs">{row.copy_id?.slice(-8)}</span>; } },
    { key: "user_id", header: "Student", render: (row) => { const member = members.find((item) => item.id === row.user_id); return member ? <div><p className="font-medium">{member.full_name}</p><p className="text-xs text-taupe">{member.email}</p></div> : <span className="font-mono text-xs">{row.user_id?.slice(-8)}</span>; } },
    { key: "borrowed_at", header: "Issued", render: (row) => formatDate(row.borrowed_at) },
    { key: "due_at", header: "Due date", render: (row) => formatDate(row.due_at) },
    { key: "status", header: "Status", render: (row) => isOverdue(row) ? <Badge status="overdue">Overdue</Badge> : <Badge status="borrowed">On loan</Badge> },
    {
      key: "actions",
      header: "Action",
      render: (row) => <Button size="sm" variant="gold" disabled={submitting} loading={submitting} onClick={() => handleReturn(row)}>Receive return</Button>,
    },
  ];

  const tabClass = (name) => `rounded-full border px-5 py-2 text-sm font-medium transition ${
    tab === name ? "border-brass bg-cocoa text-gold-light shadow-brass" : "border-brass/40 bg-white/60 text-cocoa hover:bg-caramel/20"
  }`;

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Issue and Return</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Issue a registered physical copy to an active student and record returns.</p>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      <div className="flex gap-2">
        <button type="button" className={tabClass("issue")} onClick={() => setTab("issue")}>Issue a book</button>
        <button type="button" className={tabClass("return")} onClick={() => setTab("return")}>Return a book ({loans.length})</button>
      </div>

      {loading ? <Loader message="Loading circulation records..." /> : tab === "issue" ? (
        <form onSubmit={handleIssue} className="card max-w-2xl space-y-4">
          <Input
            label="Find a student"
            value={studentSearch}
            onChange={(event) => { setStudentSearch(event.target.value); setStudentId(""); }}
            placeholder="Search by name, email or account ID"
            helperText="Only active student accounts are listed."
          />
          <div>
            <label htmlFor="studentAccount" className="mb-1 block text-sm font-medium text-cocoa">Student account</label>
            <select id="studentAccount" value={studentId} onChange={(event) => setStudentId(event.target.value)} className="input-field" required>
              <option value="">Select a student</option>
              {matchingMembers.map((member) => (
                <option key={member.id} value={member.id}>{member.full_name} — {member.email} ({member.id.slice(-6)})</option>
              ))}
            </select>
            {matchingMembers.length === 0 && <p className="mt-1 text-xs text-taupe">No active student matches this search.</p>}
          </div>
          <div>
            <label htmlFor="copyId" className="mb-1 block text-sm font-medium text-cocoa">Available physical copy</label>
            <select id="copyId" value={copyId} onChange={(event) => setCopyId(event.target.value)} className="input-field" required>
              <option value="">Select an available copy</option>
              {availableCopies.map((copy) => (
                <option key={copy.id} value={copy.id}>{copy.book_title} — {copy.accession_number} ({copy.id})</option>
              ))}
            </select>
            {availableCopies.length === 0 && <p className="mt-1 text-xs text-taupe">No available physical copies are registered.</p>}
          </div>
          <p className="rounded-lg border border-brass/40 bg-caramel/10 px-4 py-3 text-sm">
            The backend applies the current loan period configured by the administrator, enforces a maximum of five active loans per student, and checks copy availability.
          </p>
          <Button type="submit" variant="gold" size="lg" disabled={submitting || !availableCopies.length} loading={submitting}>Issue book</Button>
        </form>
      ) : (
        <Table columns={columns} data={loans} emptyMessage="There are no active loans." />
      )}

      <p className="text-xs text-taupe">Student lookup is restricted to authorized staff and returns active student contact details only. Returning a book updates its loan and physical-copy status in the backend.</p>
    </div>
  );
}

export default IssueReturn;
