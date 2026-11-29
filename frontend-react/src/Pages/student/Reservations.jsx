import { useEffect, useState } from "react";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString(undefined, { day: "2-digit", month: "short", year: "numeric" })
  : "—";

function Reservations() {
  const [reservations, setReservations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadReservations = async () => {
    const response = await api.get("/my/reservations");
    setReservations(response.data.reservations ?? []);
  };

  useEffect(() => {
    let active = true;
    api.get("/my/reservations")
      .then((response) => { if (active) setReservations(response.data.reservations ?? []); })
      .catch((err) => { if (active) setError(err.response?.data?.error || "Reservations could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const cancel = async (reservation) => {
    setBusyId(reservation.id);
    setError("");
    setNotice("");
    try {
      const response = await api.post(`/reservations/${reservation.id}/cancel`);
      await loadReservations();
      setNotice(response.data.message || "Reservation cancelled.");
    } catch (err) {
      setError(err.response?.data?.error || "The reservation could not be cancelled.");
    } finally {
      setBusyId("");
    }
  };

  const canCancel = (status) => ["WAITING", "READY_FOR_PICKUP"].includes(status);

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">My Reservations</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Track books you have queued for and cancel active reservations when needed.</p>
      </section>
      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}
      {loading ? <Loader message="Loading your reservations..." /> : reservations.length === 0 ? (
        <div className="card py-12 text-center text-taupe">You have no reservations.</div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-brass/40 bg-white/60 shadow-soft">
          <table className="min-w-full text-left text-sm">
            <thead className="brass-header"><tr>
              <th className="px-4 py-3">Book reference</th><th className="px-4 py-3">Requested</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Hold until</th><th className="px-4 py-3">Action</th>
            </tr></thead>
            <tbody>{reservations.map((item) => (
              <tr key={item.id} className="border-t border-brass/20">
                <td className="px-4 py-3 font-medium text-cocoa">{item.book_title || item.book_id?.slice(-8) || "—"}</td>
                <td className="px-4 py-3">{formatDate(item.requested_at)}</td>
                <td className="px-4 py-3"><Badge status={String(item.status || "unknown").toLowerCase()}>{String(item.status || "Unknown").replace(/_/g, " ")}</Badge></td>
                <td className="px-4 py-3">{formatDate(item.hold_until)}</td>
                <td className="px-4 py-3">{canCancel(item.status)
                  ? <Button size="sm" variant="danger" loading={busyId === item.id} disabled={Boolean(busyId)} onClick={() => cancel(item)}>Cancel</Button>
                  : <span className="text-taupe">—</span>}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      <p className="text-xs text-taupe">You can cancel a waiting reservation or a copy allocated for pickup. A cancelled ready reservation releases its allocated copy.</p>
    </div>
  );
}

export default Reservations;
