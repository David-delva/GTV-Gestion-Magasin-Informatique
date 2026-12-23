import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlarmClock, Boxes, CalendarClock, CheckCircle2, Laptop, PackageCheck, Plus, ShieldAlert, Wrench } from "lucide-react";
import { statsInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Carte } from "@/components/Carte";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { Panneau, PanneauVide } from "@/components/Panneau";
import { formatDate } from "@/lib/format";
import type { CompteLibelle, EquipementAlerte } from "@/types";

function Repartition({ titre, lignes, className = "" }: { titre: string; lignes: CompteLibelle[]; className?: string }) {
  const max = Math.max(1, ...lignes.map((l) => l.nombre));
  return (
    <Panneau titre={titre} compteur={lignes.length} className={className}>
      {lignes.length === 0 ? (
        <PanneauVide texte="Aucune donnée." />
      ) : (
        <ul className="space-y-2 px-4 py-3">
          {lignes.map((l) => (
            <li key={l.cle} className="text-sm">
              <div className="flex items-baseline justify-between gap-2">
                <span className="truncate text-slate-700" title={l.libelle || "Non renseigné"}>
                  {l.libelle || "Non renseigné"}
                </span>
                <span className="chiffres shrink-0 font-medium text-slate-900">{l.nombre}</span>
              </div>
              <div className="mt-1 h-1 rounded-full bg-slate-100">
                <div className="h-1 rounded-full bg-brand-500" style={{ width: `${(l.nombre / max) * 100}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </Panneau>
  );
}

function ListeAlertes({
  titre,
  vide,
  lignes,
  className = "",
}: {
  titre: string;
  vide: string;
  lignes: EquipementAlerte[];
  className?: string;
}) {
  return (
    <Panneau titre={titre} compteur={lignes.length} className={className}>
      {lignes.length === 0 ? (
        <PanneauVide icone={<CheckCircle2 className="text-emerald-400" />} texte={vide} />
      ) : (
        <ul className="divide-y divide-slate-100">
          {lignes.map((a) => (
            <li key={a.id} className="px-4 py-2 text-sm">
              <div className="truncate">
                <Link to={`/informatique/equipements/${a.id}`} className="font-medium text-brand-700 hover:underline">
                  {a.identifiant}
                </Link>{" "}
                <span className="text-slate-700" title={a.designation}>{a.designation}</span>
              </div>
              <div className="truncate text-xs text-slate-500">
                {a.detail}
                {a.date ? ` · ${formatDate(a.date)}` : ""}
                {a.agent_nom ? ` · ${a.agent_nom}` : a.service ? ` · ${a.service}` : ""}
              </div>
            </li>
          ))}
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

      <div className="grid shrink-0 grid-cols-2 gap-3 sm:grid-cols-4 large:grid-cols-8">
        <Carte titre="Équipements" valeur={data.total} icone={<Laptop className="text-brand-600" />} accent="border-t-brand-600" sous="hors réformés" lien="/informatique/equipements" />
        <Carte titre="En service" valeur={etat("en_service")} icone={<PackageCheck className="text-emerald-600" />} accent="border-t-emerald-500" lien="/informatique/affectations" />
        <Carte titre="En stock" valeur={etat("en_stock")} icone={<Boxes className="text-ciel-500" />} accent="border-t-ciel-400" sous={`${etat("en_pret")} en prêt`} lien="/informatique/equipements" />
        <Carte titre="En maintenance" valeur={etat("en_maintenance")} icone={<Wrench className="text-amber-600" />} accent="border-t-amber-500" sous={`${data.interventions_ouvertes} intervention(s) ouverte(s)`} lien="/informatique/interventions" />
        <Carte titre="Interventions urgentes" valeur={data.interventions_urgentes} icone={<ShieldAlert className="text-direct-600" />} accent="border-t-direct-600" alerte={data.interventions_urgentes > 0} lien="/informatique/interventions" />
        <Carte titre="Prêts en retard" valeur={data.prets_en_retard} icone={<AlarmClock className="text-direct-600" />} accent="border-t-direct-600" alerte={data.prets_en_retard > 0} lien="/informatique/affectations" />
        <Carte titre="Garanties sous 90 j" valeur={data.garanties_a_echeance.length} icone={<CalendarClock className="text-orange-500" />} accent="border-t-orange-400" />
        <Carte
          titre="Licences"
          valeur={data.licences_a_echeance}
          icone={<CalendarClock className="text-orange-500" />}
          accent="border-t-orange-400"
          sous={data.licences_depassees ? `${data.licences_depassees} en dépassement` : "à renouveler"}
          lien="/informatique/logiciels"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-4 tb:min-h-[17rem] tb:flex-1 tb:grid-rows-[minmax(0,1fr)]">
        <Repartition titre="Par type" lignes={data.par_type} className="max-h-[20rem] tb:max-h-none" />
        <Repartition titre="Par service" lignes={data.par_service} className="max-h-[20rem] tb:max-h-none" />
        <ListeAlertes
          titre="Garanties sous 90 jours"
          vide="Aucune garantie n'arrive à échéance."
          lignes={data.garanties_a_echeance}
          className="max-h-[20rem] tb:max-h-none"
        />
        <ListeAlertes
          titre={`À renouveler (plus de ${data.seuil_renouvellement_ans} ans)`}
          vide="Aucun équipement ne dépasse le seuil."
          lignes={data.a_renouveler}
          className="max-h-[20rem] tb:max-h-none"
        />
      </div>
    </div>
  );
}
