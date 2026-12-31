import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { BarChart3, FileSpreadsheet, FileText, Printer } from "lucide-react";
import { statsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { Barres } from "@/components/Barres";
import { BoutonToutExporter } from "@/components/BoutonsExport";
import { Bandeau, Carte } from "@/components/Carte";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { Panneau } from "@/components/Panneau";
import { useToast } from "@/components/Toast";
import { PAGE_A4, ZoneImpression } from "@/components/ZoneImpression";
import { aujourdhui, dureeLisible, formatDate, formatDateHeure } from "@/lib/format";
import { telecharger } from "@/lib/telecharger";
import { useAuth } from "@/auth/AuthContext";
import type { Rapport } from "@/types";

function TableauImpression({ titre, entetes, lignes }: { titre: string; entetes: string[]; lignes: (string | number)[][] }) {
  return (
    <section className="mt-6 break-inside-avoid">
      <h2 className="mb-2 text-[12pt] font-bold">{titre}</h2>
      <table className="w-full border-collapse text-[10pt]">
        <thead>
          <tr>
            {entetes.map((e, i) => (
              <th key={e} className={`border border-slate-400 bg-slate-100 px-2 py-1 ${i === entetes.length - 1 ? "text-right" : "text-left"}`}>
                {e}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lignes.length === 0 ? (
            <tr>
              <td colSpan={entetes.length} className="border border-slate-400 px-2 py-1 text-slate-500">
                Aucune donnée.
              </td>
            </tr>
          ) : (
            lignes.map((l, i) => (
              <tr key={i}>
                {l.map((v, j) => (
                  <td key={j} className={`border border-slate-400 px-2 py-1 ${j === l.length - 1 ? "text-right" : ""}`}>
                    {v}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </section>
  );
}

/** Version imprimable (A4) du rapport : tableaux seulement, lisibles en noir et blanc. */
function RapportImprimable({ data }: { data: Rapport }) {
  return (
    <div className="font-sans text-[10pt] text-black">
      <header className="flex items-start justify-between border-b-2 border-black pb-3">
        <div>
          <div className="text-[13pt] font-bold">Gabon Télévision · Service magasin</div>
          <div className="text-[16pt] font-bold">Rapport d'activité du matériel</div>
          <div>
            Période du {formatDate(data.date_debut)} au {formatDate(data.date_fin)}
          </div>
        </div>
        <div className="text-right text-[9pt] text-slate-600">
          GTV Gestion
          <br />
          Édité le {formatDateHeure(new Date().toISOString())}
        </div>
      </header>
      <TableauImpression
        titre="Synthèse"
        entetes={["Indicateur", "Valeur"]}
        lignes={[
          ["Sorties", data.nb_sorties],
          ["Retours", data.nb_retours],
          ["Prêts en retard", data.nb_retards],
          ["Durée moyenne d'un prêt", dureeLisible(data.duree_moyenne_heures)],
        ]}
      />
      <TableauImpression
        titre="Matériels les plus sortis"
        entetes={["Référence", "Désignation", "Sorties"]}
        lignes={data.top_materiels.map((m) => [m.reference, m.designation, m.nb_sorties])}
      />
      <TableauImpression
        titre="Sorties par catégorie"
        entetes={["Catégorie", "Sorties"]}
        lignes={data.par_categorie.map((c) => [c.categorie, c.nb_sorties])}
      />
      <TableauImpression
        titre="Principaux emprunteurs"
        entetes={["Emprunteur", "Service", "Sorties"]}
        lignes={data.top_emprunteurs.map((e) => [e.nom_complet, e.service ?? "—", e.nb_sorties])}
      />
    </div>
  );
}

export function RapportsPage() {
  const peutExporter = useAuth().peut("magasin.exports");
  const [debut, setDebut] = useState(aujourdhui(-29));
  const [fin, setFin] = useState(aujourdhui());

  const { data, isLoading, error } = useQuery({
    queryKey: ["rapports", debut, fin],
    queryFn: () => statsApi.rapports(debut, fin),
    placeholderData: keepPreviousData,
    enabled: Boolean(debut && fin),
  });

  const toast = useToast();
  const [exportEnCours, setExportEnCours] = useState<string | null>(null);
  const exporter = async (url: string, params: Record<string, string>, defaut: string) => {
    setExportEnCours(url);
    try {
      const nom = await telecharger(url, params, defaut);
      toast.succes("Téléchargement terminé.", { detail: nom });
    } catch (e) {
      toast.erreur(messageErreur(e));
    } finally {
      setExportEnCours(null);
    }
  };
  const periode = { date_debut: debut, date_fin: fin };

  const raccourci = (jours: number) => {
    setDebut(aujourdhui(-(jours - 1)));
    setFin(aujourdhui());
  };

  return (
    <div className="space-y-4">
      <EnTetePage
        titre="Rapports"
        sousTitre={data ? `Période du ${formatDate(data.date_debut)} au ${formatDate(data.date_fin)}` : undefined}
        actions={
          <>
            {peutExporter && (
              <>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => exporter("/magasin/exports/rapport.xlsx", periode, "rapport.xlsx")}
                  disabled={exportEnCours !== null || !data}
                >
                  <FileSpreadsheet className="h-4 w-4 text-emerald-600" /> Excel
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => exporter("/magasin/exports/rapport.pdf", periode, "rapport_magasin.pdf")}
                  disabled={exportEnCours !== null || !data}
                  title="Rapport de la période au format PDF"
                >
                  <FileText className="h-4 w-4 text-direct-600" /> Rapport PDF
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => exporter("/magasin/exports/etat-stock.pdf", {}, "etat_stock.pdf")}
                  disabled={exportEnCours !== null}
                  title="État complet du stock à ce jour, au format PDF"
                >
                  <FileText className="h-4 w-4 text-brand-600" /> État du stock PDF
                </button>
                <BoutonToutExporter url="/magasin/exports/archive.zip" params={periode} nom="export_magasin.zip" />
              </>
            )}
            {peutExporter && (
              <button
                type="button"
                className="btn-secondary"
                onClick={() => window.print()}
                disabled={!data}
                title="Imprimer, ou enregistrer en PDF avec « Microsoft Print to PDF »"
              >
                <Printer className="h-4 w-4" /> Imprimer
              </button>
            )}
          </>
        }
      />
      {data && (
        <ZoneImpression page={PAGE_A4}>
          <RapportImprimable data={data} />
        </ZoneImpression>
      )}

      <div className="barre-filtres card flex flex-wrap items-end gap-3 p-4">
        <div>
          <label className="label">Du</label>
          <input type="date" className="input w-44" value={debut} max={fin} onChange={(e) => setDebut(e.target.value)} />
        </div>
        <div>
          <label className="label">Au</label>
          <input type="date" className="input w-44" value={fin} min={debut} onChange={(e) => setFin(e.target.value)} />
        </div>
        <div className="flex gap-2">
          <button type="button" className="btn-secondary btn-sm" onClick={() => raccourci(7)}>
            7 jours
          </button>
          <button type="button" className="btn-secondary btn-sm" onClick={() => raccourci(30)}>
            30 jours
          </button>
          <button type="button" className="btn-secondary btn-sm" onClick={() => raccourci(365)}>
            12 mois
          </button>
        </div>
      </div>

      {error && <MessageErreur message={messageErreur(error)} />}
      {isLoading ? (
        <Chargement />
      ) : !data ? null : (
        <>
          <Bandeau className="grid-cols-2 lg:grid-cols-4">
            <Carte titre="Sorties" valeur={data.nb_sorties} />
            <Carte titre="Retours" valeur={data.nb_retours} />
            <Carte titre="Prêts en retard" valeur={data.nb_retards} alerte={data.nb_retards > 0} />
            <Carte titre="Durée moyenne d'un prêt" valeur={dureeLisible(data.duree_moyenne_heures)} />
          </Bandeau>

          {data.nb_sorties === 0 ? (
            <div className="card">
              <EtatVide icone={<BarChart3 className="h-10 w-10" />} titre="Aucune sortie sur cette période" description="Élargissez la période pour afficher les statistiques." />
            </div>
          ) : (
            <div className="grid items-start gap-4 lg:grid-cols-2 xl:grid-cols-3">
              <Panneau titre="Matériels les plus sortis" compteur={data.top_materiels.length} className="max-h-[32rem]">
                <Barres
                  lignes={data.top_materiels.map((m) => ({ cle: m.reference, libelle: m.reference, detail: m.designation, nombre: m.nb_sorties }))}
                />
              </Panneau>
              <Panneau titre="Sorties par catégorie" compteur={data.par_categorie.length} className="max-h-[32rem]">
                <Barres lignes={data.par_categorie.map((c) => ({ cle: c.categorie, libelle: c.categorie, nombre: c.nb_sorties }))} />
              </Panneau>
              <Panneau titre="Principaux emprunteurs" compteur={data.top_emprunteurs.length} className="max-h-[32rem]">
                <Barres
                  lignes={data.top_emprunteurs.map((e) => ({ cle: e.emprunteur_id, libelle: e.nom_complet, detail: e.service, nombre: e.nb_sorties }))}
                />
              </Panneau>
            </div>
          )}
        </>
      )}
    </div>
  );
}
