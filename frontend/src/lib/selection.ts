import { useCallback, useMemo, useState } from "react";

/**
 * Sélection de lignes d'une liste paginée : elle survit au changement de page (les éléments cochés
 * sur une autre page restent cochés) et se vide quand l'appelant le décide (filtres modifiés).
 */
export function useSelection<T extends { id: number }>() {
  const [elements, setElements] = useState<Map<number, T>>(() => new Map());

  const basculer = useCallback((item: T) => {
    setElements((m) => {
      const n = new Map(m);
      if (n.has(item.id)) n.delete(item.id);
      else n.set(item.id, item);
      return n;
    });
  }, []);

  /** « Tout cocher » de la page : coche tout, ou décoche tout si la page entière l'est déjà. */
  const basculerPage = useCallback((page: T[]) => {
    setElements((m) => {
      const n = new Map(m);
      const toutes = page.length > 0 && page.every((x) => n.has(x.id));
      for (const x of page) {
        if (toutes) n.delete(x.id);
        else n.set(x.id, x);
      }
      return n;
    });
  }, []);

  const vider = useCallback(() => setElements(new Map()), []);

  return useMemo(
    () => ({
      nombre: elements.size,
      ids: [...elements.keys()],
      items: [...elements.values()],
      estCoche: (id: number) => elements.has(id),
      etatPage: (page: T[]): boolean | "partiel" => {
        const n = page.filter((x) => elements.has(x.id)).length;
        return n === 0 ? false : n === page.length ? true : "partiel";
      },
      basculer,
      basculerPage,
      vider,
    }),
    [elements, basculer, basculerPage, vider],
  );
}

export type Selection<T extends { id: number }> = ReturnType<typeof useSelection<T>>;
