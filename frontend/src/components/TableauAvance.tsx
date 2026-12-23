import { useEffect, useRef, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ChevronsUpDown, X } from "lucide-react";
import type { Tri } from "@/lib/tri";

/** En-tête de colonne triable : clic = croissant, re-clic = décroissant, 3e clic = ordre par défaut. */
export function EnTeteTriable({
  champ,
  tri,
  children,
  className = "",
  droite = false,
}: {
  champ: string;
  tri: Tri;
  children: ReactNode;
  className?: string;
  droite?: boolean;
}) {
  const sens = tri.sens(champ);
  const Icone = sens === "asc" ? ArrowUp : sens === "desc" ? ArrowDown : ChevronsUpDown;
  return (
    <th
      className={`${droite ? "!text-right" : ""} ${className}`}
      aria-sort={sens === "asc" ? "ascending" : sens === "desc" ? "descending" : "none"}
    >
      <button
        type="button"
        className={`entete-triable ${droite ? "flex-row-reverse" : ""} ${sens ? "entete-triable-actif" : ""}`}
        onClick={() => tri.trier(champ)}
        title={sens === "asc" ? "Trié par ordre croissant" : sens === "desc" ? "Trié par ordre décroissant" : "Trier"}
      >
        <span>{children}</span>
        <Icone className="h-3.5 w-3.5 shrink-0" aria-hidden />
      </button>
    </th>
  );
}

/** Case à cocher qui sait afficher l'état « partiel » (une partie de la page cochée). */
export function CaseSelection({
  etat,
  onChange,
  libelle,
}: {
  etat: boolean | "partiel";
  onChange: () => void;
  libelle: string;
}) {
  const ref = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = etat === "partiel";
  }, [etat]);
  return (
    <input
      ref={ref}
      type="checkbox"
      className="case-selection"
      checked={etat === true}
      onChange={onChange}
      onClick={(e) => e.stopPropagation()}
      aria-label={libelle}
    />
  );
}

/** Barre d'actions collante, visible dès qu'au moins une ligne est cochée. */
export function BarreSelection({
  nombre,
  onVider,
  children,
}: {
  nombre: number;
  onVider: () => void;
  children: ReactNode;
}) {
  if (nombre === 0) return null;
  return (
    <div className="barre-selection" role="region" aria-label="Actions sur la sélection">
      <span className="chiffres text-sm font-semibold">
        {nombre} sélectionné{nombre > 1 ? "s" : ""}
      </span>
      <span className="hidden h-5 w-px bg-white/25 sm:block" aria-hidden />
      <div className="flex flex-1 flex-wrap items-center gap-2">{children}</div>
      <button type="button" className="barre-selection-fermer" onClick={onVider} title="Désélectionner tout" aria-label="Désélectionner tout">
        <X className="h-4 w-4" />
      </button>
    </div>
  );
}
