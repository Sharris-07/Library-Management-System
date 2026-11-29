import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import Table from "../../components/common/Table";
import Badge from "../../components/common/Badge";
import Loader from "../../components/common/Loader";
import Input from "../../components/common/Input";
import Button from "../../components/common/Button";
import api from "../../utils/api";

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function ReceptionDashboard() {
  const { user } = useAuth();
  const [slots, setSlots] = useState([]);
  const [selectedSlotId, setSelectedSlotId] = useState("");
  const [bookings, setBookings] = useState([]);
  const [fines, setFines] = useState([]);
  const [members, setMembers] = useState([]);
  const [selectedFineId, setSelectedFineId] = useState("");
  const [paymentAmount, setPaymentAmount] = useState("");
  const [paymentBusy, setPaymentBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [bookingLoading, setBookingLoading] = useState(false);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadSlots = useCallback(async () => {
    const response = await api.get("/entry-slots/manage");
    const rows = response.data.slots ?? [];
    setSlots(rows);
    setSelectedSlotId((current) => current && rows.some((slot) => slot.id === current)
      ? current
      : rows[0]?.id ?? "");
    return rows;
  }, []);

  const loadFines = useCallback(async () => {
    const [fineResponse, memberResponse] = await Promise.all([
      api.get("/fines"),
      api.get("/members"),
    ]);
    const rows = fineResponse.data.fines ?? [];
    const outstanding = rows.filter((fine) => ["UNPAID", "PARTIALLY_PAID"].includes(fine.status));
    setFines(outstanding);
    setMembers(memberResponse.data.members ?? []);
    setSelectedFineId((current) => current && outstanding.some((fine) => fine.id === current) ? current : outstanding[0]?.id ?? "");
  }, []);
  const loadBookings = useCallback(async (slotId) => {
    if (!slotId) {
      setBookings([]);
      return;
    }
    setBookingLoading(true);
    try {
      const response = await api.get(`/entry-slots/${slotId}/bookings`);
      setBookings(response.data.bookings ?? []);
    } finally {
      setBookingLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => Promise.all([loadSlots(), loadFines()]))
      .catch((requestError) => {
        if (active) setError(requestError.response?.data?.error || "Entry slots could not be loaded.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadSlots, loadFines]);

  useEffect(() => {
    let active = true;
    if (!selectedSlotId) return () => { active = false; };
    Promise.resolve().then(() => loadBookings(selectedSlotId)).catch((requestError) => {
      if (active) setError(requestError.response?.data?.error || "Bookings could not be loaded.");
    });
    return () => { active = false; };
  }, [selectedSlotId, loadBookings]);

  const selectedSlot = slots.find((slot) => slot.id === selectedSlotId);
  const selectedFine = fines.find((fine) => fine.id === selectedFineId);
  const confirmedCount = bookings.filter((booking) => booking.status === "CONFIRMED").length;
  const checkedInCount = bookings.filter((booking) => booking.status === "CHECKED_IN").length;
  const noShowCount = bookings.filter((booking) => booking.status === "NO_SHOW").length;

  const handleAttendance = async (booking, action) => {
    setError("");
    setNotice("");
    setBusyId(booking.id);
    try {
      const endpoint = action === "check-in" ? "check-in" : "no-show";
      const response = await api.post(`/bookings/${booking.id}/${endpoint}`);
      setNotice(response.data.message || "Attendance updated.");
      await loadBookings(selectedSlotId);
      await loadSlots();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Attendance could not be updated.");
    } finally {
      setBusyId("");
    }
  };

  const recordPayment = async (event) => {
    event.preventDefault();
    setError(""); setNotice("");
    const cents = Math.round(Number(paymentAmount) * 100);
    if (!selectedFine || !Number.isInteger(cents) || cents <= 0 || cents > selectedFine.outstanding_amount_cents) {
      setError("Enter a positive amount no greater than the outstanding fine balance.");
      return;
    }
    setPaymentBusy(true);
    try {
      const response = await api.post("/fines/" + selectedFine.id + "/payments", { amount_cents: cents, idempotency_key: "reception-" + crypto.randomUUID() });
      setNotice(response.data.message || "Cash payment recorded.");
      setPaymentAmount("");
      await loadFines();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Cash payment could not be recorded.");
    } finally { setPaymentBusy(false); }
  };
  const columns = [
    { key: "member", header: "Student", render: (row) => <div><p className="font-medium">{row.member?.full_name || "Member record unavailable"}</p><p className="text-xs text-taupe">{row.member?.email || row.user_id}</p></div> },
    { key: "student_id", header: "Student ID", render: (row) => row.member?.student_id || "—" },
    { key: "booked_at", header: "Booked At", render: (row) => formatDate(row.booked_at) },
    { key: "status", header: "Attendance", render: (row) => <Badge status={row.status.toLowerCase()}>{row.status.replaceAll("_", " ")}</Badge> },
    { key: "actions", header: "Actions", render: (row) => row.status === "CONFIRMED" ? <div className="flex flex-wrap gap-2"><button type="button" disabled={busyId === row.id} onClick={() => handleAttendance(row, "check-in")} className="rounded-md bg-cocoa px-3 py-1.5 text-xs font-medium text-gold-light disabled:opacity-50">Check in</button><button type="button" disabled={busyId === row.id} onClick={() => handleAttendance(row, "no-show")} className="rounded-md border border-brass/50 px-3 py-1.5 text-xs font-medium text-cocoa disabled:opacity-50">No-show</button></div> : "—" },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <p className="text-sm font-medium text-gold-light">Reception desk</p>
        <h1 className="mt-1 !text-cream text-3xl font-semibold">Welcome, {user.name}</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Manage library entry attendance and verify student bookings.</p>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      {loading ? <Loader message="Loading entry slots..." /> : (
        <>
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {[
              { label: "Confirmed", value: confirmedCount },
              { label: "Checked In", value: checkedInCount },
              { label: "No-shows", value: noShowCount },
            ].map((item) => <div key={item.label} className="rounded-xl border border-brass/40 bg-white/70 p-5 shadow-soft"><p className="text-sm text-taupe">{item.label}</p><p className="mt-1 font-display text-3xl font-bold text-cocoa">{item.value}</p></div>)}
          </section>

          <section className="card space-y-4">
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <div><h2 className="text-xl font-semibold">Entry Slots</h2><p className="text-xs text-taupe">Select a slot to review its bookings and attendance.</p></div>
              <button type="button" onClick={() => { setError(""); loadSlots().then((rows) => loadBookings(selectedSlotId || rows[0]?.id)); }} className="rounded-lg border border-brass/50 px-4 py-2 text-sm font-medium text-cocoa">Refresh</button>
            </div>
            {slots.length ? (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {slots.map((slot) => (
                  <button key={slot.id} type="button" onClick={() => setSelectedSlotId(slot.id)} className={`rounded-lg border p-4 text-left transition ${selectedSlotId === slot.id ? "border-brass bg-caramel/20 shadow-brass" : "border-brass/30 bg-white/60 hover:bg-caramel/10"}`}>
                    <div className="flex items-center justify-between gap-2"><span className="font-semibold text-cocoa">{formatDate(slot.starts_at)}</span><Badge status={slot.status.toLowerCase()}>{slot.status}</Badge></div>
                    <p className="mt-1 text-sm text-taupe">Until {formatDate(slot.ends_at)}</p>
                    <p className="mt-2 text-sm font-medium">{slot.booked_count} / {slot.capacity} places booked</p>
                  </button>
                ))}
              </div>
            ) : <p className="text-sm text-taupe">No entry slots have been created yet. A librarian or administrator can create future slots.</p>}
          </section>

          {selectedSlot && (
            <section className="space-y-3">
              <div><h2 className="text-xl font-semibold">Bookings for Selected Slot</h2><p className="text-sm text-taupe">{formatDate(selectedSlot.starts_at)} – {formatDate(selectedSlot.ends_at)}</p></div>
              {bookingLoading ? <Loader message="Loading bookings..." /> : <Table columns={columns} data={bookings} emptyMessage="No students have booked this slot." />}
              <p className="text-xs text-taupe">Check-in is available only during the slot. No-show can be recorded only after the slot ends. The backend enforces both rules.</p>
            </section>
          )}
          <section className="card space-y-4">
            <div><h2 className="text-xl font-semibold">Fine Payments</h2><p className="text-sm text-taupe">Record cash payments received at the reception desk.</p></div>
            {fines.length ? (
              <form onSubmit={recordPayment} className="grid grid-cols-1 gap-4 md:grid-cols-3 md:items-end">
                <div>
                  <label htmlFor="fineAccount" className="mb-1 block text-sm font-medium text-cocoa">Fine account</label>
                  <select id="fineAccount" value={selectedFineId} onChange={(event) => setSelectedFineId(event.target.value)} className="input-field" required>
                    <option value="">Select an outstanding fine</option>
                    {fines.map((fine) => {
                      const member = members.find((item) => item.id === fine.user_id);
                      const memberLabel = member
                        ? member.full_name + (member.student_id ? " (" + member.student_id + ")" : "")
                        : "Member #" + fine.user_id.slice(-6);
                      return <option key={fine.id} value={fine.id}>{memberLabel} · €{(fine.outstanding_amount_cents / 100).toFixed(2)}</option>;
                    })}
                  </select>
                </div>
                <Input label="Cash received (€)" type="number" min="0.01" step="0.01" value={paymentAmount} onChange={(event) => setPaymentAmount(event.target.value)} required helperText={selectedFine ? "Outstanding: €" + (selectedFine.outstanding_amount_cents / 100).toFixed(2) : "Select a fine first."} />
                <Button type="submit" variant="gold" disabled={paymentBusy || !selectedFine} loading={paymentBusy}>Record Payment</Button>
              </form>
            ) : <p className="text-sm text-taupe">There are no unpaid or partially paid fines.</p>}
            <p className="text-xs text-taupe">Payments are recorded as cash transactions. The backend prevents overpayment and stores a unique transaction key.</p>
          </section>
        </>
      )}
    </div>
  );
}

export default ReceptionDashboard;
