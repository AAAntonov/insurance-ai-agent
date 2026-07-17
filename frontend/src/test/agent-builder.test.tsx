import { describe, expect, it } from "vitest";

import { graphToFlow, serializeGraph } from "@/components/agent-builder/graphUtils";
import type { GraphConfig } from "@/types/graph";

const sampleGraph: GraphConfig = {
  name: "test_graph",
  version: "1.0",
  description: "test",
  nodes: [
    {
      id: "start",
      name: "START",
      type: "start",
      description: "",
      enabled: true,
      handler: "",
      prompt_file: "",
      model_id: "",
      temperature: null,
      timeout_seconds: null,
      retries: null,
      tools: [],
      input_schema: {},
      output_schema: {},
      position: { x: 0, y: 0 },
      metadata: {},
    },
    {
      id: "router",
      name: "Router Agent",
      type: "llm_agent",
      description: "",
      enabled: true,
      handler: "router",
      prompt_file: "prompts/router.md",
      model_id: "gpt-4o-mini",
      temperature: 0.2,
      timeout_seconds: 60,
      retries: 3,
      tools: [],
      input_schema: {},
      output_schema: {},
      position: { x: 200, y: 0 },
      metadata: {},
    },
    {
      id: "end",
      name: "END",
      type: "end",
      description: "",
      enabled: true,
      handler: "",
      prompt_file: "",
      model_id: "",
      temperature: null,
      timeout_seconds: null,
      retries: null,
      tools: [],
      input_schema: {},
      output_schema: {},
      position: { x: 400, y: 0 },
      metadata: {},
    },
  ],
  edges: [
    {
      id: "e1",
      source: "start",
      target: "router",
      label: "",
      condition: "",
      priority: 0,
      enabled: true,
      is_error_route: false,
    },
    {
      id: "e2",
      source: "router",
      target: "end",
      label: "",
      condition: "",
      priority: 0,
      enabled: true,
      is_error_route: false,
    },
  ],
};

describe("graphUtils", () => {
  it("converts graph to flow nodes and edges", () => {
    const { nodes, edges } = graphToFlow(sampleGraph);
    expect(nodes).toHaveLength(3);
    expect(edges).toHaveLength(2);
    expect(nodes[1].data.graphNode.name).toBe("Router Agent");
  });

  it("serializes graph consistently", () => {
    const a = serializeGraph(sampleGraph);
    const b = serializeGraph(sampleGraph);
    expect(a).toBe(b);
  });
});

describe("auth access", () => {
  it("admin can access agent-builder section", async () => {
    const { canAccessSection, NAV_SECTIONS } = await import("@/types/auth");
    const section = NAV_SECTIONS.find((s) => s.id === "agent-builder")!;
    expect(canAccessSection("admin", section)).toBe(true);
    expect(canAccessSection("employee", section)).toBe(false);
    expect(canAccessSection("methodologist", section)).toBe(false);
  });
});

describe("GraphToolbar", () => {
  it("renders save button disabled when not dirty", async () => {
    const { render, screen } = await import("@testing-library/react");
    const { GraphToolbar } = await import("@/components/agent-builder/GraphToolbar");
    render(
      <GraphToolbar
        graphName="Test Graph"
        isDirty={false}
        saving={false}
        statusMessage={null}
        onSave={() => {}}
        onRevert={() => {}}
        onValidate={() => {}}
        onCreateVersion={() => {}}
        onAutoLayout={() => {}}
      />
    );
    expect(screen.getByText("Test Graph")).toBeInTheDocument();
    expect(screen.getByText("Сохранить")).toBeDisabled();
  });
});
