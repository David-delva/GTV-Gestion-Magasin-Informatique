import { useEffect, useState } from "react";

export function useDebounce<T>(valeur: T, delai = 300): T {
  const [v, setV] = useState(valeur);
  useEffect(() => {
    const t = window.setTimeout(() => setV(valeur), delai);
    return () => window.clearTimeout(t);
  }, [valeur, delai]);
  return v;
}
