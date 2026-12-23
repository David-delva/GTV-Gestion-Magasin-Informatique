import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BarChart3, FileSpreadsheet, FileText, Printer } from "lucide-react";
import { statsApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { BoutonToutExporter } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, EtatVide, MessageErreur } from "@/components/Feedback";
import { useToast } from "@/components/Toast";
import { PAGE_A4, ZoneImpression } from "@/components/ZoneImpression";
import { aujourdhui, dureeLisible, formatDate, formatDateHeure } from "@/lib/format";
import { telecharger } from "@/lib/telecharger";
import { useAuth } from "@/auth/AuthContext";
import type { Rapport } from "@/types";

// Série de couleurs des graphiques : bleus de la charte GTV d'abord, puis teintes distinctes
const COULEURS = ["#3d55a5", "#7bb2e0", "#10b981", "#e0353c", "#f59e0b", "#2f4389", "#14b8a6", "#677285", "#a855f7", "#f97316"];

function Indicateur({ titre, valeur, rouge = false }: { titre: string; valeur: string | number; rouge?: boolean }) {
  return (
    <div className={`card p-5 ${rouge ? "bg-red-50" : ""}`}>
      <div className={`text-2xl font-bold ${rouge ? "text-red-700" : "text-brand-900"}`}>{valeur}</div>
      <div className="text-sm text-slate-500">{titre}</div>
    </div>
  );
}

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
    <div className="space-y-6">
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
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Indicateur titre="Sorties" valeur={data.nb_sorties} />
            <Indicateur titre="Retours" valeur={data.nb_retours} />
            <Indicateur titre="Prêts en retard" valeur={data.nb_retards} rouge={data.nb_retards > 0} />
            <Indicateur titre="Durée moyenne d'un prêt" valeur={dureeLisible(data.duree_moyenne_heures)} />
          </div>

          {data.nb_sorties === 0 ? (
            <div className="card">
              <EtatVide icone={<BarChart3 className="h-10 w-10" />} titre="Aucune sortie sur cette période" description="Élargissez la période pour afficher les statistiques." />
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
              <div className="card p-5">
                <h2 className="mb-4 font-semibold text-brand-900">Top 10 des matériels les plus sortis</h2>
                <ResponsiveContainer width="100%" height={Math.max(220, data.top_materiels.length * 36)}>
                  <BarChart data={data.top_materiels} layout="vertical" margin={{ left: 20, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                    <XAxis type="number" allowDecimals={false} />
                    <YAxis type="category" dataKey="reference" width={110} tick={{ fontSize: 12 }} />
                    <Tooltip
                      formatter={(v: number) => [v, "Sorties"]}
                      labelFormatter={(ref: string) => {
                        const m = data.top_materiels.find((x) => x.reference === ref);
                        return m ? `${m.reference} · ${m.designation}` : ref;
                      }}
                    />
                    <Bar dataKey="nb_sorties" name="Sorties" fill="#3d55a5" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="card p-5">
                <h2 className="mb-4 font-semibold text-brand-900">Sorties par catégorie</h2>
                <ResponsiveContainer width="100%" height={320}>
                  <PieChart>
                    <Pie data={data.par_categorie} dataKey="nb_sorties" nameKey="categorie" outerRadius={110} label={({ value }: { value: number }) => value}>
                      {data.par_categorie.map((c, i) => (
                        <Cell key={c.categorie} fill={COULEURS[i % COULEURS.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(v: number) => [v, "Sorties"]} />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>

              <div className="card overflow-hidden xl:col-span-2">
                <div className="border-b border-slate-200 px-5 py-3">
                  <h2 className="font-semibold text-brand-900">Top emprunteurs</h2>
                </div>
                <table className="table-base">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Emprunteur</th>
                      <th>Service</th>
                      <th className="!text-right">Sorties</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.top_emprunteurs.map((e, i) => (
                      <tr key={e.emprunteur_id}>
                        <td className="text-slate-400">{i + 1}</td>
                        <td className="font-medium">{e.nom_complet}</td>
                        <td>{e.service ?? "—"}</td>
                        <td className="text-right font-semibold text-brand-800">{e.nb_sorties}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
