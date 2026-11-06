import { describe, expect, it } from "vitest";
import { formatDuration, statusLabel } from "./labels";

describe("labels", () => {
  it("translates every status the backend can return", () => {
    const expected: Record<string, string> = {
      not_analyzed: "Non analysé",
      queued: "En attente",
      running: "En cours",
      completed: "Terminé",
      failed: "Échec",
      degraded: "Dégradé",
      ok: "Réussi",
      skipped: "Ignoré",
    };
    for (const [status, label] of Object.entries(expected))
      expect(statusLabel(status)).toBe(label);
  });

  it("keeps unknown statuses readable and handles empty values", () => {
    expect(statusLabel("autre")).toBe("autre");
    expect(statusLabel(undefined)).toBe("—");
    expect(statusLabel("")).toBe("—");
  });

  it("formats durations", () => {
    expect(formatDuration(450)).toBe("450 ms");
    expect(formatDuration(1500)).toBe("1.5 s");
  });
});
