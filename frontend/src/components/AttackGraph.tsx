import cytoscape, { type Core } from "cytoscape";
import { useEffect, useRef } from "react";
import type { Environment } from "../types";

type Props = {
  environment: Environment;
  affectedNodeIds: string[];
  pathNodeIds: string[];
};

const COLORS: Record<string, string> = { threat: "#f05a55", identity: "#8b7cf6", gateway: "#f0ac4e", endpoint: "#45a2da", application: "#28b78d", server: "#38a880", data: "#e8c15d" };

export function AttackGraph({ environment, affectedNodeIds, pathNodeIds }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cyRef = useRef<Core | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const affected = new Set(affectedNodeIds);
    const cy = cytoscape({
      container: containerRef.current,
      elements: [
        ...environment.nodes.map((node) => ({ data: { id: node.id, label: node.label, kind: node.kind }, classes: affected.has(node.id) ? "affected" : "" })),
        ...environment.edges.map((edge, index) => ({ data: { id: `edge-${index}`, source: edge.source, target: edge.target, label: edge.technique }, classes: affected.has(edge.source) && affected.has(edge.target) ? "affected" : "" })),
      ],
      layout: { name: "breadthfirst", directed: true, padding: 28, spacingFactor: 1.15 },
      style: [
        { selector: "node", style: { "background-color": (element) => COLORS[element.data("kind")] ?? "#67807a", label: "data(label)", color: "#d9e7e2", "font-size": 10, "font-family": "Inter, system-ui, sans-serif", "text-valign": "bottom", "text-margin-y": 8, width: 27, height: 27, "border-color": "#172c27", "border-width": 4 } },
        { selector: "edge", style: { width: 1.5, "line-color": "#36504a", "target-arrow-color": "#36504a", "target-arrow-shape": "triangle", "curve-style": "bezier", opacity: 0.75 } },
        { selector: "node.affected", style: { "background-color": "#a64745", "border-color": "#6d2726" } },
        { selector: "edge.affected", style: { width: 2, "line-color": "#874342", "target-arrow-color": "#874342", opacity: 0.85 } },
        { selector: "node.path-active", style: { "background-color": "#ff5c55", "border-color": "#ffc1bb", "border-width": 5 } },
        { selector: "edge.path-active", style: { width: 4, "line-color": "#ff5c55", "target-arrow-color": "#ff5c55", opacity: 1 } },
      ],
      minZoom: 0.65,
      maxZoom: 1.8,
    });
    cyRef.current = cy;
    return () => { cy.destroy(); cyRef.current = null; };
  }, [environment, affectedNodeIds]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.elements().removeClass("path-active");
    if (pathNodeIds.length === 0) return;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const activate = (index: number) => {
      cy.$id(pathNodeIds[index]).addClass("path-active");
      if (index > 0) cy.edges().filter((edge) => edge.source().id() === pathNodeIds[index - 1] && edge.target().id() === pathNodeIds[index]).addClass("path-active");
    };
    if (reducedMotion) {
      pathNodeIds.forEach((_, index) => activate(index));
      return;
    }
    const timers = pathNodeIds.map((_, index) => window.setTimeout(() => activate(index), index * 280));
    return () => timers.forEach(window.clearTimeout);
  }, [pathNodeIds]);

  return <div className="graph-canvas" ref={containerRef} aria-label="Attack graph" />;
}
