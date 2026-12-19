import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, X } from "lucide-react";

export interface OptionRecherche {
  valeur: number;
  libelle: string;
  detail?: string;
}

interface Props {
  options: OptionRecherche[];
  valeur: number | null;
  onChange: (valeur: number | null) => void;
  placeholder?: string;
  erreur?: boolean;
  desactive?: boolean;
}

function normaliser(t: string): string {
  return t
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

/** Liste déroulante avec filtre texte (insensible aux accents). */
export function SelectRecherche({ options, valeur, onChange, placeholder, erreur, desactive }: Props) {
  const [ouvert, setOuvert] = useState(false);
  const [filtre, setFiltre] = useState("");
  const [survol, setSurvol] = useState(0);
  const conteneur = useRef<HTMLDivElement>(null);
  const selection = options.find((o) => o.valeur === valeur) ?? null;

  const filtrees = useMemo(() => {
    const f = normaliser(filtre.trim());
    if (!f) return options;
    return options.filter((o) => normaliser(`${o.libelle} ${o.detail ?? ""}`).includes(f));
  }, [options, filtre]);

  useEffect(() => {
    const clic = (e: MouseEvent) => {
      if (conteneur.current && !conteneur.current.contains(e.target as Node)) setOuvert(false);
    };
    document.addEventListener("mousedown", clic);
    return () => document.removeEventListener("mousedown", clic);
  }, []);

  useEffect(() => setSurvol(0), [filtre]);

  const choisir = (o: OptionRecherche) => {
    onChange(o.valeur);
    setFiltre("");
    setOuvert(false);
  };

  return (
    <div ref={conteneur} className="relative">
      <div className="relative">
        <input
          className={`input pr-16 ${erreur ? "input-error" : ""}`}
          disabled={desactive}
          value={ouvert ? filtre : (selection?.libelle ?? "")}
          placeholder={selection ? selection.libelle : placeholder}
          onFocus={() => setOuvert(true)}
          onChange={(e) => {
            setFiltre(e.target.value);
            setOuvert(true);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setSurvol((s) => Math.min(s + 1, filtrees.length - 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setSurvol((s) => Math.max(s - 1, 0));
            } else if (e.key === "Enter") {
              e.preventDefault();
              const o = filtrees[survol];
              if (ouvert && o) choisir(o);
            } else if (e.key === "Escape") {
              setOuvert(false);
            }
          }}
        />
        <div className="absolute right-2 top-2 flex items-center gap-1 text-slate-400">
          {selection && !desactive && (
            <button type="button" onClick={() => onChange(null)} aria-label="Effacer" className="hover:text-slate-600">
              <X className="h-4 w-4" />
            </button>
          )}
          <ChevronDown className="h-4 w-4" />
        </div>
      </div>
      {ouvert && !desactive && (
        <ul className="absolute z-30 mt-1 max-h-64 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg">
          {filtrees.length === 0 ? (
            <li className="px-3 py-2 text-sm text-slate-400">Aucun résultat</li>
          ) : (
            filtrees.map((o, i) => (
              <li
                key={o.valeur}
                onMouseDown={(e) => {
                  e.preventDefault();
                  choisir(o);
                }}
                onMouseEnter={() => setSurvol(i)}
                className={`cursor-pointer px-3 py-2 text-sm ${i === survol ? "bg-brand-50" : ""} ${
                  o.valeur === valeur ? "font-semibold text-brand-800" : "text-slate-700"
                }`}
              >
                {o.libelle}
                {o.detail && <span className="ml-2 text-xs text-slate-400">{o.detail}</span>}
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
