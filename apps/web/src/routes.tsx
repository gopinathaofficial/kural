import type { ReactNode } from "react";
import { createBrowserRouter, useParams } from "react-router";
import { Layout } from "./components/Layout";
import { EmptyState } from "./components/ui";
import { Link } from "./components/Link";
import { Dashboard } from "./pages/Dashboard";
import { NewRun } from "./pages/NewRun";
import { RunDetail } from "./pages/RunDetail";
import { Settings } from "./pages/Settings";
import { Page as IdeasPage } from "./pages/ideas";
import { Page as ResearchPage } from "./pages/research";
import { Page as CalendarPage } from "./pages/calendar";
import { Page as CreatePage } from "./pages/create";
import { Page as ProjectsPage } from "./pages/projects";
import { ProjectDetail } from "./pages/projects/ProjectDetail";
import { Page as EditorPage } from "./pages/editor";
import { Page as AutoeditPage } from "./pages/autoedit";
import { Page as PostsPage } from "./pages/posts";
import { Page as VoicePage } from "./pages/voice";
import { Page as MediaPage } from "./pages/media";
import { Page as QueuePage } from "./pages/queue";
import { Page as AnalyticsPage } from "./pages/analytics";
import { Page as InboxPage } from "./pages/inbox";
import { Page as BrandPage } from "./pages/brand";
import { Page as KbPage } from "./pages/kb";
import { Page as ConnectionsPage } from "./pages/connections";

function RunDetailRoute() {
  const { id } = useParams();
  return (
    <Layout>
      <RunDetail runId={id ?? ""} />
    </Layout>
  );
}

function Shell({ children }: { children: ReactNode }) {
  return <Layout>{children}</Layout>;
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: (
      <Shell>
        <Dashboard />
      </Shell>
    ),
  },
  { path: "/ideas", element: <Shell><IdeasPage /></Shell> },
  { path: "/research", element: <Shell><ResearchPage /></Shell> },
  { path: "/calendar", element: <Shell><CalendarPage /></Shell> },
  { path: "/create", element: <Shell><CreatePage /></Shell> },
  { path: "/projects", element: <Shell><ProjectsPage /></Shell> },
  { path: "/projects/:id", element: <Shell><ProjectDetail /></Shell> },
  { path: "/editor/script/:scriptId", element: <Shell><EditorPage /></Shell> },
  { path: "/editor/:assetId?", element: <Shell><EditorPage /></Shell> },
  { path: "/autoedit/edit/:editId", element: <Shell><AutoeditPage /></Shell> },
  { path: "/autoedit/:mediaId?", element: <Shell><AutoeditPage /></Shell> },
  { path: "/posts/:assetId?", element: <Shell><PostsPage /></Shell> },
  { path: "/voice", element: <Shell><VoicePage /></Shell> },
  { path: "/media", element: <Shell><MediaPage /></Shell> },
  { path: "/media/:mediaId", element: <Shell><MediaPage /></Shell> },
  { path: "/queue", element: <Shell><QueuePage /></Shell> },
  { path: "/analytics", element: <Shell><AnalyticsPage /></Shell> },
  { path: "/inbox", element: <Shell><InboxPage /></Shell> },
  { path: "/brand", element: <Shell><BrandPage /></Shell> },
  { path: "/kb", element: <Shell><KbPage /></Shell> },
  { path: "/connections", element: <Shell><ConnectionsPage /></Shell> },
  { path: "/settings", element: <Shell><Settings /></Shell> },
  { path: "/runs/new", element: <Shell><NewRun /></Shell> },
  { path: "/runs/:id", element: <Shell><RunDetailRoute /></Shell> },
  {
    path: "*",
    element: (
      <Shell>
        <EmptyState
          title="Page not found"
          detail="That route is not part of the studio."
          action={
            <Link to="/" className="text-sm text-sky-400">
              Back to dashboard
            </Link>
          }
        />
      </Shell>
    ),
  },
]);
