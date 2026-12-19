import { useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import { ImagePlus, X } from "lucide-react";
import { useToast } from "@/components/Toast";
import { ACCEPT_IMAGES, erreurFichierImage, NB_MAX_IMAGES, tailleLisible } from "@/lib/images";

interface Props {
  fichiers: File[];
  onChange: (fichiers: File[]) => void;
  maximum?: number;
  desactive?: boolean;
}

/** Choix d'images locales (clic ou glisser-déposer) avec aperçus, avant envoi. */
export function SelecteurImages({ fichiers, onChange, maximum = NB_MAX_IMAGES, desactive = false }: Props) {
  const toast = useToast();
  const champ = useRef<HTMLInputElement>(null);
  const [survol, setSurvol] = useState(false);

  const apercus = useMemo(() => fichiers.map((f) => URL.createObjectURL(f)), [fichiers]);
  useEffect(() => () => apercus.forEach((u) => URL.revokeObjectURL(u)), [apercus]);

  const ajouter = (liste: FileList | null) => {
    if (!liste) return;
    const valides: File[] = [];
    for (const f of Array.from(liste)) {
      const erreur = erreurFichierImage(f);
      if (erreur) toast.erreur(erreur);
      else valides.push(f);
    }
    const places = maximum - fichiers.length;
    if (valides.length > places) toast.erreur(`${maximum} images maximum par matériel.`);
    if (places > 0) onChange([...fichiers, ...valides.slice(0, places)]);
    if (champ.current) champ.current.value = "";
  };

  const deposer = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setSurvol(false);
    if (!desactive) ajouter(e.dataTransfer.files);
  };

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        onClick={() => !desactive && champ.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !desactive) {
            e.preventDefault();
            champ.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setSurvol(true);
        }}
        onDragLeave={() => setSurvol(false)}
        onDrop={deposer}
        className={`flex cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border-2 border-dashed px-4 py-5 text-center text-sm transition ${
          survol ? "border-brand-500 bg-brand-50" : "border-slate-300 hover:border-brand-400 hover:bg-slate-50"
        } ${desactive ? "cursor-not-allowed opacity-60" : ""}`}
      >
        <ImagePlus className="h-7 w-7 text-slate-400" />
        <span className="font-medium text-slate-600">Ajouter des photos</span>
        <span className="text-xs text-slate-400">
          Cliquez ou glissez vos images ici (JPEG, PNG ou WebP, 5 Mo max, {maximum} max)
        </span>
        <input
          ref={champ}
          type="file"
          accept={ACCEPT_IMAGES}
          multiple
          className="hidden"
          onChange={(e) => ajouter(e.target.files)}
        />
      </div>

      {fichiers.length > 0 && (
        <ul className="mt-3 grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-5">
          {fichiers.map((f, i) => (
            <li key={`${f.name}-${i}`} className="group relative overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
              <img src={apercus[i]} alt={f.name} className="aspect-square w-full object-cover" />
              <div className="truncate px-1.5 py-1 text-[11px] text-slate-500" title={f.name}>
                {tailleLisible(f.size)}
              </div>
              {!desactive && (
                <button
                  type="button"
                  onClick={() => onChange(fichiers.filter((_, j) => j !== i))}
                  className="absolute right-1 top-1 rounded-full bg-white/90 p-1 text-slate-600 shadow hover:text-red-600"
                  aria-label={`Retirer ${f.name}`}
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
