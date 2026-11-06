import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import { api, getProjects } from "./api/client";

vi.mock("./api/client", () => ({
  api: {
    get: vi.fn().mockRejectedValue(new Error("offline")),
    post: vi.fn().mockRejectedValue(new Error("offline")),
    patch: vi.fn().mockResolvedValue({ data: { status: "résolu" } }),
  },
  getProjects: vi.fn().mockResolvedValue([]),
}));

describe("application navigation", () => {
  it("renders real dashboard metrics and the project empty state", async () => {
    vi.mocked(api.get).mockImplementation(
      (url: string) =>
        Promise.resolve({
          data:
            url === "/dashboard"
              ? {
                  project_count: 0,
                  analysis_count: 0,
                  document_count: 0,
                  open_change_count: 0,
                  recent_analyses: [],
                  active_analyses: [],
                  recent_failures: [],
                  projects_needing_update: [],
                  freshness_basis: "Dates des analyses et générations.",
                }
              : { status: "ok" },
        }) as never,
    );
    render(
      <MemoryRouter>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Aucune analyse")).toBeInTheDocument();
    expect(screen.getByText("Écarts ouverts")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /Importer/ })).toHaveLength(3);
  });

  it("loads real project rows and links to the project view", async () => {
    vi.mocked(getProjects).mockResolvedValue([
      {
        id: "project-list-1",
        name: "Service clients",
        created_at: "2026-01-01T00:00:00Z",
        analyses: 2,
        documents: 4,
      },
    ]);
    render(
      <MemoryRouter initialEntries={["/projects"]}>
        <App />
      </MemoryRouter>,
    );
    const project = await screen.findByRole("link", {
      name: /Service clients/,
    });
    expect(project).toHaveAttribute("href", "/projects/project-list-1");
    expect(screen.getByText("4")).toBeInTheDocument();
  });

  it("sends a selected ZIP to the upload endpoint and shows API errors", async () => {
    render(
      <MemoryRouter initialEntries={["/upload"]}>
        <App />
      </MemoryRouter>,
    );
    const file = new File(["source"], "demo.zip", { type: "application/zip" });
    fireEvent.change(screen.getByLabelText(/Choisir une archive ZIP/), {
      target: { files: [file] },
    });
    fireEvent.click(screen.getByRole("button", { name: "Importer le projet" }));
    expect(await screen.findByText(/Import impossible/)).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith(
      "/projects/upload",
      expect.any(FormData),
    );
  });

  it("starts an analysis, polls its persisted state, and refreshes the project", async () => {
    vi.mocked(api.get).mockImplementation((url: string) => {
      const responses: Record<string, unknown> = {
        "/health": { status: "ok" },
        "/projects/project-1": {
          id: "project-1",
          name: "Demo",
          created_at: "2026-01-01T00:00:00Z",
          analysis_count: 0,
          status: "not_analyzed",
        },
        "/projects/project-1/documentation": [],
        "/projects/project-1/issues": [],
        "/projects/project-1/history": { analyses: [], generations: [] },
        "/analyses/analysis-1": {
          id: "analysis-1",
          status: "completed",
          error: null,
        },
      };
      if (url === "/projects/project-1/structure")
        return Promise.reject(new Error("analysis required")) as never;
      return Promise.resolve({ data: responses[url] }) as never;
    });
    vi.mocked(api.post).mockResolvedValue({
      data: { analysis_id: "analysis-1", status: "queued" },
    } as never);

    render(
      <MemoryRouter initialEntries={["/projects/project-1"]}>
        <App />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Analyser" }));

    expect(await screen.findByText("Analyse terminée.")).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/projects/project-1/analyze");
    expect(api.get).toHaveBeenCalledWith("/analyses/analysis-1");
  });

  it("previews a documentation version and restores it through the API", async () => {
    const docs = [
      {
        id: "doc-current",
        path: "README.md",
        title: "README.md",
        content: "# Current",
      },
    ];
    vi.mocked(api.get).mockImplementation((url: string) => {
      const responses: Record<string, unknown> = {
        "/health": { status: "ok" },
        "/projects/project-restore": {
          id: "project-restore",
          name: "Demo",
          created_at: "2026-01-01T00:00:00Z",
          analysis_count: 1,
          status: "completed",
        },
        "/projects/project-restore/documentation": docs,
        "/projects/project-restore/issues": [],
        "/projects/project-restore/history": {
          analyses: [],
          generations: [
            {
              id: "generation-old",
              provider: "deterministic",
              created_at: "2026-01-01T00:00:00Z",
              document_count: 1,
            },
          ],
        },
        "/projects/project-restore/generations/generation-old": {
          id: "generation-old",
          created_at: "2025-12-31T00:00:00Z",
          documents: [
            {
              path: "README.md",
              title: "README.md",
              content: "# Previous version",
            },
          ],
        },
      };
      if (url === "/projects/project-restore/structure")
        return Promise.reject(new Error("no analysis")) as never;
      return Promise.resolve({ data: responses[url] }) as never;
    });
    vi.mocked(api.post).mockResolvedValue({ data: { count: 1 } } as never);
    vi.spyOn(window, "confirm").mockReturnValue(true);

    render(
      <MemoryRouter initialEntries={["/projects/project-restore"]}>
        <App />
      </MemoryRouter>,
    );
    fireEvent.click(
      await screen.findByRole("button", { name: "Prévisualiser" }),
    );
    expect(await screen.findByText("Previous version")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Restaurer" }));

    expect(
      await screen.findByText("1 document(s) restauré(s)."),
    ).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith(
      "/projects/project-restore/generations/generation-old/restore",
    );
  });

  it("persists a changed comparison finding status", async () => {
    vi.mocked(api.get).mockImplementation((url: string) => {
      const responses: Record<string, unknown> = {
        "/health": { status: "ok" },
        "/projects/project-compare": {
          id: "project-compare",
          name: "Demo",
          created_at: "2026-01-01T00:00:00Z",
          analysis_count: 2,
          status: "completed",
        },
        "/projects/project-compare/documentation": [],
        "/projects/project-compare/issues": [],
        "/projects/project-compare/history": { analyses: [], generations: [] },
      };
      if (url === "/projects/project-compare/structure")
        return Promise.reject(new Error("no analysis")) as never;
      return Promise.resolve({ data: responses[url] }) as never;
    });
    vi.mocked(api.post).mockResolvedValue({
      data: {
        changes: [
          {
            id: "change-1",
            type: "endpoint_added",
            file: "api.py",
            status: "nouveau",
            proposal: "Document the route.",
          },
        ],
        semantic_changes: "Static snapshot comparison.",
      },
    } as never);

    render(
      <MemoryRouter initialEntries={["/projects/project-compare"]}>
        <App />
      </MemoryRouter>,
    );
    fireEvent.click(
      await screen.findByRole("button", { name: "Comparer les analyses" }),
    );
    const status = await screen.findByRole("combobox", {
      name: "Status endpoint_added 1",
    });
    fireEvent.change(status, { target: { value: "résolu" } });

    expect(
      await screen.findByText("Statut de l’écart mis à jour."),
    ).toBeInTheDocument();
    expect(api.patch).toHaveBeenCalledWith(
      "/projects/project-compare/changes/change-1",
      { status: "résolu" },
    );
  });

  it("applies only the selected generated documents through the backend", async () => {
    const docs = [
      { id: "doc-1", path: "README.md", title: "README.md", content: "# Demo" },
    ];
    vi.mocked(api.get).mockImplementation((url: string) => {
      const responses: Record<string, unknown> = {
        "/health": { status: "ok" },
        "/projects/project-apply": {
          id: "project-apply",
          name: "Demo",
          created_at: "2026-01-01T00:00:00Z",
          analysis_count: 1,
          status: "completed",
        },
        "/projects/project-apply/documentation": docs,
        "/projects/project-apply/issues": [],
        "/projects/project-apply/history": { analyses: [], generations: [] },
      };
      if (url === "/projects/project-apply/structure")
        return Promise.reject(new Error("no analysis")) as never;
      return Promise.resolve({ data: responses[url] }) as never;
    });
    vi.mocked(api.post).mockResolvedValue({
      data: { count: 1, applied: ["doc-1"] },
    } as never);
    render(
      <MemoryRouter initialEntries={["/projects/project-apply"]}>
        <App />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(
      screen.getByRole("button", {
        name: "Valider et appliquer les documents",
      }),
    );
    expect(
      await screen.findByText("1 document(s) validé(s) et appliqué(s)."),
    ).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/projects/project-apply/apply", {
      document_ids: ["doc-1"],
    });
  });
});
