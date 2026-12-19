import React, { createContext, useContext } from "react";
import { DEFAULT_BRAND, type BrandKit } from "./types";

const BrandContext = createContext<BrandKit>(DEFAULT_BRAND);

export const BrandProvider: React.FC<{ brand: BrandKit; children: React.ReactNode }> = ({ brand, children }) => (
  <BrandContext.Provider value={brand}>{children}</BrandContext.Provider>
);

export function useBrand(): BrandKit {
  return useContext(BrandContext);
}
