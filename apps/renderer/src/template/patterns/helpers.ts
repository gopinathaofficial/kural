import { C } from "../theme";

const ACCENTS: Record<string, string> = {
  primary: C.primary,
  blue: C.primary,
  amber: C.amber,
  green: C.green,
  red: C.red,
  muted: C.muted,
  ink: C.ink,
};

export const accentOf = (name?: string): string =>
  (name && ACCENTS[name]) ? ACCENTS[name] : C.primary;

export const softOf = (name?: string): string => {
  if (name === "amber") return C.amberSoft;
  if (name === "green") return C.greenSoft;
  if (name === "red") return C.redSoft;
  return C.primarySoft;
};
