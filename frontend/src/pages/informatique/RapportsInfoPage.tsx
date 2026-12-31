import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { FileText } from "lucide-react";
import { statsInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Barres } from "@/components/Barres";
import { BoutonsExport, BoutonToutExporter } from "@/components/BoutonsExport";
import { Bandeau, Carte } from "@/components/Carte";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { Panneau, PanneauVide } from "@/components/Panneau";
import { useTelechargement } from "@/components/informatique/communs";
import { aujourdhui, dureeLisible, formatDate, formatFCFA } from "@/lib/format";
import type { CompteLibelle } from "@/types";

function Classement({ titre, lignes }: { titre: string; lignes: CompteLibelle[] }) {
  return (
    <Panneau titre={titre} className="max-h-[32rem]">
      {lignes.length === 0 ? (
        <PanneauVide texte="Aucune donnée sur la période." />
      ) : (
        <Barres lignes={lignes} />
      )}
    </Panneau>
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
    <div className="space-y-4">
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
          <Bandeau className="grid-cols-2 lg:grid-cols-5">
            <Carte titre="Interventions" valeur={data.nb_interventions} />
            <Carte titre="Terminées" valeur={data.nb_interventions_terminees} />
            <Carte titre="Durée moyenne" valeur={dureeLisible(data.duree_moyenne_heures)} />
            <Carte titre="Coût de la maintenance" valeur={formatFCFA(data.cout_total)} />
            <Carte titre="Valeur du parc" valeur={formatFCFA(data.valeur_parc)} className="col-span-2 lg:col-span-1" />
          </Bandeau>
          <div className="grid items-start gap-4 lg:grid-cols-3">
            <Classement titre="Interventions par type" lignes={data.pannes_par_type} />
            <Classement titre="Équipements les plus en panne" lignes={data.equipements_plus_en_panne} />
            <Classement titre="Mouvements du parc" lignes={data.mouvements_par_type} />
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
