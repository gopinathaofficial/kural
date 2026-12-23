import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { fixturesEnabled } from "../api/client";
import { request } from "../api/http";

type Access = { enabled: boolean; configured: boolean; signed_in: boolean };

/** Nothing in the studio loads until the owner has signed in. */
export function Gate({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const skip = fixturesEnabled();
  const access = useQuery({
    queryKey: ["access"], enabled: !skip, retry: 1,
    queryFn: async () => await request("/auth/status") as Access,
  });
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const signedOut = () => void client.invalidateQueries({ queryKey: ["access"] });
    window.addEventListener("kural:signed-out", signedOut);
    return () => window.removeEventListener("kural:signed-out", signedOut);
  }, [client]);
  if (skip || access.data?.signed_in) return children;

  const first = access.data?.configured === false;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password") ?? "");
    if (first && password !== form.get("again")) return setProblem("The two passwords don't match.");
    setBusy(true);
    setProblem("");
    try {
      await request(first ? "/auth/setup" : "/auth/login", { method: "POST", body: JSON.stringify({ password }) });
      client.clear();
      await access.refetch();
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }
  return <main className="gate">
    {access.isPending && <p role="status">Opening Kural…</p>}
    {access.error && <div role="alert" className="notice">Kural isn't answering: {access.error.message}
      <button className="quiet" onClick={() => void access.refetch()}>Try again</button></div>}
    {access.data && <form className="studio-stack" onSubmit={event => void submit(event)}>
      <h1>{first ? "Choose a password" : "Sign in to Kural"}</h1>
      {first && <p className="meta">Kural will soon be able to run programs on this computer, so it needs a lock. Use at least 10 characters.</p>}
      <label>Password
        <input id="password" name="password" type="password" required minLength={first ? 10 : 1}
          autoComplete={first ? "new-password" : "current-password"} autoFocus />
      </label>
      {first && <label>Password again
        <input id="again" name="again" type="password" required autoComplete="new-password" />
      </label>}
      {problem && <p role="alert" className="failure">{problem}</p>}
      <button className="control primary" disabled={busy}>{first ? "Set password" : "Sign in"}</button>
    </form>}
  </main>;
}
