const STATUS_LABELS: Record<string, string> = {
  not_analyzed: "Non analysé",
  completed: "Terminé",
  running: "En cours",
  queued: "En attente",
  failed: "Échec",
  degraded: "Dégradé",
  ok: "Réussi",
  skipped: "Ignoré",
};

export function statusLabel(status?: string | null) {
  if (!status) return "—";
  return STATUS_LABELS[status] ?? status;
}

export const TRACE_LABELS: Record<string, string> = {
  workflow_started: "Workflow démarré",
  dispatch: "Tâche confiée",
  agent_started: "Agent démarré",
  agent_succeeded: "Agent réussi",
  agent_failed: "Agent en échec",
  agent_skipped: "Agent ignoré",
  retry_scheduled: "Nouvelle tentative",
  handoff: "Transmission",
  workflow_finished: "Workflow terminé",
};

export function formatDuration(ms?: number) {
  if (ms === undefined || ms === null) return "";
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;
}
