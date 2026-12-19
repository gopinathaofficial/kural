import { C } from "../theme";

export const accentOf = (name?: string): string => {
  const accents: Record<string, string> = {
    primary: C.primary,
    blue: C.primary,
    amber: C.amber,
    green: C.green,
    red: C.red,
    muted: C.muted,
    ink: C.ink,
  };
  return name && accents[name] ? accents[name] : C.primary;
};

export const softOf = (name?: string): string => {
  if (name === "amber") return C.amberSoft;
  if (name === "green") return C.greenSoft;
  if (name === "red") return C.redSoft;
  return C.primarySoft;
};
