import { ChevronLeft, ChevronRight } from "lucide-react";

interface Props {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
}

/** Numéros à afficher : première, dernière, la page courante et ses voisines ; « … » pour les trous. */
export function pagesVisibles(page: number, nbPages: number): (number | "…")[] {
  const garder = new Set([1, nbPages, page - 1, page, page + 1].filter((n) => n >= 1 && n <= nbPages));
  // Évite un « … » qui ne cacherait qu'une seule page
  if (garder.has(3)) garder.add(2);
  if (garder.has(nbPages - 2)) garder.add(nbPages - 1);
  const tries = [...garder].sort((a, b) => a - b);
  const sortie: (number | "…")[] = [];
  tries.forEach((n, i) => {
    if (i > 0 && n - tries[i - 1] > 1) sortie.push("…");
    sortie.push(n);
  });
  return sortie;
}

const BOUTON =
  "inline-flex h-8 min-w-8 items-center justify-center rounded px-2 text-sm tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ciel-400 disabled:cursor-not-allowed disabled:opacity-40";

export function Pagination({ page, pageSize, total, onPage }: Props) {
  const nbPages = Math.max(1, Math.ceil(total / pageSize));
  const debut = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const fin = Math.min(total, page * pageSize);
  return (
    <nav
      aria-label="Pagination"
      className="flex items-center justify-between gap-4 border-t border-slate-200 bg-slate-50/60 px-4 py-2 text-sm text-slate-500"
    >
      <span className="tabular-nums">
        <span className="font-semibold text-slate-700">
          {debut}–{fin}
        </span>{" "}
        sur <span className="font-semibold text-slate-700">{total}</span>
      </span>
      {nbPages > 1 && (
        <div className="flex items-center gap-1">
          <button
            type="button"
            className={`${BOUTON} text-slate-600 hover:bg-slate-200/70`}
            disabled={page <= 1}
            onClick={() => onPage(page - 1)}
            aria-label="Page précédente"
            title="Page précédente"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          {pagesVisibles(page, nbPages).map((n, i) =>
            n === "…" ? (
              <span key={`e${i}`} className="px-1 text-slate-400" aria-hidden>
                …
              </span>
            ) : (
              <button
                key={n}
                type="button"
                className={`${BOUTON} ${n === page ? "bg-brand-600 font-semibold text-white" : "text-slate-600 hover:bg-slate-200/70"}`}
                aria-current={n === page ? "page" : undefined}
                aria-label={`Page ${n}`}
                onClick={() => n !== page && onPage(n)}
              >
                {n}
              </button>
            ),
          )}
          <button
            type="button"
            className={`${BOUTON} text-slate-600 hover:bg-slate-200/70`}
            disabled={page >= nbPages}
            onClick={() => onPage(page + 1)}
            aria-label="Page suivante"
            title="Page suivante"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </nav>
  );
}
