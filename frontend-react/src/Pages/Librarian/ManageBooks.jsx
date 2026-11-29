import { useEffect, useMemo, useState } from "react";
import SearchBar from "../../components/common/SearchBar";
import Table from "../../components/common/Table";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Modal from "../../components/common/Modal";
import Loader from "../../components/common/Loader";
import api from "../../utils/api";

const EMPTY_FORM = {
  title: "",
  authors: "",
  isbn: "",
  publisher: "",
  category: "",
  publication_year: "",
  copies: "1",
  library_id: "",
  accession_prefix: "",
};

function ManageBooks() {
  const [books, setBooks] = useState([]);
  const [libraries, setLibraries] = useState([]);
  const [query, setQuery] = useState("");
  const [form, setForm] = useState(EMPTY_FORM);
  const [editingBook, setEditingBook] = useState(null);
  const [editForm, setEditForm] = useState({ title: "", authors: "", isbn: "", publisher: "", category: "", publication_year: "" });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = async () => {
    const [bookResponse, libraryResponse] = await Promise.all([
      api.get("/books", { params: { limit: 100 } }),
      api.get("/libraries"),
    ]);
    const bookList = bookResponse.data.books ?? [];
    const detailedBooks = await Promise.all(
      bookList.map(async (book) => {
        try {
          const detail = await api.get(`/books/${book.id}`);
          return { ...book, copy_count: detail.data.book.copies?.length ?? 0 };
        } catch {
          return { ...book, copy_count: "—" };
        }
      })
    );
    setBooks(detailedBooks);
    setLibraries(libraryResponse.data.libraries ?? []);
    setForm((current) => ({
      ...current,
      library_id: current.library_id || libraryResponse.data.libraries?.[0]?.id || "",
    }));
  };

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get("/books", { params: { limit: 100 } }),
      api.get("/libraries"),
    ])
      .then(async ([bookResponse, libraryResponse]) => {
        if (!active) return;
        const bookList = bookResponse.data.books ?? [];
        const detailedBooks = await Promise.all(bookList.map(async (book) => {
          try {
            const detail = await api.get(`/books/${book.id}`);
            return { ...book, copy_count: detail.data.book.copies?.length ?? 0 };
          } catch {
            return { ...book, copy_count: "—" };
          }
        }));
        if (!active) return;
        setBooks(detailedBooks);
        setLibraries(libraryResponse.data.libraries ?? []);
        setForm((current) => ({
          ...current,
          library_id: current.library_id || libraryResponse.data.libraries?.[0]?.id || "",
        }));
      })
      .catch((err) => {
        if (active) setError(err.response?.data?.error || "Books and library locations could not be loaded.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const visibleBooks = useMemo(() => {
    const text = query.trim().toLowerCase();
    return books.filter((book) =>
      !text ||
      book.title?.toLowerCase().includes(text) ||
      (book.authors || []).join(" ").toLowerCase().includes(text) ||
      (book.isbn || "").toLowerCase().includes(text)
    );
  }, [books, query]);

  const updateForm = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleCreate = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");
    const copyCount = Number(form.copies);
    if (!form.title.trim() || !form.authors.trim()) {
      setError("Title and at least one author are required.");
      return;
    }
    if (!Number.isInteger(copyCount) || copyCount < 0 || copyCount > 50) {
      setError("Number of copies must be a whole number between 0 and 50.");
      return;
    }
    if (copyCount > 0 && (!form.library_id || !form.accession_prefix.trim())) {
      setError("Select a library and enter an accession prefix when adding physical copies.");
      return;
    }

    setSaving(true);
    try {
      const payload = {
        title: form.title.trim(),
        authors: form.authors.split(",").map((author) => author.trim()).filter(Boolean),
        isbn: form.isbn.trim() || undefined,
        publisher: form.publisher.trim() || undefined,
        category: form.category.trim() || undefined,
        publication_year: form.publication_year || undefined,
      };
      const created = await api.post("/books", payload);
      const bookId = created.data.book.id;
      let copiesAdded = 0;
      for (let index = 0; index < copyCount; index += 1) {
        const accession = `${form.accession_prefix.trim()}-${Date.now()}-${index + 1}`;
        await api.post(`/books/${bookId}/copies`, {
          library_id: form.library_id,
          accession_number: accession,
        });
        copiesAdded += 1;
      }
      setNotice(`Book created successfully. ${copiesAdded} physical copy/copies added.`);
      setForm({ ...EMPTY_FORM, library_id: libraries[0]?.id || "" });
      await loadData();
    } catch (err) {
      setError(err.response?.data?.error || "The book could not be saved. If the title was created before a copy failed, refresh the list before retrying.");
      try { await loadData(); } catch { /* Keep the original operation error visible. */ }
    } finally {
      setSaving(false);
    }
  };

  const startEdit = (book) => {
    setEditingBook(book);
    setEditForm({ title: book.title || "", authors: (book.authors || []).join(", "), isbn: book.isbn || "", publisher: book.publisher || "", category: book.category || "", publication_year: book.publication_year ? String(book.publication_year) : "" });
    setError(""); setNotice("");
  };

  const saveEdit = async () => {
    if (!editingBook) return;
    const authors = editForm.authors.split(",").map((author) => author.trim()).filter(Boolean);
    if (!editForm.title.trim() || !authors.length) { setError("A title and at least one author are required."); return; }
    setSaving(true); setError(""); setNotice("");
    try {
      await api.patch("/books/" + editingBook.id, {
        title: editForm.title.trim(), authors, isbn: editForm.isbn.trim() || null,
        publisher: editForm.publisher.trim() || null, category: editForm.category.trim() || null,
        publication_year: editForm.publication_year || null,
      });
      setNotice("Book details updated."); setEditingBook(null); await loadData();
    } catch (requestError) {
      setError(requestError.response?.data?.error || "Book details could not be updated.");
    } finally { setSaving(false); }
  };
  const columns = [
    { key: "title", header: "Title", render: (row) => <span className="font-medium">{row.title}</span> },
    { key: "authors", header: "Author(s)", render: (row) => (row.authors || []).join(", ") || "—" },
    { key: "category", header: "Category" },
    { key: "isbn", header: "ISBN" },
    { key: "copy_count", header: "Registered Copies" },
    { key: "actions", header: "Action", render: (row) => <Button size="sm" variant="secondary" onClick={() => startEdit(row)}>Edit details</Button> },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl bg-gradient-to-r from-cocoa via-mocha to-brass p-6 shadow-soft">
        <h1 className="!text-cream text-3xl font-semibold">Manage Books</h1>
        <div className="my-3 h-1 w-16 rounded bg-gold-gradient" />
        <p className="text-sm text-cream/90">Register catalogue titles and add physical copies to a library location.</p>
      </section>

      {notice && <div role="status" className="rounded-lg border border-green-300 bg-green-100 px-4 py-3 text-sm text-green-800">{notice}</div>}
      {error && <div role="alert" className="rounded-lg border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      <section className="card space-y-4">
        <h2 className="text-xl font-semibold text-cocoa">Add a catalogue title</h2>
        <form onSubmit={handleCreate} className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <label className="space-y-1 text-sm font-medium text-cocoa">Title
            <input className="input-field" name="title" value={form.title} onChange={updateForm} required />
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa">Author(s), comma-separated
            <input className="input-field" name="authors" value={form.authors} onChange={updateForm} placeholder="Author One, Author Two" required />
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa">ISBN
            <input className="input-field" name="isbn" value={form.isbn} onChange={updateForm} />
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa">Publisher
            <input className="input-field" name="publisher" value={form.publisher} onChange={updateForm} />
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa">Category
            <input className="input-field" name="category" value={form.category} onChange={updateForm} />
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa">Publication year
            <input className="input-field" name="publication_year" type="number" min="1400" max="2100" value={form.publication_year} onChange={updateForm} />
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa">Number of physical copies (0–50)
            <input className="input-field" name="copies" type="number" min="0" max="50" value={form.copies} onChange={updateForm} />
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa">Library location
            <select className="input-field" name="library_id" value={form.library_id} onChange={updateForm} disabled={libraries.length === 0}>
              {libraries.length === 0 ? <option value="">No library locations available</option> : libraries.map((library) => <option key={library.id} value={library.id}>{library.name} ({library.code})</option>)}
            </select>
          </label>
          <label className="space-y-1 text-sm font-medium text-cocoa md:col-span-2">Accession prefix
            <input className="input-field" name="accession_prefix" value={form.accession_prefix} onChange={updateForm} placeholder="e.g. SRH-CS-BOOK" />
            <span className="block text-xs font-normal text-taupe">Unique accession numbers are generated from this prefix for each physical copy.</span>
          </label>
          <div className="md:col-span-2">
            <Button type="submit" variant="gold" loading={saving} disabled={loading || saving || (libraries.length === 0 && Number(form.copies) > 0)}>Save Book and Copies</Button>
          </div>
        </form>
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-semibold text-cocoa">Catalogue records</h2>
        <div className="md:max-w-md"><SearchBar value={query} onChange={setQuery} placeholder="Search title, author, or ISBN" /></div>
        {loading ? <Loader message="Loading catalogue records..." /> : <Table columns={columns} data={visibleBooks} emptyMessage="No books are registered yet." />}
      </section>
      <p className="text-xs text-taupe">Book metadata can be edited without changing physical-copy records. Archiving and deleting catalogue titles are intentionally not exposed because they could invalidate loan and reservation history.</p>
      <Modal
        isOpen={Boolean(editingBook)}
        onClose={() => { if (!saving) setEditingBook(null); }}
        title="Edit catalogue details"
        footer={<>
          <Button variant="secondary" disabled={saving} onClick={() => setEditingBook(null)}>Cancel</Button>
          <Button variant="gold" loading={saving} disabled={saving} onClick={saveEdit}>Save changes</Button>
        </>}
      >
        <div className="space-y-3">
          <Input label="Title" value={editForm.title} onChange={(event) => setEditForm((current) => ({ ...current, title: event.target.value }))} required />
          <Input label="Authors (comma-separated)" value={editForm.authors} onChange={(event) => setEditForm((current) => ({ ...current, authors: event.target.value }))} required />
          <Input label="ISBN" value={editForm.isbn} onChange={(event) => setEditForm((current) => ({ ...current, isbn: event.target.value }))} />
          <Input label="Publisher" value={editForm.publisher} onChange={(event) => setEditForm((current) => ({ ...current, publisher: event.target.value }))} />
          <Input label="Category" value={editForm.category} onChange={(event) => setEditForm((current) => ({ ...current, category: event.target.value }))} />
          <Input label="Publication year" type="number" min="1400" max="2100" value={editForm.publication_year} onChange={(event) => setEditForm((current) => ({ ...current, publication_year: event.target.value }))} />
          <p className="text-xs text-taupe">Changes affect the catalogue title only. Existing physical copies, loans and reservations keep their references.</p>
        </div>
      </Modal>
    </div>
  );
}

export default ManageBooks;
