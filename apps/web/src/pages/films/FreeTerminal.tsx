import { useParams } from "react-router";
import { Frame } from "./Frame";
import { Terminal } from "./Terminal";

/** Claude Code or Cursor itself, in the Kural folder, just as in your own terminal. */
export function FreeTerminal() {
  const who = useParams().who === "cursor" ? "cursor" : "claude";
  return <Frame><section className="cut-free"><Terminal key={who} who={who} /></section></Frame>;
}
