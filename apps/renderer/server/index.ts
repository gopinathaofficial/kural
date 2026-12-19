import Fastify from "fastify";

const PORT = Number(process.env.RENDERER_PORT ?? 3100);
const HOST = process.env.RENDERER_HOST ?? "0.0.0.0";
const DATA_DIR = process.env.DATA_DIR ?? "/data";

const app = Fastify({ logger: true });

app.get("/health", async () => ({ status: "ok", dataDir: DATA_DIR }));

app.listen({ port: PORT, host: HOST }).catch((err) => {
  app.log.error(err);
  process.exit(1);
});
