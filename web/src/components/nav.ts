import type { ScreenId } from "../lib/router";
import type { IconName } from "./Icon";

export interface NavItem {
  id: ScreenId;
  label: string;
  short: string;
  icon: IconName;
  description: string;
}

export const NAV: NavItem[] = [
  { id: "query", label: "Query console", short: "Query", icon: "chat", description: "Ask, stream and verify cited answers" },
  { id: "graph", label: "Knowledge graph", short: "Graph", icon: "graph", description: "3D explorer, provenance and Cypher" },
  { id: "dag", label: "LangGraph DAG", short: "DAG", icon: "dag", description: "Live node highlighting and trace replay" },
  { id: "ops", label: "Operations", short: "Ops", icon: "activity", description: "KPIs, SRE ladder, incidents, chaos" },
  { id: "redteam", label: "Red team", short: "Red team", icon: "shield", description: "Attack arena and the 25-probe suite" },
  { id: "eval", label: "Evaluation lab", short: "Eval", icon: "flask", description: "Golden set, ablations and sweeps" },
  { id: "admin", label: "Curation and admin", short: "Admin", icon: "sliders", description: "Feedback, curation, versions, config, audit" },
];
