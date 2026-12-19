import { EmptyState } from "../components/ui";

export function PlaceholderPage({ title, detail }: { title: string; detail: string }) {
  return <EmptyState title={title} detail={detail} />;
}
