import { Layout } from "./components/Layout";
import { EmptyState } from "./components/ui";
import { Link } from "./components/Link";
import { matchRoute, usePathname } from "./lib/router";
import { Dashboard } from "./pages/Dashboard";
import { NewRun } from "./pages/NewRun";
import { RunDetail } from "./pages/RunDetail";
import { Settings } from "./pages/Settings";

export default function App() {
  const path = usePathname();
  const route = matchRoute(path);

  return (
    <Layout path={path}>
      {route.name === "dashboard" ? <Dashboard /> : null}
      {route.name === "new" ? <NewRun /> : null}
      {route.name === "run" ? <RunDetail key={route.id} runId={route.id} /> : null}
      {route.name === "settings" ? <Settings /> : null}
      {route.name === "missing" ? (
        <EmptyState
          title="Page not found"
          detail="That route is not part of the studio."
          action={
            <Link to="/" className="text-sm text-sky-400">
              Back to dashboard
            </Link>
          }
        />
      ) : null}
    </Layout>
  );
}
