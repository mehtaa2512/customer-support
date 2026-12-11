import { useEffect, useMemo, useState } from "react";
import { Button, ErrorMessage, Loading, PageHeader } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, type Entry } from "@/lib/types";

export function KnowledgeBasePage() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [savedAt, setSavedAt] = useState("");
  const [dirty, setDirty] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function load() {
    setError("");
    setLoading(true);
    try {
      const rows = await api<Entry[]>("/knowledge-base");
      setEntries(rows);
      if (selectedId !== null && !rows.some((entry) => entry.id === selectedId)) setSelectedId(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load the knowledge base.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  const selected = entries.find((entry) => entry.id === selectedId) ?? null;
  const grouped = useMemo(() => {
    const groups = new Map<string, Entry[]>();
    entries.forEach((entry) => groups.set(entry.section, [...(groups.get(entry.section) ?? []), entry]));
    return [...groups.entries()];
  }, [entries]);

  function choose(entry: Entry) {
    if (dirty && !window.confirm("Discard your unsaved changes?")) return;
    setSelectedId(entry.id);
    setTitle(entry.title);
    setContent(entry.content);
    setDirty(false);
    setSavedAt("");
  }

  async function save(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selectedId === null) return;
    setSaving(true);
    setError("");
    try {
      const updated = await api<Entry>(`/knowledge-base/${selectedId}`, {
        method: "PUT",
        body: JSON.stringify({ title, content }),
      });
      setEntries((current) => current.map((entry) => entry.id === updated.id ? updated : entry));
      setTitle(updated.title);
      setContent(updated.content);
      setDirty(false);
      setSavedAt(formatDate(updated.updated_at));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save this entry.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader eyebrow="SUPPORT CONTENT" title="Knowledge base" description="Edit support guidance stored in your local PostgreSQL database." actions={<Button onClick={() => void load()} disabled={loading}>Refresh</Button>} />
      <ErrorMessage message={error} />
      {loading ? <Loading label="Loading knowledge base…" /> : (
        <div className="knowledge-layout">
          <nav className="knowledge-list" aria-label="Knowledge-base sections">
            {grouped.length ? grouped.map(([section, sectionEntries]) => (
              <div className="knowledge-section" key={section}>
                <p className="section-label">{section.replaceAll("-", " ")}</p>
                {sectionEntries.map((entry) => (
                  <button key={entry.id} className={`knowledge-link ${entry.id === selectedId ? "selected" : ""}`} onClick={() => choose(entry)}>{entry.title}</button>
                ))}
              </div>
            )) : <div className="empty-state">No entries yet. Load them with the seed script.</div>}
          </nav>
          {selected ? (
            <form className="knowledge-editor" onSubmit={save}>
              <div><label htmlFor="entry-title">Entry title</label><input id="entry-title" value={title} maxLength={200} required onChange={(event) => { setTitle(event.target.value); setDirty(true); }} /></div>
              <div className="content-field"><label htmlFor="entry-content">Content</label><textarea id="entry-content" value={content} required onChange={(event) => { setContent(event.target.value); setDirty(true); }} /></div>
              <div className="editor-footer"><span className="save-state">{dirty ? "Unsaved changes" : savedAt ? `Saved ${savedAt}` : `Last updated ${formatDate(selected.updated_at)}`}</span><Button variant="primary" type="submit" disabled={saving || !dirty}>{saving ? "Saving…" : "Save changes ↗"}</Button></div>
            </form>
          ) : <section className="knowledge-editor empty-state">Select an entry to read or edit it.</section>}
        </div>
      )}
    </>
  );
}
