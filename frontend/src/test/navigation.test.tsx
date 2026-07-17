import { describe, expect, it } from "vitest";

import { NAV_SECTIONS, canAccessSection } from "@/types/auth";

describe("role navigation", () => {
  it("employee sees chat and my-questions only", () => {
    const visible = NAV_SECTIONS.filter((s) => canAccessSection("employee", s));
    expect(visible.map((s) => s.id)).toEqual(["chat", "my-questions"]);
  });

  it("methodologist sees tasks and dashboard", () => {
    const visible = NAV_SECTIONS.filter((s) => canAccessSection("methodologist", s));
    expect(visible.map((s) => s.id)).toContain("tasks");
    expect(visible.map((s) => s.id)).toContain("dashboard");
    expect(visible.map((s) => s.id)).not.toContain("documents");
  });

  it("admin sees all sections", () => {
    const visible = NAV_SECTIONS.filter((s) => canAccessSection("admin", s));
    expect(visible.length).toBe(NAV_SECTIONS.length);
  });
});
