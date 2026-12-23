import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { statsInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { BoutonsExport, BoutonToutExporter } from "@/components/BoutonsExport";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { useTelechargement } from "@/components/informatique/communs";
import { aujourdhui, dureeLisible, formatDate, formatFCFA } from "@/lib/format";
import type { CompteLibelle } from "@/types";

function Indicateur({ titre, valeur }: { titre: string; valeur: string | number }) {
  return (
    <div className="card p-4">
      <div className="text-xs text-slate-500">{titre}</div>
      <div className="chiffres mt-1 text-2xl font-semibold text-brand-950">{valeur}</div>
    </div>
  );
}

function Tableau({ titre, entete, lignes }: { titre: string; entete: string; lignes: CompteLibelle[] }) {
  return (
    <div className="card overflow-hidden">
      <h2 className="border-b border-slate-100 px-4 py-3 font-semibold text-slate-800">{titre}</h2>
      {lignes.length === 0 ? (
        <p className="px-4 py-3 text-sm text-slate-400">Aucune donnée sur la période.</p>
      ) : (
        <table className="table-base">
          <thead>
            <tr>
              <th>{entete}</th>
              <th className="text-right">Nombre</th>
            </tr>
          </thead>
          <tbody>
            {lignes.map((l) => (
              <tr key={l.cle}>
                <td>{l.libelle}</td>
                <td className="chiffres text-right">{l.nombre}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

const LISTES = [
  { libelle: "Parc", url: "/informatique/exports/equipements", nom: "parc_informatique" },
  { libelle: "Affectations", url: "/informatique/exports/affectations", nom: "affectations" },
  { libelle: "Interventions", url: "/informatique/exports/interventions", nom: "interventions" },
  { libelle: "Logiciels", url: "/informatique/exports/logiciels", nom: "logiciels" },
];

/** Rapport de période du parc (interventions, pannes, mouvements) et exports Excel / PDF. */
export function RapportsInfoPage() {
  const { peut } = useAuth();
  const exports = peut("informatique.exports");
  const [debut, setDebut] = useState(aujourdhui(-29));
  const [fin, setFin] = useState(aujourdhui());
  const { enCours, lancer } = useTelechargement();

  const { data, isLoading, error } = useQuery({
    queryKey: ["info-rapport", debut, fin],
    queryFn: () => statsInfoApi.rapport(debut, fin),
    placeholderData: keepPreviousData,
    enabled: Boolean(debut && fin),
  });

  const raccourci = (jours: number) => {
    setDebut(aujourdhui(-(jours - 1)));
    setFin(aujourdhui());
  };
  const periode = { date_debut: debut, date_fin: fin };

  return (
    <div className="space-y-6">
      <EnTetePage
        titre="Rapports du parc"
        sousTitre={data?.date_debut && data.date_fin ? `Période du ${formatDate(data.date_debut)} au ${formatDate(data.date_fin)}` : undefined}
        actions={
          exports && (
            <>
              <button type="button" className="btn-secondary" disabled={enCours !== null || !data} onClick={() => lancer("/informatique/exports/rapport.pdf", periode, "rapport_informatique.pdf")}>
                <FileText className="h-4 w-4 text-direct-600" /> Rapport PDF
              </button>
              <button type="button" className="btn-secondary" disabled={enCours !== null} onClick={() => lancer("/informatique/exports/etat-parc.pdf", {}, "etat_parc.pdf")}>
                <FileText className="h-4 w-4 text-brand-600" /> État du parc PDF
              </button>
            </>
          )
        }
      />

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
          <button type="button" className="btn-secondary btn-sm" onClick={() => raccourci(30)}>
            30 jours
          </button>
          <button type="button" className="btn-secondary btn-sm" onClick={() => raccourci(90)}>
            3 mois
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
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
            <Indicateur titre="Interventions" valeur={data.nb_interventions} />
            <Indicateur titre="Terminées" valeur={data.nb_interventions_terminees} />
            <Indicateur titre="Durée moyenne" valeur={dureeLisible(data.duree_moyenne_heures)} />
            <Indicateur titre="Coût de la maintenance" valeur={formatFCFA(data.cout_total)} />
            <Indicateur titre="Valeur du parc" valeur={formatFCFA(data.valeur_parc)} />
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <Tableau titre="Interventions par type" entete="Type" lignes={data.pannes_par_type} />
            <Tableau titre="Équipements les plus en panne" entete="Équipement" lignes={data.equipements_plus_en_panne} />
            <Tableau titre="Mouvements du parc" entete="Mouvement" lignes={data.mouvements_par_type} />
          </div>
        </>
      )}

      {exports && (
        <div className="card p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold text-slate-800">Listes complètes</h2>
            <BoutonToutExporter url="/informatique/exports/archive.zip" params={periode} nom="export_informatique.zip" />
          </div>
          <div className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
            {LISTES.map((l) => (
              <div key={l.url} className="flex items-center justify-between gap-3 border-b border-slate-100 py-1.5 last:border-b-0">
                <span className="text-sm text-slate-700">{l.libelle}</span>
                <BoutonsExport url={l.url} nom={l.nom} titre={`la liste « ${l.libelle} »`} />
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-slate-500">
            L'archive ZIP contient toutes ces listes en Excel et en PDF, l'état du parc et le rapport de la période choisie.
          </p>
        </div>
      )}
    </div>
  );
}
