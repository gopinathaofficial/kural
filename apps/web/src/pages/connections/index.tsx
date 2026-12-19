import { AccountsPanel } from "./Accounts";
import { BrowserSessions } from "./BrowserSessions";

export function Page() {
  return (
    <div className="space-y-8">
      <h1 className="text-lg font-semibold">Connections</h1>
      <AccountsPanel />
      <BrowserSessions />
    </div>
  );
}
