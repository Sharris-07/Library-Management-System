import { useCallback, useEffect, useMemo, useState } from "react";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" })
  : "—";

function Reservations() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyBookId, setBusyBookId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadReservations = useCallback(async () => {
    const booksResponse = await api.get("/books", { params: { limit: 100 } });
    const books = booksResponse.data.books ?? [];
    const queues = await Promise.all(books.map(async (book) => {
      try {
        const response = await api.get(`/books/${book.id}/reservations`);
        return (response.data.reservations ?? []).map((reservation) => ({
          ...reservation,
          book_title: book.title,
        }));
      } catch {
        return [];
      }
    }));
    return queues.flat();
  }, []);

  useEffect(() => {
    let active = true;
    loadReservations()
      .then((rows) => { if (active) setItems(rows); })
      .catch((err) => { if (active) setError(err.response?.data?.error || "Reservation queues could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadReservations]);

  const allocateNext = async (item) => {
    setBusyBookId(item.book_id);
    setError("");
    setNotice("");
    try {
      const response = await api.post(`/books/${item.book_id}/reservations/allocate-next`);
      setNotice(response.data.message || "The next reservation has been allocated.");
      setItems(await loadReservations());
    } catch (err) {
      setError(err.response?.data?.error || "A copy could not be allocated. Check copy availability and refresh the queue.");
    } finally {
      setBusyBookId("");
    }
  };

  const fulfillPickup = async (item) => {
    setBusyBookId(item.book_id);
    setError(""); setNotice("");
    try {
      const response = await api.post("/reservations/" + item.id + "/fulfill");
      setNotice(response.data.message || "Book collected and loan issued.");
      setItems(await loadReservations());
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Reservation pickup could not be completed.");
    } finally { setBusyBookId(""); }
  };
  const pendingCount = useMemo(() => items.filter((item) => item.status === "WAITING").length, [items]);
  const readyCount = useMemo(() => items.filter((item) => item.status === "READY_FOR_PICKUP").length, [items]);

  const columns = [
    { key: "book_title", header: "Book", render: (row) => <span className="font-medium">{row.book_title}</span> },
    { key: "member", header: "Member", render: (row) => <div><p className="font-medium">{row.member?.full_name || "Member record unavailable"}</p><p className="text-xs text-taupe">{row.member?.email || row.user_id?.slice(-8) || "—"}</p></div> },
    { key: "requested_at", header: "Requested", render: (row) => formatDate(row.requested_at) },
    { key: "hold_until", header: "Hold until", render: (row) => formatDate(row.hold_until) },
    { key: "status", header: "Status", render: (row) => <Badge status={String(row.status || "unknown").toLowerCase()}>{row.status || "Unknown"}</Badge> },
    {
      key: "actions",
      header: "Action",
      render: (row) => row.status === "WAITING" ? (
        <Button size="sm" variant="gold" loading={busyBookId === row.book_id} disabled={Boolean(busyBookId)} onClick={() => allocateNext(row)}>Allocate next copy</Button>
      ) : row.status === "READY_FOR_PICKUP" ? (
        <Button size="sm" variant="gold" loading={busyBookId === row.book_id} disabled={Boolean(busyBookId)} onClick={() => fulfillPickup(row)}>Complete pickup</Button>
      ) : <span className="text-xs text-taupe">Completed</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Reservations</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Review live reservation queues and allocate available copies in FIFO order.</p>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {[
          { label: "Waiting", value: pendingCount, note: "Waiting for a copy" },
          { label: "Ready for Collection", value: readyCount, note: "Copy allocated; pickup hold applies" },
        ].map((stat) => (
          <div key={stat.label} className="rounded-xl border border-brass/40 border-l-4 border-l-gold bg-white/70 p-5 shadow-soft">
            <p className="text-sm text-taupe">{stat.label}</p>
            <p className="mt-1 font-display text-3xl font-bold text-cocoa">{stat.value}</p>
            <p className="mt-1 text-xs text-brass-dark">{stat.note}</p>
          </div>
        ))}
      </section>

      {loading ? <Loader message="Loading reservation queues..." /> : (
        <Table columns={columns} data={items} emptyMessage="There are no active reservations." />
      )}
      <p className="text-xs text-taupe">The API returns member details to authorized staff. Allocation follows FIFO order; completing pickup creates the loan, marks the reservation fulfilled, and changes the reserved copy to on-loan.</p>
    </div>
  );
}

export default Reservations;
