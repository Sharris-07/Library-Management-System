import { useCallback, useEffect, useState } from "react";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function EntrySlots() {
  const [slots, setSlots] = useState([]);
  const [libraries, setLibraries] = useState([]);
  const [form, setForm] = useState({ libraryId: "", startsAt: "", endsAt: "", capacity: "30" });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = useCallback(async () => {
    const [slotResponse, libraryResponse] = await Promise.all([
      api.get("/entry-slots/manage"),
      api.get("/libraries"),
    ]);
    setSlots(slotResponse.data.slots ?? []);
    const locations = libraryResponse.data.libraries ?? [];
    setLibraries(locations);
    setForm((current) => ({ ...current, libraryId: current.libraryId || locations[0]?.id || "" }));
  }, []);

  useEffect(() => {
    let active = true;
    Promise.resolve().then(loadData)
      .catch((requestError) => { if (active) setError(requestError.response?.data?.error || "Entry slot data could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadData]);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((previous) => ({ ...previous, [name]: value }));
  };

  const createSlot = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");
    if (!form.startsAt || !form.endsAt || !form.libraryId) {
      setError("Select a library and provide both start and end times.");
      return;
    }
    const starts = new Date(form.startsAt);
    const ends = new Date(form.endsAt);
    if (Number.isNaN(starts.getTime()) || Number.isNaN(ends.getTime()) || ends <= starts) {
      setError("The end time must be later than the start time.");
      return;
    }
    setSaving(true);
    try {
      const response = await api.post("/entry-slots", {
        library_id: form.libraryId,
        starts_at: starts.toISOString(),
        ends_at: ends.toISOString(),
        capacity: Number(form.capacity),
      });
      setNotice(response.data.message || "Entry slot created.");
      setForm((previous) => ({ ...previous, startsAt: "", endsAt: "" }));
      await loadData();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Entry slot could not be created.");
    } finally {
      setSaving(false);
    }
  };

  const updateStatus = async (slot, status) => {
    setBusyId(slot.id);
    setError("");
    setNotice("");
    try {
      const response = await api.patch(`/entry-slots/${slot.id}/status`, { status });
      setNotice(response.data.message || "Entry slot updated.");
      await loadData();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Entry slot status could not be changed.");
    } finally {
      setBusyId("");
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Library Entry Slots</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Create and manage time slots that students can reserve before visiting the library.</p>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      {loading ? <Loader message="Loading entry slots and library locations..." /> : (
        <>
          <form onSubmit={createSlot} className="card max-w-3xl space-y-4">
            <h2 className="text-xl font-semibold">Create Entry Slot</h2>
            <div>
              <label htmlFor="libraryId" className="mb-1 block text-sm font-medium text-cocoa">Library location</label>
              <select id="libraryId" name="libraryId" value={form.libraryId} onChange={handleChange} className="input-field" required>
                <option value="">Select a library</option>
                {libraries.map((library) => <option key={library.id} value={library.id}>{library.name} ({library.code})</option>)}
              </select>
              {!libraries.length && <p className="mt-1 text-xs text-taupe">No active library locations are registered. Add a location before creating entry slots.</p>}
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <Input label="Start date and time" name="startsAt" type="datetime-local" value={form.startsAt} onChange={handleChange} required />
              <Input label="End date and time" name="endsAt" type="datetime-local" value={form.endsAt} onChange={handleChange} required />
              <Input label="Capacity" name="capacity" type="number" min="1" max="500" value={form.capacity} onChange={handleChange} required />
            </div>
            <p className="text-xs text-taupe">Times are converted to ISO timestamps with your local timezone before being sent to the backend. A slot must start in the future.</p>
            <Button type="submit" variant="gold" disabled={saving || !libraries.length} loading={saving}>Create Slot</Button>
          </form>

          <section className="space-y-3">
            <h2 className="text-xl font-semibold">Managed Slots</h2>
            {slots.length ? <div className="overflow-x-auto rounded-xl border border-brass/40 bg-white/60 shadow-soft"><table className="min-w-full text-left text-sm"><thead className="brass-header"><tr><th className="px-4 py-3">Starts</th><th className="px-4 py-3">Ends</th><th className="px-4 py-3">Capacity</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Actions</th></tr></thead><tbody>{slots.map((slot) => <tr key={slot.id} className="border-t border-brass/20"><td className="px-4 py-3">{formatDate(slot.starts_at)}</td><td className="px-4 py-3">{formatDate(slot.ends_at)}</td><td className="px-4 py-3">{slot.booked_count} / {slot.capacity}</td><td className="px-4 py-3"><Badge status={slot.status.toLowerCase()}>{slot.status}</Badge></td><td className="px-4 py-3"><div className="flex flex-wrap gap-2">{slot.status !== "OPEN" && slot.status !== "CANCELLED" && <Button size="sm" variant="gold" disabled={Boolean(busyId)} loading={busyId === slot.id} onClick={() => updateStatus(slot, "OPEN")}>Reopen</Button>}{slot.status === "OPEN" && <Button size="sm" variant="secondary" disabled={Boolean(busyId)} loading={busyId === slot.id} onClick={() => updateStatus(slot, "CLOSED")}>Close</Button>}{["OPEN", "CLOSED"].includes(slot.status) && <Button size="sm" variant="danger" disabled={Boolean(busyId)} loading={busyId === slot.id} onClick={() => updateStatus(slot, "CANCELLED")}>Cancel slot</Button>}</div></td></tr>)}</tbody></table></div> : <div className="card py-10 text-center text-taupe">No entry slots have been created.</div>}
            <p className="text-xs text-taupe">Slots cannot be changed after they start. Existing student bookings remain visible to Reception for attendance processing.</p>
          </section>
        </>
      )}
    </div>
  );
}

export default EntrySlots;
