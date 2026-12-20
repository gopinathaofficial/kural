import { useCallback, useSyncExternalStore } from "react";
import { useSearchParams } from "react-router";

export function useMedia(query: string) {
  const subscribe = useCallback((notify: () => void) => {
    const media = matchMedia(query);
    media.addEventListener("change", notify);
    return () => media.removeEventListener("change", notify);
  }, [query]);
  return useSyncExternalStore(subscribe, () => matchMedia(query).matches);
}

export function useFilters() {
  const [params, set] = useSearchParams();
  const page = Number(params.get("page"));
  return {
    params,
    page: Number.isSafeInteger(page) && page > 0 ? page : 1,
    change(key: string, value: string) {
      const next = new URLSearchParams(params);
      if (key !== "page") next.delete("page");
      if (value) next.set(key, value);
      else next.delete(key);
      set(next, { replace: key === "q", preventScrollReset: key !== "page" });
    },
    clear: () => set({}),
  };
}
