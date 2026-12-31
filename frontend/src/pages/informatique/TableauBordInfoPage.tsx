import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Laptop, Plus, ShieldAlert } from "lucide-react";
import { statsInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Barres } from "@/components/Barres";
import { Bandeau, Carte, EnteteRangee } from "@/components/Carte";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { Panneau, PanneauVide } from "@/components/Panneau";
import { formatDate } from "@/lib/format";
import type { CompteLibelle, EquipementAlerte } from "@/types";

function Repartition({ titre, lignes, className = "" }: { titre: string; lignes: CompteLibelle[]; className?: string }) {
  return (
    <Panneau titre={titre} compteur={lignes.length} className={className}>
      {lignes.length === 0 ? (
        <PanneauVide texte="Aucune donnée." />
      ) : (
        <Barres lignes={lignes.map((l) => ({ cle: l.cle, libelle: l.libelle || "Non renseigné", nombre: l.nombre }))} />
      )}
    </Panneau>
  );
}

function ListeAlertes({
  titre,
  vide,
  lignes,
  repere,
  precision,
  className = "",
}: {
  titre: string;
  vide: string;
  lignes: EquipementAlerte[];
  /** Valeur qui justifie l'alerte (date d'échéance, âge), alignée à droite */
  repere: (a: EquipementAlerte) => string;
  /** Début de la seconde ligne, avant l'agent ou le service */
  precision?: (a: EquipementAlerte) => string;
  className?: string;
}) {
  return (
    <Panneau titre={titre} compteur={lignes.length} className={className}>
      {lignes.length === 0 ? (
        <PanneauVide icone={<CheckCircle2 className="text-emerald-400" />} texte={vide} />
      ) : (
        <ul className="divide-y divide-slate-100">
          {lignes.map((a) => {
            const suite = [precision?.(a), a.agent_nom || a.service].filter(Boolean).join(" · ");
            return (
              <li key={a.id} className="px-4 py-2 text-sm">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="min-w-0 truncate text-slate-700" title={a.designation}>
                    {a.designation}
                  </span>
                  <span className="chiffres shrink-0 text-xs font-semibold text-slate-600">{repere(a)}</span>
                </div>
                <div className="truncate text-xs text-slate-500">
                  <Link to={`/informatique/equipements/${a.id}`} className="font-medium text-brand-700 hover:underline">
                    {a.identifiant}
                  </Link>
                  {suite ? ` · ${suite}` : ""}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Panneau>
  );
}

export function TableauBordInfoPage() {
  const { peut } = useAuth();
  const { data, isLoading, error } = useQuery({
    queryKey: ["info-tableau-bord"],
    queryFn: statsInfoApi.tableauBord,
    refetchInterval: 60_000,
  });

  if (isLoading) return <Chargement />;
  if (error || !data) return <MessageErreur message={messageErreur(error)} />;

  const etat = (cle: string) => data.par_etat[cle] ?? 0;

  return (
    <div className="flex flex-col gap-4 tb:h-full tb:min-h-0">
      <EnTetePage
        compact
        titre="Parc informatique"
        sousTitre="État du parc, maintenance, garanties et renouvellement."
        actions={
          peut("informatique.gestion") && (
            <Link to="/informatique/equipements/nouveau" className="btn-primary">
              <Plus className="h-4 w-4" /> Nouvel équipement
            </Link>
          )
        }
      />

      <Bandeau className="grid-cols-2 sm:grid-cols-4 lg:grid-cols-[9rem_repeat(4,minmax(0,1fr))]">
        <EnteteRangee titre="Parc" icone={<Laptop />} />
        <Carte titre="Équipements" valeur={data.total} sous="hors réformés" lien="/informatique/equipements" />
        <Carte titre="En service" valeur={etat("en_service")} sous="affectés" lien="/informatique/affectations" />
        <Carte titre="En stock" valeur={etat("en_stock")} sous={`${etat("en_pret")} en prêt`} lien="/informatique/equipements" />
        <Carte titre="En maintenance" valeur={etat("en_maintenance")} sous={`${data.interventions_ouvertes} intervention(s) ouverte(s)`} lien="/informatique/interventions" />
        <EnteteRangee titre="À traiter" icone={<ShieldAlert />} />
        <Carte titre="Interventions urgentes" valeur={data.interventions_urgentes} alerte={data.interventions_urgentes > 0} lien="/informatique/interventions" />
        <Carte titre="Prêts en retard" valeur={data.prets_en_retard} alerte={data.prets_en_retard > 0} lien="/informatique/affectations" />
        <Carte titre="Garanties sous 90 j" valeur={data.garanties_a_echeance.length} />
        <Carte
          titre="Licences à échéance"
          valeur={data.licences_a_echeance}
          sous={data.licences_depassees ? `${data.licences_depassees} en dépassement` : undefined}
          lien="/informatique/logiciels"
        />
      </Bandeau>

      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-[17rem_minmax(0,1fr)_minmax(0,1fr)] tb:min-h-[17rem] tb:flex-1 tb:grid-rows-[minmax(0,1fr)]">
        <div className="flex min-h-0 min-w-0 flex-col gap-4 lg:col-span-2 xl:col-span-1">
          <Repartition titre="Par type" lignes={data.par_type} className="max-h-[20rem] tb:max-h-none tb:flex-1" />
          <Repartition titre="Par service" lignes={data.par_service} className="max-h-[20rem] tb:max-h-none tb:flex-1" />
        </div>
        <ListeAlertes
          titre="Garanties sous 90 jours"
          vide="Aucune garantie n'arrive à échéance."
          lignes={data.garanties_a_echeance}
          repere={(a) => (a.date ? formatDate(a.date) : "")}
          className="max-h-[24rem] tb:max-h-none"
        />
        <ListeAlertes
          titre={`À renouveler (plus de ${data.seuil_renouvellement_ans} ans)`}
          vide="Aucun équipement ne dépasse le seuil."
          lignes={data.a_renouveler}
          repere={(a) => a.detail}
          precision={(a) => (a.date ? `acquis le ${formatDate(a.date)}` : "")}
          className="max-h-[24rem] tb:max-h-none"
        />
      </div>
    </div>
  );
}
