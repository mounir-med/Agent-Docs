import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import AgentsPage from "./AgentsPage";
import { api } from "../api/client";
import type { AgentResult, AgentRunDetail, PipelineInfo } from "../api/client";

vi.mock("../api/client", () => ({
  api: { get: vi.fn(), post: vi.fn() },
}));

const pipeline: PipelineInfo = {
  orchestrator: {
    name: "orchestrator",
    title: "Agent Orchestrateur",
    responsibility: "Coordonne les agents.",
  },
  agents: ["analyst", "api", "classifier", "documentalist", "verifier"].map(
    (name, index) => ({
      name,
      title: `Agent ${name}`,
      responsibility: `Responsabilité de ${name}`,
      consumes: index ? ["snapshot"] : [],
      optional_inputs: [],
      produces: [`sortie_${name}`],
      critical: name === "analyst" || name === "documentalist",
    }),
  ),
  max_retries: 2,
  backoff_seconds: 0.25,
};

const result = (
  agent: string,
  status: AgentResult["status"],
  extra: Partial<AgentResult> = {},
): AgentResult => ({
  agent,
  title: `Agent ${agent}`,
  status,
  attempts: status === "skipped" ? 0 : 1,
  duration_ms: 12,
  summary: {},
  warnings: [],
  error: null,
  error_type: null,
  ...extra,
});

const successfulRun: AgentRunDetail = {
  id: "run-1",
  project_id: "p1",
  status: "completed",
  duration_ms: 420,
  created_at: "2026-01-01T10:00:00Z",
  summary: { endpoints: 3, documents: 2 },
  agents: [
    result("analyst", "ok", { summary: { files: 7, symbols: 12 } }),
    result("api", "ok", { summary: { endpoints: 3 } }),
    result("classifier", "ok", { summary: { classified_files: 7 } }),
    result("documentalist", "ok", {
      warnings: ["Explication IA indisponible pour a.py (ValueError)."],
    }),
    result("verifier", "ok", { summary: { score: 89 } }),
  ],
  trace: [
    {
      seq: 1,
      at: "2026-01-01T10:00:00.000Z",
      agent: "orchestrator",
      event: "workflow_started",
      detail: "5 agent(s) planifié(s)",
    },
    {
      seq: 2,
      at: "2026-01-01T10:00:00.250Z",
      agent: "analyst",
      event: "handoff",
      to_agent: "api",
      detail: "Données transmises : snapshot",
    },
  ],
  verification: {
    passed: false,
    score: 89,
    total: 9,
    passed_count: 8,
    error_count: 1,
    warning_count: 0,
    checks: [
      {
        id: "links",
        title: "Liens relatifs valides",
        status: "fail",
        severity: "error",
        message: "1 problème(s)",
        details: ["README.md → docs/absent.md"],
      },
      {
        id: "openapi",
        title: "Spécification OpenAPI cohérente",
        status: "pass",
        severity: "error",
        message: "OpenAPI valide",
        details: [],
      },
    ],
  },
  documents: [
    { path: "README.md", content: "# Titre du README" },
    { path: "docs/api.md", content: "# API" },
  ],
};

function mockGets(runs: unknown[] = [], detail?: AgentRunDetail) {
  vi.mocked(api.get).mockImplementation(((url: string) => {
    if (url === "/agents/pipeline") return Promise.resolve({ data: pipeline });
    if (url === "/projects/p1/agents/runs")
      return Promise.resolve({ data: runs });
    if (url.startsWith("/projects/p1/agents/runs/"))
      return Promise.resolve({ data: detail });
    if (url === "/projects/p1")
      return Promise.resolve({ data: { name: "Mon service" } });
    return Promise.reject(new Error("unexpected " + url));
  }) as never);
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/projects/p1/agents"]}>
      <Routes>
        <Route path="/projects/:id/agents" element={<AgentsPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("multi-agent page", () => {
  beforeEach(() => {
    vi.mocked(api.get).mockReset();
    vi.mocked(api.post).mockReset();
  });

  it("shows the pipeline and an empty state before any run", async () => {
    mockGets();
    renderPage();
    expect(
      await screen.findByText("Aucune exécution pour ce projet"),
    ).toBeInTheDocument();
    expect(screen.getByText("Agent Orchestrateur")).toBeInTheDocument();
    const list = screen.getByRole("list", { name: "Pipeline des agents" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(5);
    expect(screen.getByText("Mon service")).toBeInTheDocument();
  });

  it("runs the workflow and displays results, verification, trace and documents", async () => {
    mockGets();
    vi.mocked(api.post).mockResolvedValue({ data: successfulRun } as never);
    renderPage();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: "Lancer le workflow" }),
    );

    expect(await screen.findByText("Trace des échanges")).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/projects/p1/agents/run");
    expect(screen.getAllByText("Réussi")).toHaveLength(5);
    expect(screen.getByText("Terminé")).toBeInTheDocument();
    expect(screen.getByText("89 % · Non conforme")).toBeInTheDocument();
    expect(screen.getByText("Liens relatifs valides")).toBeInTheDocument();
    expect(screen.getByText(/README.md → docs\/absent.md/)).toBeInTheDocument();
    expect(screen.getByText("Transmission")).toBeInTheDocument();
    expect(screen.getByText(/Explication IA indisponible/)).toBeInTheDocument();
    expect(await screen.findByText("Titre du README")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Document du workflow"), {
      target: { value: "docs/api.md" },
    });
    expect(await screen.findByText("API")).toBeInTheDocument();
  });

  it("explains a critical failure and keeps the rest of the app usable", async () => {
    const failed: AgentRunDetail = {
      ...successfulRun,
      status: "failed",
      verification: null,
      documents: [],
      agents: [
        result("analyst", "failed", {
          error: "AgentError: Dossier du projet introuvable",
        }),
        result("api", "skipped"),
        result("documentalist", "skipped"),
        result("verifier", "skipped"),
      ],
    };
    mockGets([{ ...failed, id: "run-9" }], failed);
    renderPage();

    // One pill for the workflow, one for the failed agent.
    expect(await screen.findAllByText("Échec")).toHaveLength(2);
    expect(
      screen.getByText("AgentError: Dossier du projet introuvable"),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Ignoré")).toHaveLength(3);
    expect(
      screen.getByText(/s’est arrêté sur un agent critique/),
    ).toBeInTheDocument();
    expect(screen.queryByText("Vérification des documents")).toBeNull();
  });

  it("reports an API error without crashing", async () => {
    mockGets();
    vi.mocked(api.post).mockRejectedValue({
      isAxiosError: true,
      response: { data: { detail: "Projet introuvable" } },
    });
    renderPage();
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: "Lancer le workflow" }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /Le workflow n'a pas pu être exécuté|Projet introuvable/,
    );
    expect(
      screen.getByRole("button", { name: "Lancer le workflow" }),
    ).toBeEnabled();
  });

  it("loads the latest recorded run when opening the page", async () => {
    mockGets(
      [
        { ...successfulRun, id: "run-2" },
        { ...successfulRun, id: "run-1" },
      ],
      successfulRun,
    );
    renderPage();
    expect(await screen.findByText("Trace des échanges")).toBeInTheDocument();
    expect(
      screen.getByLabelText("Historique des exécutions"),
    ).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/projects/p1/agents/runs/run-2");
  });
});
