import { FileArchive, FileSpreadsheet, FileText, Loader2 } from "lucide-react";
import type { Params } from "@/api/endpoints";
import { useTelechargement } from "@/components/informatique/communs";

/**
 * Export d'une liste en Excel et en PDF (mêmes filtres que l'écran).
 * `url` est l'adresse de l'export sans extension, ex. « /magasin/exports/materiels ».
 */
export function BoutonsExport({
  url,
  params = {},
  nom,
  titre = "la liste filtrée",
}: {
  url: string;
  params?: Params;
  /** Nom de fichier par défaut, sans extension */
  nom: string;
  titre?: string;
}) {
  const { enCours, lancer } = useTelechargement();
  const occupe = enCours !== null;
  return (
    <div className="inline-flex" role="group" aria-label="Exporter">
      <button
        type="button"
        className="btn-secondary rounded-r-none"
        disabled={occupe}
        onClick={() => lancer(`${url}.xlsx`, params, `${nom}.xlsx`)}
        title={`Exporter ${titre} en Excel`}
      >
        {enCours === `${url}.xlsx` ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSpreadsheet className="h-4 w-4 text-emerald-600" />}
        Excel
      </button>
      <button
        type="button"
        className="btn-secondary -ml-px rounded-l-none"
        disabled={occupe}
        onClick={() => lancer(`${url}.pdf`, params, `${nom}.pdf`)}
        title={`Exporter ${titre} en PDF`}
      >
        {enCours === `${url}.pdf` ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4 text-red-600" />}
        PDF
      </button>
    </div>
  );
}

/** « Tout exporter » : archive ZIP de toutes les listes (Excel et PDF) et des rapports. */
export function BoutonToutExporter({
  url,
  params = {},
  nom,
  libelle = "Tout exporter (ZIP)",
}: {
  url: string;
  params?: Params;
  nom: string;
  libelle?: string;
}) {
  const { enCours, lancer } = useTelechargement();
  return (
    <button
      type="button"
      className="btn-secondary"
      disabled={enCours !== null}
      onClick={() => lancer(url, params, nom)}
      title="Toutes les listes en Excel et en PDF, les états et le rapport de la période, dans une archive ZIP"
    >
      {enCours ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileArchive className="h-4 w-4 text-brand-600" />}
      {enCours ? "Préparation…" : libelle}
    </button>
  );
}
