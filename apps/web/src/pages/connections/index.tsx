import { PageHeader } from "../../components/Studio";
import { AccountsPanel } from "./Accounts";
import { BrowserSessions } from "./BrowserSessions";

export function Page() {
  return <section className="work-page studio-stack">
    <PageHeader title="Connections" />
    <AccountsPanel />
    <BrowserSessions />
  </section>;
}
