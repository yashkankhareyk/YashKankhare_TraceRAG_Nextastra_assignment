import { useEffect, useMemo, useRef, useState } from "react";
import {
  Archive,
  BookOpen,
  Check,
  ChevronRight,
  CircleAlert,
  Download,
  FilePlus2,
  FileText,
  Globe2,
  LoaderCircle,
  PanelRightClose,
  PanelRightOpen,
  Plus,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { api } from "./api";

const MODES = [
  { value: "auto", label: "Auto", icon: Sparkles },
  { value: "local", label: "Documents", icon: BookOpen },
  { value: "hybrid", label: "Hybrid", icon: Globe2 },
  { value: "web", label: "Web", icon: Search },
];

function formatBytes(value) {
  if (value < 1024 * 1024) return `${Math.ceil(value / 1024)} KB`;
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function StatusDot({ status }) {
  const ready = status === "ready";
  const failed = status === "failed";
  return (
    <span className={`status-dot ${ready ? "ready" : failed ? "failed" : "working"}`}>
      {ready ? <Check size={11} /> : failed ? <CircleAlert size={11} /> : <LoaderCircle size={11} />}
    </span>
  );
}

function SourcePanel({
  collection,
  documents,
  onUpload,
  onDelete,
  selectedDocuments,
  setSelectedDocuments,
  uploading,
}) {
  const inputRef = useRef(null);
  const toggle = (id) => {
    setSelectedDocuments((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  };
  return (
    <aside className="source-panel">
      <div className="brand">
        <div className="brand-mark"><Archive size={19} /></div>
        <div>
          <strong>TraceRAG</strong>
          <span>Evidence studio</span>
        </div>
      </div>

      <div className="panel-heading">
        <div>
          <span className="eyebrow">Knowledge base</span>
          <h2>{collection?.name || "Workspace"}</h2>
        </div>
        <button className="icon-button" onClick={() => inputRef.current?.click()} title="Add files">
          <Plus size={17} />
        </button>
      </div>

      <button className="upload-card" onClick={() => inputRef.current?.click()}>
        {uploading ? <LoaderCircle className="spin" /> : <UploadCloud />}
        <strong>{uploading ? "Adding evidence…" : "Drop or choose files"}</strong>
        <span>PDF, DOCX, image, spreadsheet</span>
      </button>
      <input
        ref={inputRef}
        hidden
        multiple
        type="file"
        accept=".pdf,.docx,.txt,.md,.csv,.xlsx,.png,.jpg,.jpeg"
        onChange={(event) => onUpload([...event.target.files])}
      />

      <div className="document-list">
        <div className="list-label">
          <span>Sources</span>
          <span>{documents.length}</span>
        </div>
        {documents.length === 0 && (
          <div className="empty-small">
            <FilePlus2 size={20} />
            <span>Add a file to begin.</span>
          </div>
        )}
        {documents.map((document) => (
          <div className="document-row" key={document.id}>
            <button
              className="document-main"
              disabled={document.status !== "ready"}
              onClick={() => toggle(document.id)}
            >
              <span className={`select-box ${selectedDocuments.includes(document.id) ? "selected" : ""}`}>
                {selectedDocuments.includes(document.id) && <Check size={12} />}
              </span>
              <FileText size={17} />
              <span className="document-meta">
                <strong title={document.display_name}>{document.display_name}</strong>
                <small>{formatBytes(document.size)} · {document.status}</small>
              </span>
              <StatusDot status={document.status} />
            </button>
            <button className="row-action" onClick={() => onDelete(document.id)} title="Delete">
              <Trash2 size={14} />
            </button>
          </div>
        ))}
      </div>

      <div className="privacy-note">
        <CircleAlert size={15} />
        <span>Free hosted models are for non-confidential demo data.</span>
      </div>
    </aside>
  );
}

function Citation({ citation, onSelect }) {
  return (
    <button className="citation-chip" onClick={() => onSelect(citation)}>
      <span>{citation.id}</span>
      {citation.source_type === "web" ? <Globe2 size={12} /> : <FileText size={12} />}
      {citation.label}
    </button>
  );
}

function Message({ message, onCitation, onGenerate }) {
  const assistant = message.role === "assistant";
  return (
    <article className={`message ${assistant ? "assistant" : "user"}`}>
      <div className="message-author">{assistant ? "TraceRAG" : "You"}</div>
      <div className="message-body">
        {message.content.split("\n").map((line, index) => <p key={index}>{line || "\u00a0"}</p>)}
      </div>
      {assistant && message.citations?.length > 0 && (
        <div className="citation-list">
          {message.citations.map((citation) => (
            <Citation key={citation.id} citation={citation} onSelect={onCitation} />
          ))}
        </div>
      )}
      {assistant && (
        <button className="text-action" onClick={() => onGenerate(message)}>
          <FilePlus2 size={14} /> Generate file
        </button>
      )}
    </article>
  );
}

function EvidenceDrawer({ citation, onClose }) {
  if (!citation) return null;
  return (
    <aside className="evidence-drawer">
      <div className="drawer-head">
        <div>
          <span className="eyebrow">Evidence {citation.id}</span>
          <h3>{citation.label}</h3>
        </div>
        <button className="icon-button" onClick={onClose}><PanelRightClose size={18} /></button>
      </div>
      <div className="evidence-type">
        {citation.source_type === "web" ? <Globe2 size={15} /> : <FileText size={15} />}
        {citation.source_type === "web" ? "Live web source" : "Uploaded document"}
      </div>
      <blockquote>{citation.excerpt}</blockquote>
      {citation.page && <div className="key-value"><span>Page</span><strong>{citation.page}</strong></div>}
      {citation.sheet && <div className="key-value"><span>Sheet</span><strong>{citation.sheet}</strong></div>}
      {citation.retrieved_at && (
        <div className="key-value">
          <span>Retrieved</span><strong>{new Date(citation.retrieved_at).toLocaleString()}</strong>
        </div>
      )}
      {citation.url && (
        <a className="source-link" href={citation.url} target="_blank" rel="noreferrer">
          Open source <ChevronRight size={15} />
        </a>
      )}
    </aside>
  );
}

function ArtifactModal({ message, conversationId, onClose, onCreated }) {
  const [title, setTitle] = useState("Grounded research brief");
  const [format, setFormat] = useState("docx");
  const [instructions, setInstructions] = useState("Create a concise professional report.");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const artifact = await api.createArtifact({
        conversation_id: conversationId,
        message_id: message.id,
        title,
        format,
        instructions,
      });
      onCreated(artifact);
      onClose();
    } catch (reason) {
      setError(reason.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="modal-backdrop">
      <form className="artifact-modal" onSubmit={submit}>
        <span className="eyebrow">Create deliverable</span>
        <h2>Turn this answer into a file</h2>
        <label>Title<input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
        <label>Format
          <select value={format} onChange={(e) => setFormat(e.target.value)}>
            <option value="docx">Word document</option>
            <option value="pdf">PDF</option>
            <option value="md">Markdown</option>
            <option value="txt">Plain text</option>
            <option value="json">JSON</option>
            <option value="csv">CSV</option>
          </select>
        </label>
        <label>Instructions
          <textarea value={instructions} onChange={(e) => setInstructions(e.target.value)} />
        </label>
        {error && <div className="error-banner">{error}</div>}
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>Cancel</button>
          <button className="primary" disabled={busy}>
            {busy ? <LoaderCircle className="spin" size={16} /> : <FilePlus2 size={16} />}
            Create file
          </button>
        </div>
      </form>
    </div>
  );
}

function ArtifactShelf({ artifacts, onRefresh }) {
  if (!artifacts.length) return null;
  return (
    <div className="artifact-shelf">
      <div className="shelf-title"><span>Generated files</span><button onClick={onRefresh}><RefreshCw size={13} /></button></div>
      {artifacts.map((artifact) => (
        <a
          key={artifact.id}
          href={api.downloadUrl(artifact.id, artifact.latest_version)}
          className="artifact-item"
        >
          <span className="file-badge">{artifact.format.toUpperCase()}</span>
          <span><strong>{artifact.title}</strong><small>Version {artifact.latest_version}</small></span>
          <Download size={16} />
        </a>
      ))}
    </div>
  );
}

export default function App() {
  const [collection, setCollection] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [selectedDocuments, setSelectedDocuments] = useState([]);
  const [conversation, setConversation] = useState(null);
  const [messages, setMessages] = useState([]);
  const [mode, setMode] = useState("auto");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [activeCitation, setActiveCitation] = useState(null);
  const [artifactMessage, setArtifactMessage] = useState(null);
  const [artifacts, setArtifacts] = useState([]);
  const endRef = useRef(null);

  const readyCount = useMemo(
    () => documents.filter((document) => document.status === "ready").length,
    [documents],
  );

  const loadDocuments = async (collectionId) => {
    const result = await api.documents(collectionId);
    setDocuments(result.items);
  };
  const loadArtifacts = async (conversationId = conversation?.id) => {
    if (!conversationId) return;
    const result = await api.artifacts(conversationId);
    setArtifacts(result.items);
  };

  useEffect(() => {
    (async () => {
      try {
        let result = await api.collections();
        let active = result.items[0];
        if (!active) {
          active = await api.createCollection({
            name: "Interview workspace",
            description: "Multimodal RAG demonstration",
          });
        }
        setCollection(active);
        await loadDocuments(active.id);
        const created = await api.createConversation({
          collection_id: active.id,
          title: "Grounded research session",
        });
        setConversation(created);
      } catch (reason) {
        setError(reason.message);
      }
    })();
  }, []);

  useEffect(() => {
    const pending = documents.some((document) => ["queued", "processing"].includes(document.status));
    if (!pending || !collection) return undefined;
    const timer = setInterval(() => loadDocuments(collection.id).catch(() => {}), 1500);
    return () => clearInterval(timer);
  }, [documents, collection]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const handleUpload = async (files) => {
    if (!files.length || !collection) return;
    setUploading(true);
    setError("");
    try {
      await api.upload(collection.id, files);
      await loadDocuments(collection.id);
    } catch (reason) {
      setError(reason.message);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Delete this source and its indexed evidence?")) return;
    await api.deleteDocument(id);
    setSelectedDocuments((current) => current.filter((item) => item !== id));
    await loadDocuments(collection.id);
  };

  const ask = async (event) => {
    event.preventDefault();
    if (!query.trim() || !conversation || busy) return;
    const content = query.trim();
    setQuery("");
    setBusy(true);
    setError("");
    setMessages((current) => [...current, { id: `local-${Date.now()}`, role: "user", content }]);
    try {
      const result = await api.ask(conversation.id, {
        content,
        mode,
        document_ids: selectedDocuments,
      });
      const stream = new EventSource(api.eventUrl(result.request_id));
      stream.addEventListener("answer", (eventResult) => {
        const payload = JSON.parse(eventResult.data);
        setMessages((current) => [...current, {
          id: payload.message_id,
          role: "assistant",
          content: payload.content,
          citations: payload.citations,
        }]);
      });
      stream.addEventListener("done", () => {
        stream.close();
        setBusy(false);
      });
      stream.addEventListener("error", (eventResult) => {
        stream.close();
        setBusy(false);
        if (eventResult.data) {
          setError(JSON.parse(eventResult.data).message);
        } else {
          setError("The answer stream was interrupted.");
        }
      });
    } catch (reason) {
      setError(reason.message);
      setBusy(false);
    }
  };

  return (
    <main className="app-shell">
      <SourcePanel
        collection={collection}
        documents={documents}
        onUpload={handleUpload}
        onDelete={handleDelete}
        selectedDocuments={selectedDocuments}
        setSelectedDocuments={setSelectedDocuments}
        uploading={uploading}
      />

      <section className="workspace">
        <header className="topbar">
          <div>
            <span className="eyebrow">Multimodal evidence workspace</span>
            <h1>Ask your sources. Inspect every claim.</h1>
          </div>
          <div className="system-state">
            <span className="pulse" />
            {readyCount} source{readyCount === 1 ? "" : "s"} ready
          </div>
        </header>

        <div className="conversation">
          {messages.length === 0 && (
            <div className="welcome">
              <div className="welcome-icon"><Sparkles /></div>
              <span className="eyebrow">Traceable by design</span>
              <h2>One answer, every piece of evidence.</h2>
              <p>
                Upload documents, scans, images, or spreadsheets. Ask across private sources
                and the live web, then create a cited deliverable.
              </p>
              <div className="prompt-grid">
                <button onClick={() => setQuery("Summarize the key findings and cite each source.")}>
                  <BookOpen size={17} /><span><strong>Build a source brief</strong><small>Summarize with page citations</small></span>
                </button>
                <button onClick={() => { setMode("hybrid"); setQuery("Compare these documents with the latest public information."); }}>
                  <Globe2 size={17} /><span><strong>Check what changed</strong><small>Combine files with live web evidence</small></span>
                </button>
              </div>
            </div>
          )}
          {messages.map((message) => (
            <Message
              key={message.id}
              message={message}
              onCitation={setActiveCitation}
              onGenerate={setArtifactMessage}
            />
          ))}
          {busy && (
            <div className="thinking">
              <LoaderCircle className="spin" size={17} />
              Retrieving and checking evidence…
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="composer-wrap">
          {error && <div className="error-banner"><CircleAlert size={15} />{error}</div>}
          <form className="composer" onSubmit={ask}>
            <textarea
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form.requestSubmit();
                }
              }}
              placeholder={readyCount ? "Ask a grounded question…" : "Upload a source, or use Web mode…"}
              rows={2}
            />
            <div className="composer-bar">
              <div className="mode-switcher">
                {MODES.map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      type="button"
                      key={item.value}
                      className={mode === item.value ? "active" : ""}
                      onClick={() => setMode(item.value)}
                    >
                      <Icon size={14} />{item.label}
                    </button>
                  );
                })}
              </div>
              <button className="send-button" disabled={!query.trim() || busy}>
                <Send size={17} />
              </button>
            </div>
          </form>
          <ArtifactShelf artifacts={artifacts} onRefresh={() => loadArtifacts()} />
        </div>
      </section>

      {activeCitation ? (
        <EvidenceDrawer citation={activeCitation} onClose={() => setActiveCitation(null)} />
      ) : (
        <button className="drawer-hint" title="Evidence appears here">
          <PanelRightOpen size={18} />
        </button>
      )}

      {artifactMessage && (
        <ArtifactModal
          message={artifactMessage}
          conversationId={conversation.id}
          onClose={() => setArtifactMessage(null)}
          onCreated={() => loadArtifacts()}
        />
      )}
    </main>
  );
}

