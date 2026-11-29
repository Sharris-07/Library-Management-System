import { useEffect, useMemo, useState } from "react";
import SearchBar from "../../components/common/SearchBar";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Modal from "../../components/common/Modal";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const COVER_STYLES = {
  "Computer Science": "from-cocoa to-mocha",
  Databases: "from-mocha to-caramel",
  "Artificial Intelligence": "from-brass-dark to-gold",
  "Systems and Networks": "from-taupe to-cocoa",
};

function Catalogue() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [books, setBooks] = useState([]);
  const [categories, setCategories] = useState(["All"]);
  const [selected, setSelected] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api.get("/books", { params: { limit: 100, q: query.trim() || undefined, category: category === "All" ? undefined : category } })
      .then((response) => {
        if (!active) return;
        const result = response.data.books ?? [];
        setBooks(result);
        setCategories(["All", ...new Set(result.map((book) => book.category).filter(Boolean))]);
        setError("");
      })
      .catch((err) => { if (active) setError(err.response?.data?.error || "The catalogue could not be loaded."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [query, category]);

  const visibleBooks = useMemo(() => books, [books]);

  const openDetails = async (book) => {
    setSelected({ ...book, availability: null, copies: [] });
    setDetailsLoading(true);
    setError("");
    try {
      const response = await api.get(\`/books/\${book.id}\`);
      setSelected(response.data.book);
    } catch (err) {
      setError(err.response?.data?.error || "Book details could not be loaded.");
    } finally {
      setDetailsLoading(false);
    }
  };

  const handleReservation = async () => {
    if (!selected?.id) return;
    setActionLoading(true);
    setError("");
    try {
      const response = await api.post(\`/books/\${selected.id}/reservations\`);
      setNotice(response.data.message || "Reservation added to the waiting queue.");
      setSelected(null);
    } catch (err) {
      setError(err.response?.data?.error || "The reservation could not be created.");
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Book Catalogue</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="mb-4 text-sm text-cream/90">Search the live catalogue by title, author, ISBN, or category.</p>
        <SearchBar value={query} onChange={setQuery} placeholder="Search by title, author, or ISBN" />
      </section>

      {notice && <div className="flex items-center justify-between rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800"><span>{notice}</span><button type="button" onClick={() => setNotice("")} aria-label="Dismiss" className="text-lg leading-none">&times;</button></div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      <div className="flex flex-wrap gap-2">
        {categories.map((name) => (
          <button key={name} type="button" onClick={() => setCategory(name)}
            className={\`rounded-full border px-4 py-1.5 text-sm font-medium transition \${category === name ? "border-brass bg-cocoa text-gold-light shadow-brass" : "border-brass/40 bg-white/60 text-cocoa hover:bg-caramel/20"}\`}>
            {name}
          </button>
        ))}
      </div>

      {loading ? <Loader message="Loading catalogue..." /> : visibleBooks.length === 0 ? (
        <div className="card py-12 text-center text-taupe">No books found in the catalogue.</div>
      ) : (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
          {visibleBooks.map((book) => (
            <article key={book.id} className="flex flex-col overflow-hidden rounded-xl border border-brass/40 bg-white/70 shadow-soft transition hover:-translate-y-1 hover:shadow-brass">
              <div className={\`flex h-36 items-center justify-center bg-gradient-to-br \${COVER_STYLES[book.category] || "from-cocoa to-mocha"}\`}>
                <span className="font-display text-5xl font-bold text-gold-light">{book.title?.charAt(0) || "B"}</span>
              </div>
              <div className="flex flex-1 flex-col p-4">
                <p className="text-xs font-semibold uppercase tracking-wide text-brass-dark">{book.category || "Uncategorised"}</p>
                <h3 className="mt-1 text-base font-semibold leading-snug">{book.title}</h3>
                <p className="mt-1 text-sm text-taupe">{(book.authors || []).join(", ") || "Author not listed"}</p>
                <div className="mt-3"><Badge status="default">Availability shown in details</Badge></div>
                <Button variant="secondary" size="sm" className="mt-4" onClick={() => openDetails(book)}>View Details</Button>
              </div>
            </article>
          ))}
        </div>
      )}

      <Modal isOpen={Boolean(selected)} onClose={() => setSelected(null)} title={selected?.title ?? ""} footer={
        <>
          <Button variant="secondary" onClick={() => setSelected(null)}>Close</Button>
          {selected?.availability?.available_copies === 0 && (
            <Button variant="gold" loading={actionLoading} disabled={detailsLoading} onClick={handleReservation}>Join Reservation Queue</Button>
          )}
        </>
      }>
        {detailsLoading ? <Loader message="Loading book details..." /> : selected && (
          <div className="space-y-3 text-sm">
            <p className="text-cocoa">{selected.description || "No description provided."}</p>
            <dl className="grid grid-cols-3 gap-y-2">
              <dt className="text-taupe">Author(s)</dt><dd className="col-span-2 font-medium">{(selected.authors || []).join(", ") || "—"}</dd>
              <dt className="text-taupe">Category</dt><dd className="col-span-2 font-medium">{selected.category || "—"}</dd>
              <dt className="text-taupe">Publisher</dt><dd className="col-span-2 font-medium">{selected.publisher || "—"}</dd>
              <dt className="text-taupe">ISBN</dt><dd className="col-span-2 font-medium">{selected.isbn || "—"}</dd>
              <dt className="text-taupe">Availability</dt><dd className="col-span-2"><Badge status={selected.availability?.available_copies > 0 ? "available" : "borrowed"}>{selected.availability ? \`\${selected.availability.available_copies} of \${selected.availability.total_copies} available\` : "Not available"}</Badge></dd>
            </dl>
            {selected.availability?.available_copies > 0 && <p className="rounded-lg bg-caramel/20 p-3 text-taupe">A copy is available. Visit the library desk and ask a librarian to issue it to your account.</p>}
            {selected.availability?.total_copies === 0 && <p className="rounded-lg bg-caramel/20 p-3 text-taupe">No physical copies have been registered for this title yet.</p>}
          </div>
        )}
      </Modal>
    </div>
  );
}

export default Catalogue;
