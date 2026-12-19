import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { fixturesEnabled } from "./api/client";
import { installFixtureFetch } from "./api/fixtures";
import "./index.css";

if (fixturesEnabled()) installFixtureFetch();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
