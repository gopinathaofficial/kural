import { lazy, Suspense } from "react";
import { createBrowserRouter } from "react-router";
import { Layout } from "./components/Layout";
import { NotFound } from "./components/Studio";
import { paths } from "./nav";
import { Dashboard } from "./pages/Dashboard";
import { NewRun } from "./pages/NewRun";
import { RunDetail } from "./pages/RunDetail";
import { Settings } from "./pages/Settings";
import { History } from "./pages/History";
import { Page as IdeasPage } from "./pages/ideas";
import { Page as ResearchPage } from "./pages/research";
import { Page as CalendarPage } from "./pages/calendar";
import { Page as CreatePage } from "./pages/create";
import { Page as ProjectsPage } from "./pages/projects";
import { ProjectDetail } from "./pages/projects/ProjectDetail";
import { Page as VoicePage } from "./pages/voice";
import { Page as MediaPage } from "./pages/media";
import { Page as QueuePage } from "./pages/queue";
import { Page as AnalyticsPage } from "./pages/analytics";
import { Page as InboxPage } from "./pages/inbox";
import { Page as KbPage } from "./pages/kb";
import { Page as ConnectionsPage } from "./pages/connections";

// Keep Remotion, template fonts and syntax highlighting off ordinary studio routes.
const mediaTools = {
  Editor: lazy(async () => ({ default: (await import("./pages/editor")).Page })),
  AutoEdit: lazy(async () => ({ default: (await import("./pages/autoedit")).Page })),
  Posts: lazy(async () => ({ default: (await import("./pages/posts")).Page })),
  Brand: lazy(async () => ({ default: (await import("./pages/brand")).Page })),
};

const Films = lazy(async () => ({ default: (await import("./pages/films")).Page }));
const FreeTerminal = lazy(async () => ({ default: (await import("./pages/films/FreeTerminal")).FreeTerminal }));
const Film = lazy(async () => ({ default: (await import("./pages/films/Film")).Film }));

export const router = createBrowserRouter([
  { path: paths.films, element: <Suspense fallback={null}><Films /></Suspense> },
  { path: "/terminal/:who", element: <Suspense fallback={null}><FreeTerminal /></Suspense> },
  { path: "/films/:filmId", element: <Suspense fallback={null}><Film /></Suspense> },
  {
    element: <Layout />,
    children: [
      { path: paths.home, element: <Dashboard /> },
      { path: paths.ideas, element: <IdeasPage /> },
      { path: paths.research, element: <ResearchPage /> },
      { path: paths.calendar, element: <CalendarPage /> },
      { path: paths.create, element: <CreatePage /> },
      { path: paths.projects, element: <ProjectsPage /> },
      { path: "/projects/:projectId", children: [
        { index: true, element: <ProjectDetail /> },
        { path: "research/:runId", element: <RunDetail /> },
        { path: "research", element: <ProjectDetail section="research" /> },
        { path: "drafts", element: <ProjectDetail section="drafts" /> },
        { path: "publishing", element: <ProjectDetail section="publishing" /> },
        { path: "results", element: <ProjectDetail section="results" /> },
        { path: "assets/:assetId/edit", element: <mediaTools.Editor />, handle: "editor" },
      ] },
      { path: "/editor/script/:scriptId", element: <mediaTools.Editor />, handle: "editor" },
      { path: "/editor/:assetId", element: <mediaTools.Editor />, handle: "editor" },
      { path: paths.editor, element: <mediaTools.Editor /> },
      { path: "/autoedit/edit/:editId", element: <mediaTools.AutoEdit />, handle: "editor" },
      { path: "/autoedit/:mediaId?", element: <mediaTools.AutoEdit /> },
      { path: "/posts/:assetId?", element: <mediaTools.Posts /> },
      { path: paths.voice, element: <VoicePage /> },
      { path: "/media/:mediaId?", element: <MediaPage /> },
      { path: paths.queue, element: <QueuePage /> },
      { path: paths.insights, element: <AnalyticsPage /> },
      { path: paths.inbox, element: <InboxPage /> },
      { path: paths.brand, element: <mediaTools.Brand /> },
      { path: paths.knowledge, element: <KbPage /> },
      { path: paths.connections, element: <ConnectionsPage /> },
      { path: "/history/:traceId?", element: <History /> },
      { path: paths.settings, element: <Settings /> },
      { path: paths.newRun, element: <NewRun /> },
      { path: "/runs/:runId", element: <RunDetail /> },
      { path: "*", element: <NotFound title="Page not found" /> },
    ],
  },
]);
