import { useEffect, useState } from "react";
import { Printer } from "lucide-react";
import { Etiquette, FORMATS_ETIQUETTE, type FormatEtiquette, type SujetEtiquette } from "@/components/Etiquette";
import { Champ } from "@/components/Champ";
import { Modal } from "@/components/Modal";
import { PAGE_A4_SANS_MARGE, ZoneImpression } from "@/components/ZoneImpression";

const CLE_FORMAT = "gtvgestion.format-etiquette";
const PAR_PLANCHE = 24;

interface Props {
  ouvert: boolean;
  materiels: SujetEtiquette[];
  onFermer: () => void;
}

/** Aperçu et impression d'étiquettes code-barre (une ou plusieurs, en plusieurs exemplaires). */
export function ImpressionEtiquettes({ ouvert, materiels, onFermer }: Props) {
  const [format, setFormat] = useState<FormatEtiquette>(
    () => (localStorage.getItem(CLE_FORMAT) as FormatEtiquette | null) ?? "50x30",
  );
  const [copies, setCopies] = useState(1);

  useEffect(() => localStorage.setItem(CLE_FORMAT, format), [format]);
  useEffect(() => {
    if (ouvert) setCopies(1);
  }, [ouvert]);

  const imprimables = materiels.filter((m) => m.code_barre);
  const ignores = materiels.length - imprimables.length;
  const etiquettes = imprimables.flatMap((m) => Array.from({ length: copies }, (_, i) => ({ m, cle: `${m.id}-${i}` })));

  const reglePage = format === "50x30" ? "@page { size: 50mm 30mm; margin: 0; }" : PAGE_A4_SANS_MARGE;

  return (
    <>
      <Modal
        ouvert={ouvert}
        titre={materiels.length === 1 ? `Étiquette ${materiels[0].reference}` : `Étiquettes (${imprimables.length})`}
        onFermer={onFermer}
        largeur="md"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={onFermer}>
              Fermer
            </button>
            <button type="button" className="btn-primary" disabled={etiquettes.length === 0} onClick={() => window.print()}>
              <Printer className="h-4 w-4" /> Imprimer {etiquettes.length > 1 ? `${etiquettes.length} étiquettes` : ""}
            </button>
          </>
        }
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-[1fr_120px]">
            <Champ label="Format">
              <select className="input" value={format} onChange={(e) => setFormat(e.target.value as FormatEtiquette)}>
                {(Object.keys(FORMATS_ETIQUETTE) as FormatEtiquette[]).map((f) => (
                  <option key={f} value={f}>
                    {FORMATS_ETIQUETTE[f].libelle}
                  </option>
                ))}
              </select>
            </Champ>
            <Champ label="Exemplaires">
              <input
                type="number"
                min={1}
                max={50}
                className="input"
                value={copies}
                onChange={(e) => setCopies(Math.min(50, Math.max(1, Number(e.target.value) || 1)))}
              />
            </Champ>
          </div>
          {ignores > 0 && (
            <p className="rounded-lg bg-orange-50 p-3 text-sm text-orange-800">
              {ignores} élément(s) sans code-barre ne seront pas imprimés.
            </p>
          )}
          <div className="flex flex-wrap justify-center gap-3 rounded-lg bg-slate-100 p-4">
            {imprimables.slice(0, 6).map((m) => (
              <div key={m.id} className="shadow-md ring-1 ring-slate-300">
                <Etiquette materiel={m} format={format} />
              </div>
            ))}
            {imprimables.length > 6 && (
              <p className="w-full text-center text-xs text-slate-500">… et {imprimables.length - 6} autre(s)</p>
            )}
          </div>
          <p className="text-xs text-slate-500">
            Dans la fenêtre d'impression, choisissez l'imprimante, l'échelle « 100 % » (taille réelle) et désactivez
            les en-têtes et pieds de page.
          </p>
        </div>
      </Modal>

      {ouvert && (
        <ZoneImpression page={reglePage}>
          {format === "50x30" ? (
              etiquettes.map(({ m, cle }) => (
                <Etiquette key={cle} materiel={m} format={format} style={{ breakAfter: "page", pageBreakAfter: "always" }} />
              ))
            ) : (
              // Une grille de 3 × 8 par feuille A4 (210 × 297 mm), sans marge
              Array.from({ length: Math.ceil(etiquettes.length / PAR_PLANCHE) }, (_, page) => (
                <div
                  key={page}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(3, 70mm)",
                    gridTemplateRows: "repeat(8, 37mm)",
                    width: "210mm",
                    height: "296mm",
                    breakAfter: "page",
                    pageBreakAfter: "always",
                  }}
                >
                  {etiquettes.slice(page * PAR_PLANCHE, (page + 1) * PAR_PLANCHE).map(({ m, cle }) => (
                    <Etiquette key={cle} materiel={m} format={format} />
                  ))}
                </div>
              ))
            )}
        </ZoneImpression>
      )}
    </>
  );
}
