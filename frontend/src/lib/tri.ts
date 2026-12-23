import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

export type Sens = "asc" | "desc" | null;

/** Clic sur un en-tête : croissant, puis décroissant, puis retour à l'ordre par défaut. */
export function prochainTri(courant: string | null, champ: string): string | null {
  if (courant === champ) return `-${champ}`;
  if (courant === `-${champ}`) return null;
  return champ;
}

export function sensDe(courant: string | null, champ: string): Sens {
  if (courant === champ) return "asc";
  if (courant === `-${champ}`) return "desc";
  return null;
}

export interface Tri {
  /** Valeur envoyée à l'API (`champ` ou `-champ`), absente pour l'ordre par défaut */
  valeur: string | undefined;
  sens: (champ: string) => Sens;
  trier: (champ: string) => void;
}

/** Tri de liste gardé dans l'adresse (`?tri=`) : il survit au retour arrière et au rechargement. */
export function useTri(onChange?: () => void): Tri {
  const [params, setParams] = useSearchParams();
  const courant = params.get("tri");
  const trier = useCallback(
    (champ: string) => {
      const suivant = prochainTri(courant, champ);
      setParams(
        (p) => {
          const n = new URLSearchParams(p);
          if (suivant) n.set("tri", suivant);
          else n.delete("tri");
          return n;
        },
        { replace: true },
      );
      onChange?.();
    },
    [courant, setParams, onChange],
  );
  return { valeur: courant ?? undefined, sens: (champ) => sensDe(courant, champ), trier };
}
