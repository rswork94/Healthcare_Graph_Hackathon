import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { AboutPanel } from "./components/AboutPanel";
import { CommandPalette } from "./components/CommandPalette";
import { Icon } from "./components/Icon";
import { Layout } from "./components/Layout";
import { Tour } from "./components/Tour";
import { Button, Input, Loading } from "./components/ui";
import { useRoute, type ScreenId } from "./lib/router";
import { QueryConsole } from "./screens/QueryConsole";
import { useSession } from "./state/session";
import { store } from "./state/store";

// The heavy screens (3D graph, DAG renderer, charts, markdown) load on first visit only.
const GraphExplorer = lazy(() => import("./screens/GraphExplorer"));
const DagView = lazy(() => import("./screens/DagView"));
const Operations = lazy(() => import("./screens/Operations"));
const RedTeam = lazy(() => import("./screens/RedTeam"));
const EvalLab = lazy(() => import("./screens/EvalLab"));
const Admin = lazy(() => import("./screens/Admin"));

const TITLES: Record<ScreenId, string> = {
  query: "Query console",
  graph: "Knowledge graph",
  dag: "LangGraph DAG",
  ops: "Operations",
  redteam: "Red team",
  eval: "Evaluation lab",
  admin: "Curation and admin",
};

function Screen({ id }: { id: ScreenId }) {
  switch (id) {
    case "graph":
      return <GraphExplorer />;
    case "dag":
      return <DagView />;
    case "ops":
      return <Operations />;
    case "redteam":
      return <RedTeam />;
    case "eval":
      return <EvalLab />;
    case "admin":
      return <Admin />;
    default:
      return <QueryConsole />;
  }
}

function Centered({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-full items-center justify-center p-6">
      <div className="w-full max-w-md rounded-2xl border border-line bg-surface p-6 shadow-xl">{children}</div>
    </div>
  );
}

function Brand() {
  return (
    <div className="mb-4 flex items-center gap-3">
      <img src="/favicon.svg" alt="" width={36} height={36} className="rounded-xl" />
      <div>
        <div className="text-base font-semibold text-text">hcgraph</div>
        <div className="text-xs text-muted">Healthcare Graph RAG · synthetic data, not for clinical use</div>
      </div>
    </div>
  );
}

function ConnectScreen() {
  const { connectWithKey } = useSession();
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <Centered>
      <Brand />
      <h1 className="text-lg font-semibold text-text">Connect with an API key</h1>
      <p className="mt-1 text-sm text-muted">
        This server does not hand out demo keys (demo mode is off, or the browser is not on the same machine). Paste an
        API key issued with <code className="font-mono">hcgraph keys create</code>. It is kept in memory only.
      </p>
      <form
        className="mt-4 flex flex-col gap-2"
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          setFailed(!(await connectWithKey(key)));
          setBusy(false);
        }}
      >
        <label className="text-sm font-medium text-text" htmlFor="api-key">
          API key
        </label>
        <Input id="api-key" type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} className="h-10" />
        {failed ? <p className="text-sm text-rose-700 dark:text-rose-300">That key was not accepted.</p> : null}
        <Button type="submit" variant="primary" size="md" busy={busy} disabled={!key.trim()}>
          Connect
        </Button>
      </form>
    </Centered>
  );
}

function OfflineScreen() {
  return (
    <Centered>
      <Brand />
      <div className="flex items-start gap-3">
        <Icon name="alert" size={20} className="mt-0.5 text-amber-600" />
        <div>
          <h1 className="text-base font-semibold text-text">The API server cannot be reached</h1>
          <p className="mt-1 text-sm text-muted">
            Start it in mock mode (no key, no cost) and reload:
          </p>
          <pre className="mt-2 overflow-x-auto rounded-lg bg-surface-2 p-2 text-xs text-text">
            HCGRAPH_MOCK_LLM=true HCGRAPH_DEMO_MODE=true uv run hcgraph serve --port 8100
          </pre>
          <Button className="mt-3" variant="primary" icon="refresh" onClick={() => window.location.reload()}>
            Reload
          </Button>
        </div>
      </div>
    </Centered>
  );
}

export function App() {
  const session = useSession();
  const route = useRoute();

  useEffect(() => {
    document.title = `${TITLES[route.screen]} · hcgraph`;
    // A new screen starts at the top (the hash change would otherwise keep the old scroll offset).
    window.scrollTo(0, 0);
  }, [route.screen]);

  // Offer the tour on the first visit.
  useEffect(() => {
    if (session.status !== "ready") return;
    try {
      if (!localStorage.getItem("hcgraph.tour")) {
        localStorage.setItem("hcgraph.tour", "offered");
        window.setTimeout(() => store.set({ tourStep: 0 }), 600);
      }
    } catch {
      // storage blocked: no automatic tour
    }
  }, [session.status]);

  if (session.status === "loading") {
    return (
      <Centered>
        <Brand />
        <Loading label="Connecting to the API…" />
      </Centered>
    );
  }
  if (session.status === "offline") return <OfflineScreen />;
  if (session.status === "no-keys") return <ConnectScreen />;

  return (
    <Layout
      current={route.screen}
      overlays={
        <>
          <CommandPalette />
          <AboutPanel />
          <Tour />
        </>
      }
    >
      <Suspense fallback={<Loading label={`Loading ${TITLES[route.screen].toLowerCase()}…`} className="py-24" />}>
        <Screen id={route.screen} />
      </Suspense>
    </Layout>
  );
}
