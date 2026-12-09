import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import axios from "axios";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  CircleSlash,
  FileText,
  Play,
  RotateCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { api } from "../api/client";
import type {
  AgentResult,
  AgentRunDetail,
  AgentRunSummary,
  PipelineInfo,
  TraceEvent,
} from "../api/client";
import { TRACE_LABELS, formatDuration, statusLabel } from "../labels";
import MarkdownViewer from "./MarkdownViewer";

const FACT_LABELS: Record<string, string> = {
  files: "fichiers",
  symbols: "symboles",
  imports: "imports",
  endpoints: "endpoints",
  cycles: "cycles",
  conflicts: "conflits",
  documents: "documents",
  score: "% de conformité",
  errors: "erreurs",
  warnings: "avertissements",
  ai_enriched_modules: "modules enrichis par IA",
  classified_files: "fichiers classés",
  ai_classified_files: "fichiers classés par IA",
};

function facts(summary: Record<string, unknown>) {
  return Object.entries(summary)
    .filter(([key, value]) => key in FACT_LABELS && typeof value === "number")
    .slice(0, 4)
    .map(([key, value]) => ({
      label: FACT_LABELS[key],
      value: value as number,
    }));
}

function errorText(error: unknown, fallback: string) {
  if (axios.isAxiosError(error)) {
    const detail = (error.response?.data as { detail?: unknown } | undefined)
      ?.detail;
    if (typeof detail === "string") return detail;
  }
  return fallback;
}

function StatusIcon({ status }: { status: AgentResult["status"] }) {
  if (status === "ok") return <CheckCircle2 size={16} aria-hidden="true" />;
  if (status === "failed") return <XCircle size={16} aria-hidden="true" />;
  return <CircleSlash size={16} aria-hidden="true" />;
}

function Pipeline({
  pipeline,
  results,
}: {
  pipeline: PipelineInfo;
  results: AgentResult[] | null;
}) {
  return (
    <section className="panel" aria-labelledby="pipeline-title">
      <div className="orchestrator">
        <div>
          <h2 id="pipeline-title">{pipeline.orchestrator.title}</h2>
          <p>{pipeline.orchestrator.responsibility}</p>
        </div>
        <span className="chip">
          <RotateCw size={12} aria-hidden="true" />
          {pipeline.max_retries} relance(s) · attente de départ{" "}
          {pipeline.backoff_seconds} s
        </span>
      </div>
      <ol className="pipeline" aria-label="Pipeline des agents">
        {pipeline.agents.map((agent) => {
          const result = results?.find((r) => r.agent === agent.name);
          const state = result?.status ?? "idle";
          return (
            <li className={`agent ${state}`} key={agent.name}>
              <div className="agent-head">
                <strong>{agent.title}</strong>
                <span className={`pill ${state}`}>
                  {result && <StatusIcon status={result.status} />}
                  {result ? statusLabel(result.status) : "Prêt"}
                </span>
              </div>
              <p>{agent.responsibility}</p>
              {result && (
                <>
                  {result.status !== "skipped" && (
                    <div className="agent-meta">
                      <span>
                        {result.attempts} essai{result.attempts > 1 ? "s" : ""}
                      </span>
                      <span>{formatDuration(result.duration_ms)}</span>
                    </div>
                  )}
                  {result.error && (
                    <p
                      className={
                        result.status === "failed"
                          ? "agent-error"
                          : "agent-note"
                      }
                      role={result.status === "failed" ? "alert" : undefined}
                    >
                      {result.error}
                    </p>
                  )}
                  <dl className="facts">
                    {facts(result.summary).map((fact) => (
                      <div key={fact.label}>
                        <dt>{fact.label}</dt>
                        <dd>{fact.value}</dd>
                      </div>
                    ))}
                  </dl>
                </>
              )}
              <div className="agent-io">
                {agent.consumes.length > 0 && (
                  <span>Reçoit : {agent.consumes.join(", ")}</span>
                )}
                <span>Produit : {agent.produces.join(", ")}</span>
                {!agent.critical && <span>Non bloquant</span>}
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

function Trace({ events }: { events: TraceEvent[] }) {
  const start = events.length ? new Date(events[0].at).getTime() : 0;
  return (
    <section className="panel" aria-labelledby="trace-title">
      <h2 id="trace-title">Trace des échanges</h2>
      <ol className="trace">
        {events.map((event) => (
          <li className={`trace-item ${event.event}`} key={event.seq}>
            <time className="mono">
              +{Math.max(0, new Date(event.at).getTime() - start)} ms
            </time>
            <div>
              <strong>{TRACE_LABELS[event.event] ?? event.event}</strong>
              <span className="trace-route">
                {event.agent}
                {event.to_agent ? ` → ${event.to_agent}` : ""}
                {event.attempt ? ` · essai ${event.attempt}` : ""}
              </span>
              {event.detail && <p>{event.detail}</p>}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

export default function AgentsPage() {
  const { id } = useParams();
  const [pipeline, setPipeline] = useState<PipelineInfo | null>(null);
  const [projectName, setProjectName] = useState("");
  const [runs, setRuns] = useState<AgentRunSummary[]>([]);
  const [run, setRun] = useState<AgentRunDetail | null>(null);
  const [documentPath, setDocumentPath] = useState("");
  const [running, setRunning] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const show = useCallback((detail: AgentRunDetail) => {
    setRun(detail);
    setDocumentPath(
      detail.documents.find((d) => d.path === "README.md")?.path ??
        detail.documents[0]?.path ??
        "",
    );
  }, []);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const [pipelineResponse, runsResponse] = await Promise.all([
          api.get<PipelineInfo>("/agents/pipeline"),
          api.get<AgentRunSummary[]>(`/projects/${id}/agents/runs`),
        ]);
        if (!alive) return;
        setPipeline(pipelineResponse.data);
        setRuns(runsResponse.data);
        api
          .get<{ name: string }>(`/projects/${id}`)
          .then((r) => alive && setProjectName(r.data.name))
          .catch(() => undefined);
        if (runsResponse.data.length) {
          const detail = await api.get<AgentRunDetail>(
            `/projects/${id}/agents/runs/${runsResponse.data[0].id}`,
          );
          if (alive) show(detail.data);
        }
      } catch (e) {
        if (alive) setError(errorText(e, "Impossible de charger les agents."));
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [id, show]);

  async function launch() {
    setRunning(true);
    setError("");
    try {
      const detail = await api.post<AgentRunDetail>(
        `/projects/${id}/agents/run`,
      );
      show(detail.data);
      setRuns((current) => [detail.data, ...current]);
    } catch (e) {
      setError(errorText(e, "Le workflow n'a pas pu être exécuté."));
    } finally {
      setRunning(false);
    }
  }

  async function select(runId: string) {
    try {
      const detail = await api.get<AgentRunDetail>(
        `/projects/${id}/agents/runs/${runId}`,
      );
      show(detail.data);
    } catch (e) {
      setError(errorText(e, "Exécution introuvable."));
    }
  }

  const document = run?.documents.find((d) => d.path === documentPath);
  return (
    <>
      <Link className="back-link" to={`/projects/${id}`}>
        <ArrowLeft size={14} aria-hidden="true" />
        {projectName || "Retour au projet"}
      </Link>
      <div className="heading">
        <div>
          <h1>Workflow multi-agents</h1>
          <p>
            Des agents spécialisés analysent le code, classent les fichiers,
            identifient l’API, rédigent et vérifient la documentation. Le pipeline
            classique reste disponible sur la page du projet.
          </p>
        </div>
        <button
          className="button primary"
          onClick={launch}
          disabled={running || loading || !pipeline}
        >
          <Play size={15} aria-hidden="true" />
          {running ? "Exécution en cours…" : "Lancer le workflow"}
        </button>
      </div>
      {error && (
        <div className="alert error" role="alert">
          {error}
        </div>
      )}
      {loading ? (
        <div className="panel loading">Chargement des agents…</div>
      ) : (
        pipeline && (
          <>
            {run ? (
              <div className="run-bar">
                <span className={`pill big ${run.status}`}>
                  {statusLabel(run.status)}
                </span>
                <span>
                  {formatDuration(run.duration_ms)} ·{" "}
                  {run.summary.endpoints ?? 0} endpoint(s) ·{" "}
                  {run.summary.documents ?? 0} document(s)
                </span>
                {runs.length > 1 && (
                  <select
                    className="doc-select compact"
                    aria-label="Historique des exécutions"
                    value={run.id}
                    onChange={(e) => select(e.target.value)}
                  >
                    {runs.map((item) => (
                      <option key={item.id} value={item.id}>
                        {new Date(item.created_at).toLocaleString("fr-FR")} —{" "}
                        {statusLabel(item.status)}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            ) : (
              <div className="panel empty-run">
                <strong>Aucune exécution pour ce projet</strong>
                <p>
                  Lancez le workflow pour produire des documents contrôlés par
                  l’agent Vérificateur. Aucun fichier du projet n’est modifié.
                </p>
              </div>
            )}
            <Pipeline pipeline={pipeline} results={run?.agents ?? null} />
            {run && run.status === "failed" && (
              <div className="alert error" role="alert">
                Le workflow s’est arrêté sur un agent critique. Les autres
                fonctions de l’application restent disponibles : utilisez la
                génération classique depuis la page du projet.
              </div>
            )}
            {run && run.agents.some((a) => a.warnings.length > 0) && (
              <section className="panel" aria-labelledby="warn-title">
                <h2 id="warn-title">
                  <AlertTriangle size={17} aria-hidden="true" />
                  Avertissements des agents
                </h2>
                <ul className="plain-list">
                  {run.agents.flatMap((agent) =>
                    agent.warnings.map((warning, index) => (
                      <li key={`${agent.agent}-${index}`}>
                        <strong>{agent.title}</strong> — {warning}
                      </li>
                    )),
                  )}
                </ul>
              </section>
            )}
            {run?.verification && (
              <section className="panel" aria-labelledby="verif-title">
                <div className="panel-title">
                  <h2 id="verif-title">
                    <ShieldCheck size={17} aria-hidden="true" />
                    Vérification des documents
                  </h2>
                  <span
                    className={`pill big ${run.verification.passed ? "ok" : "failed"}`}
                  >
                    {run.verification.score} % ·{" "}
                    {run.verification.passed ? "Conforme" : "Non conforme"}
                  </span>
                </div>
                <ul className="checks">
                  {run.verification.checks.map((check) => (
                    <li
                      className={`check ${check.status} ${check.severity}`}
                      key={check.id}
                    >
                      <span className="check-mark" aria-hidden="true">
                        {check.status === "pass" ? "✓" : "✕"}
                      </span>
                      <div>
                        <strong>{check.title}</strong>
                        <p>
                          {check.status === "pass"
                            ? check.message
                            : `${check.message} (${check.severity === "error" ? "erreur" : "avertissement"})`}
                        </p>
                        {check.details.length > 0 && (
                          <details>
                            <summary>Voir le détail</summary>
                            <ul className="plain-list">
                              {check.details.map((detail) => (
                                <li key={detail} className="mono">
                                  {detail}
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            )}
            {run && <Trace events={run.trace} />}
            {run && run.documents.length > 0 && (
              <section className="panel" aria-labelledby="docs-title">
                <h2 id="docs-title">
                  <FileText size={17} aria-hidden="true" />
                  Documents produits par le workflow
                </h2>
                <select
                  className="doc-select"
                  aria-label="Document du workflow"
                  value={documentPath}
                  onChange={(e) => setDocumentPath(e.target.value)}
                >
                  {run.documents.map((item) => (
                    <option key={item.path} value={item.path}>
                      {item.path}
                    </option>
                  ))}
                </select>
                {document && (
                  <div className="markdown">
                    <MarkdownViewer content={document.content} />
                  </div>
                )}
              </section>
            )}
          </>
        )
      )}
    </>
  );
}
