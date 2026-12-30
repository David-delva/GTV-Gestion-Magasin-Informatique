export interface LigneBarre {
  cle: string | number;
  libelle: string;
  /** Précision grise après le libellé (désignation, service…) */
  detail?: string | null;
  nombre: number;
}

/** Classement en barres : libellé, valeur, barre proportionnelle à la plus grande valeur. */
export function Barres({ lignes }: { lignes: LigneBarre[] }) {
  const max = Math.max(1, ...lignes.map((l) => l.nombre));
  return (
    <ul className="space-y-2 px-4 py-2.5">
      {lignes.map((l) => (
        <li key={l.cle} className="text-sm">
          <div className="flex items-baseline justify-between gap-3">
            <span className="min-w-0 truncate text-slate-700" title={l.detail ? `${l.libelle} · ${l.detail}` : l.libelle}>
              {l.libelle}
              {l.detail && <span className="text-slate-400"> · {l.detail}</span>}
            </span>
            <span className="chiffres shrink-0 font-semibold text-slate-900">{l.nombre}</span>
          </div>
          <div className="mt-1 h-1 rounded-full bg-slate-100">
            <div className="h-1 rounded-full bg-brand-500" style={{ width: `${(l.nombre / max) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}
