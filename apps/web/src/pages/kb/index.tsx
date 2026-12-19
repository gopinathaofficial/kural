import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Button, Field, Input, Textarea } from "../../components/ui";

type Doc = { id: string; title: string; kind: string; chunks: number };
type Hit = { id: string; text: string; title: string; score?: number | null };
type Persona = {
  tone: string;
  audience: string;
  do: string[];
  dont: string[];
  banned_phrases: string[];
  sample_posts: string[];
  signature_cta: string;
};

export function Page() {
  const queryClient = useQueryClient();
  const [url, setUrl] = useState("");
  const [repo, setRepo] = useState("");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [personaDraft, setPersonaDraft] = useState<Persona | null>(null);

  const docsQuery = useQuery({
    queryKey: ["kb-docs"],
    queryFn: async () => (await fetch("/api/kb/documents")).json() as Promise<Doc[]>,
  });
  const personaQuery = useQuery({
    queryKey: ["persona"],
    queryFn: async () => (await fetch("/api/persona")).json() as Promise<Persona>,
  });
  const docs = docsQuery.data ?? [];
  const persona = personaDraft ?? personaQuery.data ?? null;

  const reload = async () => {
    await queryClient.invalidateQueries({ queryKey: ["kb-docs"] });
    await queryClient.invalidateQueries({ queryKey: ["persona"] });
    setPersonaDraft(null);
  };

  const upload = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    await fetch("/api/kb/documents", { method: "POST", body: data });
    form.reset();
    await reload();
  };

  const addUrl = async () => {
    await fetch("/api/kb/documents/json", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    setUrl("");
    await reload();
  };

  const addRepo = async () => {
    await fetch("/api/kb/documents/json", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo }),
    });
    setRepo("");
    await reload();
  };

  const search = async () => {
    const response = await fetch(`/api/kb/search?q=${encodeURIComponent(query)}`);
    setHits((await response.json()) as Hit[]);
  };

  const savePersona = async () => {
    if (!persona) return;
    await fetch("/api/persona", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(persona),
    });
  };

  return (
    <section className="grid gap-8 lg:grid-cols-2">
      <div className="space-y-4">
        <h1 className="text-xl font-semibold">Knowledge base</h1>
        <form className="space-y-2" onSubmit={(event) => void upload(event)}>
          <Field label="Upload file" htmlFor="kb-file">
            <Input id="kb-file" name="file" type="file" />
          </Field>
          <Button type="submit">Upload</Button>
        </form>
        <div className="flex gap-2">
          <Input value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://…" />
          <Button variant="ghost" onClick={() => void addUrl()}>
            Add URL
          </Button>
        </div>
        <div className="flex gap-2">
          <Input value={repo} onChange={(event) => setRepo(event.target.value)} placeholder="owner/repo" />
          <Button variant="ghost" onClick={() => void addRepo()}>
            Add repo
          </Button>
        </div>
        <ul className="divide-y divide-zinc-800 rounded border border-zinc-800">
          {docs.map((doc) => (
            <li key={doc.id} className="flex items-center justify-between px-3 py-2 text-sm">
              <span>
                {doc.title} · {doc.kind} · {doc.chunks} chunks
              </span>
              <Button
                variant="danger"
                onClick={() => {
                  void fetch(`/api/kb/documents/${doc.id}`, { method: "DELETE" }).then(() => reload());
                }}
              >
                Delete
              </Button>
            </li>
          ))}
        </ul>
        <div className="flex gap-2">
          <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Test search" />
          <Button onClick={() => void search()}>Search</Button>
        </div>
        <ul className="space-y-2 text-sm text-zinc-300">
          {hits.map((hit) => (
            <li key={hit.id} className="rounded border border-zinc-800 p-2">
              <p className="text-xs text-zinc-500">{hit.title}</p>
              {hit.text}
            </li>
          ))}
        </ul>
      </div>
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Persona</h2>
        {persona ? (
          <>
            <Field label="Tone" htmlFor="tone">
              <Textarea id="tone" value={persona.tone} onChange={(event) => setPersonaDraft({ ...persona, tone: event.target.value })} />
            </Field>
            <Field label="Audience" htmlFor="audience">
              <Input id="audience" value={persona.audience} onChange={(event) => setPersonaDraft({ ...persona, audience: event.target.value })} />
            </Field>
            <Field label="Do" htmlFor="do">
              <Textarea id="do" value={persona.do.join("\n")} onChange={(event) => setPersonaDraft({ ...persona, do: event.target.value.split("\n") })} />
            </Field>
            <Field label="Don't" htmlFor="dont">
              <Textarea id="dont" value={persona.dont.join("\n")} onChange={(event) => setPersonaDraft({ ...persona, dont: event.target.value.split("\n") })} />
            </Field>
            <Field label="Banned phrases" htmlFor="banned">
              <Textarea
                id="banned"
                value={persona.banned_phrases.join("\n")}
                onChange={(event) => setPersonaDraft({ ...persona, banned_phrases: event.target.value.split("\n") })}
              />
            </Field>
            <Field label="Sample posts" htmlFor="samples">
              <Textarea
                id="samples"
                value={persona.sample_posts.join("\n")}
                onChange={(event) => setPersonaDraft({ ...persona, sample_posts: event.target.value.split("\n") })}
              />
            </Field>
            <Field label="Signature CTA" htmlFor="cta">
              <Input id="cta" value={persona.signature_cta} onChange={(event) => setPersonaDraft({ ...persona, signature_cta: event.target.value })} />
            </Field>
            <Button onClick={() => void savePersona()}>Save persona</Button>
          </>
        ) : null}
      </div>
    </section>
  );
}
