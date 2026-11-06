import {
  useEffect,
  useState,
  type ReactNode,
  type FormEvent,
  type DragEvent,
} from "react";
import {
  Link,
  NavLink,
  Route,
  Routes,
  useNavigate,
  useParams,
} from "react-router-dom";
import axios from "axios";
import {
  BookOpen,
  FolderGit2,
  LayoutDashboard,
  Settings,
  Upload,
  RefreshCw,
  Download,
  AlertTriangle,
  Code2,
  FileText,
  Activity,
  Trash2,
  Bot,
} from "lucide-react";
import MarkdownViewer from "./components/MarkdownViewer";
import AgentsPage from "./components/AgentsPage";
import { statusLabel } from "./labels";
import { api, getProjects, type Project, type Doc } from "./api/client";

function apiErrorMessage(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { detail?: unknown } | undefined;
    if (typeof data?.detail === "string") return data.detail;
    if (error.message) return error.message;
  }
  return fallback;
}
function Shell({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<any>(null);
  useEffect(() => {
    let alive = true;
    const check = () =>
      api
        .get("/health")
        .then((r) => {
          if (alive) setHealth(r.data);
        })
        .catch(() => {
          if (alive) setHealth({ status: "indisponible" });
        });
    check();
    const timer = window.setInterval(check, 30000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);
  const online = health?.status && health.status !== "indisponible";
  return (
    <div className="shell">
      <aside className="sidebar">
        <Link className="brand" to="/">
          <span className="brand-mark">
            <BookOpen size={18} />
          </span>
          <span className="brand-copy">
            AI Documentation Agent
            <small>Inventaire et documentation technique</small>
          </span>
        </Link>
        <div className="nav-label">Espace de travail</div>
        <nav aria-label="Navigation principale">
          <NavLink to="/" end>
            <LayoutDashboard />
            Vue générale
          </NavLink>
          <NavLink to="/projects">
            <FolderGit2 />
            Projets
          </NavLink>
          <NavLink to="/upload">
            <Upload />
            Importer
          </NavLink>
          <NavLink to="/settings">
            <Settings />
            Paramètres
          </NavLink>
        </nav>
        <div className="sidebar-footer">
          <div className="footer-title">Analyse statique</div>
          <p>
            Le code importé n’est jamais exécuté. Les éléments incertains sont
            signalés.
          </p>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <span className="top-context">Documentation technique assistée</span>
          <span className="backend-state" aria-live="polite">
            <i
              className={`status-dot ${online ? "online" : health ? "offline" : ""}`}
            />
            {health
              ? online
                ? "Backend opérationnel"
                : "Backend indisponible"
              : "Vérification du backend…"}
          </span>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </div>
  );
}
function Card({
  label,
  value,
  icon: Icon,
}: {
  label: string;
  value: string | number;
  icon?: typeof FolderGit2;
}) {
  return (
    <div className="stat">
      <span>
        {Icon && (
          <Icon size={13} style={{ verticalAlign: "-2px", marginRight: 5 }} />
        )}
        {label}
      </span>
      <strong>{value}</strong>
    </div>
  );
}
function Empty({
  title,
  text,
  action,
}: {
  title: string;
  text: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Code2 size={19} />
      </div>
      <strong>{title}</strong>
      <p>{text}</p>
      {action && <div style={{ marginTop: 14 }}>{action}</div>}
    </div>
  );
}
function ProjectTable({ projects }: { projects: Project[] }) {
  return (
    <div className="table">
      <div className="row table-head">
        <span>Projet</span>
        <span>Analyses</span>
        <span>Documents</span>
        <span>Créé le</span>
      </div>
      {projects.map((p) => (
        <Link className="row" to={`/projects/${p.id}`} key={p.id}>
          <strong>
            <FolderGit2 size={16} />
            {p.name}
          </strong>
          <span>{p.analyses ?? 0}</span>
          <span>{p.documents ?? 0}</span>
          <span>{new Date(p.created_at).toLocaleDateString("fr-FR")}</span>
        </Link>
      ))}
    </div>
  );
}
function Dashboard() {
  const [data, setData] = useState<any>(null),
    [err, setErr] = useState(""),
    [loading, setLoading] = useState(true);
  useEffect(() => {
    api
      .get("/dashboard")
      .then((r) => setData(r.data))
      .catch(() =>
        setErr("API indisponible. Démarrez le backend puis actualisez."),
      )
      .finally(() => setLoading(false));
  }, []);
  return (
    <>
      <PageHeading
        eyebrow="Espace de travail"
        title="Vue générale"
        description="Suivez l’état réel de vos analyses, de vos écarts et de la documentation."
        action={
          <Link className="button primary" to="/upload">
            <Upload size={16} />
            Importer un projet
          </Link>
        }
      />
      {err && (
        <div role="alert" className="alert error">
          {err}
        </div>
      )}
      <div className="stats">
        <Card
          label="Projets"
          value={loading ? "—" : (data?.project_count ?? 0)}
          icon={FolderGit2}
        />
        <Card
          label="Analyses"
          value={loading ? "—" : (data?.analysis_count ?? 0)}
          icon={Activity}
        />
        <Card
          label="Documents"
          value={loading ? "—" : (data?.document_count ?? 0)}
          icon={FileText}
        />
        <Card
          label="Écarts ouverts"
          value={loading ? "—" : (data?.open_change_count ?? 0)}
          icon={AlertTriangle}
        />
      </div>
      <div className="dashboard-grid">
        <div className="panel">
          <div className="panel-title">
            <h2>Analyses récentes</h2>
            <Link to="/projects">Voir les projets →</Link>
          </div>
          {loading ? (
            <div className="loading">Chargement du tableau de bord…</div>
          ) : data?.recent_analyses?.length ? (
            <div className="dashboard-list">
              {data.recent_analyses.map((item: any) => (
                <Link
                  className="dashboard-row"
                  to={`/projects/${item.project_id}`}
                  key={item.id}
                >
                  <span>
                    <strong>{item.project_name}</strong>
                    <small>
                      {new Date(item.created_at).toLocaleString("fr-FR")}
                    </small>
                  </span>
                  <span className={`state-badge ${item.status}`}>
                    {statusLabel(item.status)}
                    {item.status === "running" ? ` · ${item.progress}%` : ""}
                  </span>
                  {item.error && (
                    <small className="dashboard-error">{item.error}</small>
                  )}
                </Link>
              ))}
            </div>
          ) : (
            <Empty
              title="Aucune analyse"
              text="Importez un projet puis lancez sa première analyse."
              action={
                <Link className="button" to="/upload">
                  Importer un projet
                </Link>
              }
            />
          )}
        </div>
        <div className="stack">
          <div className="panel">
            <div className="panel-title">
              <h2>À actualiser</h2>
              <span className="count-badge">
                {data?.projects_needing_update?.length || 0}
              </span>
            </div>
            {data?.projects_needing_update?.length ? (
              <div className="dashboard-list">
                {data.projects_needing_update.map((item: any) => (
                  <Link
                    className="dashboard-row"
                    to={`/projects/${item.id}`}
                    key={item.id}
                  >
                    <span>
                      <strong>{item.name}</strong>
                      <small>{item.reason}</small>
                    </span>
                    <RefreshCw size={15} />
                  </Link>
                ))}
              </div>
            ) : (
              <p className="muted">
                Aucun projet détecté comme nécessitant une nouvelle génération.
              </p>
            )}
            <small className="muted">{data?.freshness_basis}</small>
          </div>
          <div className="panel">
            <h2>Traitements en cours</h2>
            {data?.active_analyses?.length ? (
              <div className="dashboard-list">
                {data.active_analyses.map((item: any) => (
                  <Link
                    className="dashboard-row"
                    to={`/projects/${item.project_id}`}
                    key={item.id}
                  >
                    <span>
                      <strong>{item.project_name}</strong>
                      <small>
                        {statusLabel(item.status)} · {item.progress}%
                      </small>
                    </span>
                    <Activity size={15} />
                  </Link>
                ))}
              </div>
            ) : (
              <p className="muted">Aucun traitement actif.</p>
            )}
          </div>
          {data?.recent_failures?.length > 0 && (
            <div className="panel">
              <h2>Dernières erreurs</h2>
              {data.recent_failures.map((item: any) => (
                <Link
                  className="dashboard-row"
                  to={`/projects/${item.project_id}`}
                  key={item.id}
                >
                  <span>
                    <strong>{item.project_name}</strong>
                    <small className="dashboard-error">
                      {item.error || "Cause non précisée"}
                    </small>
                  </span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
      <div className="notice">
        <AlertTriangle size={17} />
        La fraîcheur est estimée par comparaison des dates d’analyse et de
        génération. Les résultats du scanner décrivent les éléments
        effectivement détectés.
      </div>
    </>
  );
}
function Projects() {
  const [items, setItems] = useState<Project[]>([]),
    [err, setErr] = useState(""),
    [loading, setLoading] = useState(true);
  useEffect(() => {
    getProjects()
      .then(setItems)
      .catch(() => setErr("Impossible de charger les projets."))
      .finally(() => setLoading(false));
  }, []);
  return (
    <>
      <PageHeading
        eyebrow="Espace de travail"
        title="Projets"
        description="Retrouvez les projets importés et leur documentation."
        action={
          <Link className="button primary" to="/upload">
            <Upload size={16} />
            Importer
          </Link>
        }
      />
      {err && (
        <div role="alert" className="alert error">
          {err}
        </div>
      )}
      <div className="panel">
        {loading ? (
          <div className="loading">Chargement des projets…</div>
        ) : items.length ? (
          <ProjectTable projects={items} />
        ) : (
          <Empty
            title="Aucun projet disponible"
            text="Les projets importés apparaîtront ici."
            action={
              <Link className="button" to="/upload">
                Importer un projet
              </Link>
            }
          />
        )}
      </div>
    </>
  );
}
function UploadPage() {
  const [file, setFile] = useState<File | null>(null),
    [busy, setBusy] = useState(false),
    [msg, setMsg] = useState(""),
    [drag, setDrag] = useState(false),
    nav = useNavigate();
  function choose(f?: File) {
    if (!f) return;
    if (!f.name.toLowerCase().endsWith(".zip")) {
      setFile(null);
      setMsg("Format non pris en charge. Sélectionnez une archive .zip.");
      return;
    }
    setMsg("");
    setFile(f);
  }
  function drop(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    setDrag(false);
    choose(e.dataTransfer.files[0]);
  }
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file || busy) return;
    setBusy(true);
    setMsg("");
    try {
      const form = new FormData();
      form.append("file", file);
      const p = (await api.post("/projects/upload", form)).data;
      nav(`/projects/${p.id}`);
    } catch (e: any) {
      setMsg(
        e.response?.data?.detail ||
          "Import impossible : vérifiez l’archive et la connexion au backend.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeading
        eyebrow="Nouveau projet"
        title="Importer un projet"
        description="Ajoutez une archive ZIP pour analyser sa structure et générer sa documentation."
      />
      <form className="panel upload" onSubmit={submit}>
        <label
          className={`drop ${drag ? "dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDrag(true);
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={drop}
        >
          <Upload size={27} />
          <strong>{file ? file.name : "Déposez votre archive ici"}</strong>
          <span>
            {file
              ? "Cliquez pour choisir une autre archive"
              : "ou cliquez pour parcourir · ZIP uniquement"}
          </span>
          <input
            aria-label="Choisir une archive ZIP"
            type="file"
            accept=".zip,application/zip"
            onChange={(e) => choose(e.target.files?.[0])}
          />
        </label>
        {file && (
          <div className="file-meta">
            {(file.size / 1024 / 1024).toFixed(2)} Mo · Archive prête à importer
          </div>
        )}
        <div className="notice" style={{ marginTop: 14 }}>
          <AlertTriangle size={16} />
          Les fichiers secrets sont écartés et le code importé n’est jamais
          exécuté. La limite de taille est définie côté serveur.
        </div>
        {msg && (
          <div role="alert" className="alert error" style={{ marginTop: 14 }}>
            {msg}
          </div>
        )}
        <div className="upload-actions">
          <button className="button primary" disabled={!file || busy}>
            <Upload size={15} />
            {busy ? "Import en cours…" : "Importer le projet"}
          </button>
        </div>
      </form>
    </>
  );
}
function ProjectDetail() {
  const { id = "" } = useParams(),
    nav = useNavigate(),
    [project, setProject] = useState<any>(),
    [structure, setStructure] = useState<any>(),
    [docs, setDocs] = useState<Doc[]>([]),
    [selectedDoc, setSelectedDoc] = useState(""),
    [selectedIds, setSelectedIds] = useState<string[]>([]),
    [comparison, setComparison] = useState<any>(null),
    [issues, setIssues] = useState<any[]>([]),
    [history, setHistory] = useState<any>({ analyses: [], generations: [] }),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(""),
    [showDeleteModal, setShowDeleteModal] = useState(false),
    [generationPreview, setGenerationPreview] = useState<any>(null),
    [previewDoc, setPreviewDoc] = useState(""),
    [loading, setLoading] = useState(true);
  async function load() {
    const [p, d, i, h] = await Promise.all([
      api.get(`/projects/${id}`),
      api.get(`/projects/${id}/documentation`),
      api.get(`/projects/${id}/issues`),
      api.get(`/projects/${id}/history`),
    ]);
    setProject(p.data);
    setDocs(d.data);
    setSelectedDoc((current) =>
      d.data.some((doc: Doc) => doc.id === current)
        ? current
        : d.data[0]?.id || "",
    );
    setSelectedIds([]);
    setIssues(i.data);
    setHistory(h.data);
    try {
      setStructure((await api.get(`/projects/${id}/structure`)).data);
    } catch {
      setStructure(null);
    }
  }
  useEffect(() => {
    setLoading(true);
    load()
      .catch(() => setMessage("Impossible de charger le projet."))
      .finally(() => setLoading(false));
  }, [id]);
  async function analyze() {
    if (busy) return;
    setBusy("analyze");
    let analysisId = "";
    try {
      const r = (await api.post(`/projects/${id}/analyze`)).data;
      analysisId = r.analysis_id;
      setMessage(`Analyse ${r.status} : ${analysisId}`);
    } catch (error) {
      setMessage(
        `Échec du lancement : ${apiErrorMessage(error, "Vérifiez la connexion au backend.")}`,
      );
      setBusy("");
      return;
    }
    try {
      for (let n = 0; n < 60; n++) {
        await new Promise((r) => setTimeout(r, 800));
        const a = (await api.get(`/analyses/${analysisId}`)).data;
        if (a.status === "completed" || a.status === "failed") {
          setMessage(
            a.status === "completed"
              ? "Analyse terminée."
              : `Analyse échouée : ${a.error || "cause non précisée"}`,
          );
          await load();
          return;
        }
      }
      setMessage(
        `Analyse ${analysisId} toujours en cours. Consultez l’historique dans quelques instants.`,
      );
    } catch (error) {
      setMessage(
        `Analyse ${analysisId} lancée, mais son suivi a échoué : ${apiErrorMessage(error, "connexion au backend interrompue")}`,
      );
    } finally {
      setBusy("");
    }
  }
  async function generate() {
    if (busy) return;
    setBusy("generate");
    try {
      await api.post(`/projects/${id}/generate`);
      setMessage("Documentation générée.");
      await load();
    } catch {
      setMessage("Génération impossible : lancez une analyse terminée.");
    } finally {
      setBusy("");
    }
  }
  async function updateChangeStatus(changeId: string, status: string) {
    try {
      await api.patch(`/projects/${id}/changes/${changeId}`, { status });
      setComparison((current: any) =>
        current
          ? {
              ...current,
              changes: current.changes.map((change: any) =>
                change.id === changeId ? { ...change, status } : change,
              ),
            }
          : current,
      );
      setMessage("Statut de l’écart mis à jour.");
    } catch (error) {
      setMessage(
        apiErrorMessage(
          error,
          "Impossible de modifier le statut de cet écart.",
        ),
      );
    }
  }
  async function compare() {
    if (busy) return;
    setBusy("compare");
    try {
      const r = (await api.post(`/projects/${id}/compare`)).data;
      setComparison(r);
      setMessage(
        `${r.changes.length} changement(s) détecté(s). Les empreintes ne détectent pas tout changement sémantique.`,
      );
    } catch (e: any) {
      setMessage(e.response?.data?.detail || "Comparaison impossible.");
    } finally {
      setBusy("");
    }
  }
  async function removeProject() {
    if (busy) return;
    setBusy("delete");
    try {
      await api.delete("/projects/" + id);
      nav("/projects", { replace: true });
    } catch (error) {
      setMessage(
        "Suppression impossible : " +
          apiErrorMessage(
            error,
            "Réessayez après la fin de toute analyse en cours.",
          ),
      );
      setShowDeleteModal(false);
    } finally {
      setBusy("");
    }
  }
  async function apply() {
    const ids = selectedIds;
    if (!ids.length) {
      setMessage("Sélectionnez les documents à valider.");
      return;
    }
    if (busy) return;
    setBusy("apply");
    try {
      const r = (await api.post(`/projects/${id}/apply`, { document_ids: ids }))
        .data;
      setMessage(`${r.count} document(s) validé(s) et appliqué(s).`);
    } catch (e: any) {
      setMessage(e.response?.data?.detail || "Validation impossible.");
    } finally {
      setBusy("");
    }
  }
  async function previewGeneration(generationId: string) {
    if (busy) return;
    setBusy("preview");
    try {
      const response = await api.get(
        `/projects/${id}/generations/${generationId}`,
      );
      setGenerationPreview(response.data);
      setPreviewDoc(response.data.documents[0]?.path || "");
      setMessage("Aperçu de version chargé.");
    } catch (error) {
      setMessage(
        apiErrorMessage(error, "Impossible de charger cette version."),
      );
    } finally {
      setBusy("");
    }
  }
  async function restoreGeneration(generationId: string) {
    if (
      busy ||
      !window.confirm(
        "Restaurer cette version documentaire ? Les fichiers modifiés manuellement seront protégés.",
      )
    )
      return;
    setBusy("restore");
    try {
      const response = await api.post(
        `/projects/${id}/generations/${generationId}/restore`,
      );
      setGenerationPreview(null);
      setMessage(`${response.data.count} document(s) restauré(s).`);
      await load();
    } catch (error) {
      setMessage(apiErrorMessage(error, "Restauration impossible."));
    } finally {
      setBusy("");
    }
  }
  if (loading)
    return <div className="panel loading">Chargement du projet…</div>;
  if (!project)
    return (
      <>
        <div role="alert" className="alert error">
          {message || "Projet introuvable ou backend indisponible."}
        </div>
        <Link className="button" to="/projects">
          Retour aux projets
        </Link>
      </>
    );
  return (
    <>
      <PageHeading
        eyebrow="Projet"
        title={project.name}
        description={`Créé le ${new Date(project.created_at).toLocaleString("fr-FR")}`}
        action={
          <div className="actions">
            <button className="button" onClick={analyze} disabled={!!busy}>
              <RefreshCw size={15} />
              {busy === "analyze" ? "Analyse…" : "Analyser"}
            </button>
            <button
              className="button primary"
              onClick={generate}
              disabled={!!busy}
            >
              {busy === "generate" ? "Génération…" : "Générer la documentation"}
            </button>
            <Link className="button" to={`/projects/${id}/agents`}>
              <Bot size={15} />
              Workflow multi-agents
            </Link>
            <a className="button" href={`/api/projects/${id}/download`}>
              <Download size={15} />
              Télécharger
            </a>
            <button
              className="button danger"
              onClick={() => setShowDeleteModal(true)}
              disabled={!!busy}
            >
              <Trash2 size={15} />
              {busy === "delete" ? "Suppression…" : "Supprimer le projet"}
            </button>
          </div>
        }
      />
      {message && (
        <div role="status" className="alert">
          {message}
        </div>
      )}
      {showDeleteModal && (
        <div
          className="swal-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget && !busy)
              setShowDeleteModal(false);
          }}
        >
          <section
            className="swal-modal"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="delete-project-title"
            aria-describedby="delete-project-description"
          >
            <div className="swal-icon">
              <Trash2 size={25} />
            </div>
            <h2 id="delete-project-title">Supprimer ce projet ?</h2>
            <p id="delete-project-description">
              Le projet <strong>{project.name}</strong>, ses analyses et sa
              documentation générée seront supprimés définitivement.
            </p>
            <div className="swal-actions">
              <button
                className="button"
                autoFocus
                onClick={() => setShowDeleteModal(false)}
                disabled={busy === "delete"}
              >
                Annuler
              </button>
              <button
                className="button danger-solid"
                onClick={removeProject}
                disabled={busy === "delete"}
              >
                <Trash2 size={15} />
                {busy === "delete" ? "Suppression…" : "Oui, supprimer"}
              </button>
            </div>
          </section>
        </div>
      )}
      <div className="stats">
        <Card label="Statut" value={statusLabel(project.status)} />
        <Card label="Analyses" value={project.analysis_count ?? 0} />
        <Card label="Documents" value={docs.length} />
        <Card label="Points d’attention" value={issues.length} />
      </div>
      <div className="grid">
        <div className="panel">
          <h2>
            <Code2 size={17} />
            Structure et analyse
          </h2>
          {structure ? (
            <>
              <div className="chips">
                {Object.entries(structure.languages || {}).map(([k, v]) => (
                  <span className="chip" key={k}>
                    {k}: {String(v)}
                  </span>
                ))}
              </div>
              <h3>Fichiers</h3>
              <ul className="filelist">
                {structure.files?.slice(0, 120).map((f: any) => (
                  <li key={f.path}>
                    <code>{f.path}</code>
                    <small>
                      {f.language || "configuration"} · {f.sha256?.slice(0, 10)}
                    </small>
                  </li>
                ))}
              </ul>
              <h3>Symboles détectés ({structure.symbols?.length || 0})</h3>
              <ul className="filelist">
                {structure.symbols?.slice(0, 80).map((s: any, i: number) => (
                  <li key={i}>
                    <code>{s.signature}</code>
                    <small>
                      {s.kind} · {s.source.file}:{s.source.line}
                    </small>
                  </li>
                ))}
              </ul>
              <h3>Endpoints ({structure.endpoints?.length || 0})</h3>
              <ul className="filelist">
                {structure.endpoints?.map((e: any, i: number) => (
                  <li key={i}>
                    <code>
                      {e.method} {e.path}
                    </code>
                    <small>
                      {e.source.file}:{e.source.line}
                    </small>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <Empty
              title="Analyse requise"
              text="Lancez une analyse pour parcourir les fichiers et symboles."
            />
          )}
        </div>
        <div className="stack">
          <div className="panel">
            <h2>
              <BookOpen size={17} />
              Documentation générée
            </h2>
            {docs.length ? (
              <>
                <select
                  className="doc-select"
                  aria-label="Document à prévisualiser"
                  value={selectedDoc}
                  onChange={(e) => setSelectedDoc(e.target.value)}
                >
                  {docs.map((d) => (
                    <option value={d.id} key={d.id}>
                      {d.path}
                    </option>
                  ))}
                </select>
                <div className="markdown">
                  <MarkdownViewer
                    content={
                      docs.find((d) => d.id === selectedDoc)?.content || ""
                    }
                  />
                </div>
                <h3>Documents à appliquer</h3>
                {docs.map((d) => (
                  <label className="doc-check" key={d.id}>
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(d.id)}
                      onChange={(e) =>
                        setSelectedIds((current) =>
                          e.target.checked
                            ? [...current, d.id]
                            : current.filter((id) => id !== d.id),
                        )
                      }
                    />
                    <span className="mono">{d.path}</span>
                  </label>
                ))}
                <button
                  className="button"
                  style={{ marginTop: 12 }}
                  onClick={apply}
                  disabled={!!busy || !selectedIds.length}
                >
                  {busy === "apply"
                    ? "Application…"
                    : "Valider et appliquer les documents"}
                </button>
              </>
            ) : (
              <Empty
                title="Pas encore de documents"
                text="Générez la documentation après l’analyse."
              />
            )}
          </div>
          <div className="panel">
            <div className="panel-title">
              <h2>Écarts et historique</h2>
              <button className="button" onClick={compare} disabled={!!busy}>
                <RefreshCw size={13} />
                {busy === "compare" ? "Comparaison…" : "Comparer les analyses"}
              </button>
            </div>
            {comparison && (
              <div className="diff-list">
                {comparison.changes.length ? (
                  comparison.changes.map((c: any, index: number) => (
                    <div className="issue" key={c.id || index}>
                      <strong>{c.type}</strong>
                      <code>
                        {c.file ||
                          c.document ||
                          JSON.stringify(c.endpoint || "")}
                      </code>
                      <small>{c.proposal}</small>
                      <select
                        className="change-status"
                        aria-label={`Status ${c.type} ${index + 1}`}
                        value={c.status || "nouveau"}
                        onChange={(event) =>
                          updateChangeStatus(c.id, event.target.value)
                        }
                      >
                        <option value="nouveau">Nouveau</option>
                        <option value="à examiner">À examiner</option>
                        <option value="accepté">Accepté</option>
                        <option value="corrigé">Corrigé</option>
                        <option value="ignoré">Ignoré</option>
                        <option value="résolu">Résolu</option>
                      </select>
                    </div>
                  ))
                ) : (
                  <p className="muted">Aucun changement de fichier détecté.</p>
                )}
                <small className="muted">{comparison.semantic_changes}</small>
              </div>
            )}
            {issues.length ? (
              issues.map((i) => (
                <p className="issue" key={i.id}>
                  <AlertTriangle size={14} />
                  {i.message}
                </p>
              ))
            ) : (
              <p className="muted">Aucune incohérence enregistrée.</p>
            )}
            <h3>Historique des analyses</h3>
            {history.analyses.length ? (
              history.analyses.map((item: any) => (
                <p className="history-row" key={item.id}>
                  <strong>{statusLabel(item.status)}</strong>
                  <span>
                    {new Date(item.created_at).toLocaleString("fr-FR")}
                  </span>
                  <small>
                    {item.files} fichiers · {item.symbols} symboles
                  </small>
                </p>
              ))
            ) : (
              <p className="muted">Aucune analyse enregistrée.</p>
            )}
            <h3>Générations</h3>
            {history.generations.length ? (
              history.generations.map((item: any) => (
                <div className="history-row" key={item.id}>
                  <strong>{item.provider}</strong>
                  <span>
                    {new Date(item.created_at).toLocaleString("fr-FR")}
                  </span>
                  <small>{item.document_count || 0} documents</small>
                  <div className="actions">
                    <button
                      className="button"
                      onClick={() => previewGeneration(item.id)}
                      disabled={!!busy}
                    >
                      Prévisualiser
                    </button>
                    <button
                      className="button"
                      onClick={() => restoreGeneration(item.id)}
                      disabled={!!busy || !item.document_count}
                    >
                      Restaurer
                    </button>
                  </div>
                </div>
              ))
            ) : (
              <p className="muted">Aucune génération enregistrée.</p>
            )}
            {generationPreview && (
              <div className="version-preview">
                <div className="panel-title">
                  <strong>
                    Version du{" "}
                    {new Date(generationPreview.created_at).toLocaleString(
                      "fr-FR",
                    )}
                  </strong>
                  <button
                    className="button"
                    onClick={() => setGenerationPreview(null)}
                  >
                    Fermer
                  </button>
                </div>
                <p className="muted">
                  {
                    generationPreview.documents.filter(
                      (candidate: any) =>
                        !docs.some(
                          (current) =>
                            current.path === candidate.path &&
                            current.content === candidate.content,
                        ),
                    ).length
                  }{" "}
                  document(s) diffèrent du contenu actuel.
                </p>
                <select
                  className="doc-select"
                  aria-label="Preview document"
                  value={previewDoc}
                  onChange={(event) => setPreviewDoc(event.target.value)}
                >
                  {generationPreview.documents.map((doc: any) => (
                    <option key={doc.path} value={doc.path}>
                      {doc.path}
                    </option>
                  ))}
                </select>
                <div className="markdown">
                  <MarkdownViewer
                    content={
                      generationPreview.documents.find(
                        (doc: any) => doc.path === previewDoc,
                      )?.content || ""
                    }
                  />
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
function SettingsPage() {
  const [state, setState] = useState<any>(null),
    [loading, setLoading] = useState(true);
  useEffect(() => {
    api
      .get("/health")
      .then((r) => setState(r.data))
      .catch(() => setState({ status: "indisponible" }))
      .finally(() => setLoading(false));
  }, []);
  return (
    <>
      <PageHeading
        eyebrow="Configuration"
        title="Paramètres"
        description="Consultez la configuration active fournie par le backend."
      />
      <div className="panel">
        <h2>
          <Settings size={17} />
          État des services
        </h2>
        {loading ? (
          <div className="loading">Lecture de la configuration…</div>
        ) : (
          <div className="settings-grid">
            <div className="setting">
              <span>Backend</span>
              <strong>{state?.status || "Indisponible"}</strong>
            </div>
            <div className="setting">
              <span>Mode de fonctionnement</span>
              <strong>{state?.mode || "Non communiqué"}</strong>
            </div>
            <div className="setting">
              <span>Fournisseur IA</span>
              <strong>{state?.provider || "Configuration serveur"}</strong>
            </div>
          </div>
        )}
        <p className="muted" style={{ lineHeight: 1.6, marginTop: 16 }}>
          Le fournisseur est configuré côté backend pour protéger les clés API.
          Le mode déterministe fonctionne sans service externe.
        </p>
      </div>
    </>
  );
}
export default function App() {
  return (
    <Shell>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/projects/:id" element={<ProjectDetail />} />
        <Route path="/projects/:id/agents" element={<AgentsPage />} />
        <Route path="/upload" element={<UploadPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Dashboard />} />
      </Routes>
    </Shell>
  );
}
