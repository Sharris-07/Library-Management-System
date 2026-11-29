import { useCallback, useEffect, useState } from "react";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function EntryBooking() {
  const [slots, setSlots] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    const [slotResponse, bookingResponse] = await Promise.all([
      api.get("/entry-slots"),
      api.get("/my/bookings"),
    ]);
    setSlots(slotResponse.data.slots ?? []);
    setBookings(bookingResponse.data.bookings ?? []);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(loadData)
      .catch((requestError) => { if (active) setError(requestError.response?.data?.error || "Entry booking information could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadData]);

  const bookSlot = async (slot) => {
    setBusyId(slot.id);
    setError("");
    setNotice("");
    try {
      const response = await api.post(`/entry-slots/${slot.id}/bookings`);
      setNotice(response.data.message || "Your library entry is booked.");
      await loadData();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "This entry slot could not be booked.");
    } finally {
      setBusyId("");
    }
  };

  const cancelBooking = async (booking) => {
    setBusyId(booking.id);
    setError("");
    setNotice("");
    try {
      const response = await api.post(`/bookings/${booking.id}/cancel`);
      setNotice(response.data.message || "Your booking was cancelled.");
      await loadData();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "This booking could not be cancelled.");
    } finally {
      setBusyId("");
    }
  };

  const activeSlotIds = new Set(bookings.filter((booking) => booking.status === "CONFIRMED").map((booking) => booking.slot_id));

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Library Entry Booking</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Reserve a time slot before visiting the library. Places are limited for each slot.</p>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      {loading ? <Loader message="Loading available entry slots..." /> : (
        <>
          <section className="space-y-3">
            <div><h2 className="text-xl font-semibold">Available Entry Slots</h2><p className="text-sm text-taupe">Choose a future slot with available capacity.</p></div>
            {slots.length ? <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {slots.map((slot) => {
                const alreadyBooked = activeSlotIds.has(slot.id);
                return (
                  <article key={slot.id} className="rounded-xl border border-brass/40 bg-white/70 p-5 shadow-soft">
                    <div className="flex items-start justify-between gap-3"><h3 className="font-semibold text-cocoa">{formatDate(slot.starts_at)}</h3><Badge status={slot.status.toLowerCase()}>{slot.status}</Badge></div>
                    <p className="mt-1 text-sm text-taupe">Ends {formatDate(slot.ends_at)}</p>
                    <p className="mt-3 text-sm font-medium">{slot.available_places} of {slot.capacity} places available</p>
                    <div className="mt-3 h-2 overflow-hidden rounded-full bg-taupe/20"><div className="h-full rounded-full bg-gold-gradient" style={{ width: `${Math.min(100, (slot.booked_count / slot.capacity) * 100)}%` }} /></div>
                    <Button className="mt-4" fullWidth variant="gold" disabled={alreadyBooked || slot.available_places < 1 || Boolean(busyId)} loading={busyId === slot.id} onClick={() => bookSlot(slot)}>{alreadyBooked ? "Already booked" : "Book this slot"}</Button>
                  </article>
                );
              })}
            </div> : <div className="card py-10 text-center text-taupe">No future entry slots are currently available. Please check again later.</div>}
          </section>

          <section className="space-y-3">
            <h2 className="text-xl font-semibold">My Entry Bookings</h2>
            {bookings.length ? <div className="overflow-x-auto rounded-xl border border-brass/40 bg-white/60 shadow-soft"><table className="min-w-full text-left text-sm"><thead className="brass-header"><tr><th className="px-4 py-3">Slot reference</th><th className="px-4 py-3">Booked at</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Action</th></tr></thead><tbody>{bookings.map((booking) => <tr key={booking.id} className="border-t border-brass/20"><td className="px-4 py-3 font-mono text-xs">{booking.slot?.starts_at ? formatDate(booking.slot.starts_at) : booking.slot_id.slice(-8)}</td><td className="px-4 py-3">{formatDate(booking.booked_at)}</td><td className="px-4 py-3"><Badge status={booking.status.toLowerCase()}>{booking.status.replaceAll("_", " ")}</Badge></td><td className="px-4 py-3">{booking.status === "CONFIRMED" ? <Button size="sm" variant="danger" disabled={Boolean(busyId)} loading={busyId === booking.id} onClick={() => cancelBooking(booking)}>Cancel</Button> : "—"}</td></tr>)}</tbody></table></div> : <div className="card py-8 text-center text-taupe">You have not booked a library entry slot.</div>}
            <p className="text-xs text-taupe">A confirmed booking can be cancelled before its slot starts. Reception records attendance at the library desk.</p>
          </section>
        </>
      )}
    </div>
  );
}

export default EntryBooking;
