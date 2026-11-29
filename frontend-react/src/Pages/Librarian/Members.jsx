import { useEffect, useMemo, useState } from "react";
import SearchBar from "../../components/common/SearchBar";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" });
}

function Members() {
  const [members, setMembers] = useState([]);
  const [loans, setLoans] = useState([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([api.get("/members"), api.get("/loans")])
      .then(([membersResponse, loansResponse]) => {
        if (!active) return;
        setMembers(membersResponse.data.members ?? []);
        setLoans(loansResponse.data.loans ?? []);
      })
      .catch((requestError) => {
        if (active) setError(requestError.response?.data?.error || "Member records could not be loaded.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const rows = useMemo(() => {
    const text = query.trim().toLowerCase();
    return members
      .filter((member) => !text || [member.full_name, member.email, member.student_id, member.id]
        .some((value) => String(value || "").toLowerCase().includes(text)))
      .map((member) => ({
        ...member,
        activeLoans: loans.filter((loan) => loan.user_id === member.id && loan.status === "ACTIVE").length,
      }));
  }, [members, loans, query]);

  const columns = [
    { key: "full_name", header: "Name", render: (row) => <span className="font-medium">{row.full_name}</span> },
    { key: "email", header: "Email" },
    { key: "student_id", header: "Student ID", render: (row) => row.student_id || "—" },
    { key: "created_at", header: "Joined On", render: (row) => formatDate(row.created_at) },
    { key: "activeLoans", header: "Active Loans" },
    { key: "is_active", header: "Status", render: () => <Badge status="active">Active</Badge> },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Members</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Search active student accounts and review their current borrowing activity.</p>
      </section>

      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <p className="text-sm text-taupe">{members.length} active student accounts</p>
        <div className="w-full md:max-w-sm"><SearchBar value={query} onChange={setQuery} placeholder="Search name, email or student ID" /></div>
      </div>
      {loading ? <Loader message="Loading member records..." /> : <Table columns={columns} data={rows} emptyMessage="No active members match your search." />}
      <p className="text-xs text-taupe">Account creation and activation/deactivation are managed by administrators. This staff view exposes active student records only.</p>
    </div>
  );
}

export default Members;
