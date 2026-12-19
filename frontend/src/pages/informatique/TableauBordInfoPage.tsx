import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlarmClock, Boxes, CalendarClock, Laptop, PackageCheck, Plus, ShieldAlert, Wrench } from "lucide-react";
import { statsInfoApi } from "@/api/informatique";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Carte } from "@/components/Carte";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { formatDate } from "@/lib/format";
import type { CompteLibelle, EquipementAlerte } from "@/types";

function Repartition({ titre, lignes }: { titre: string; lignes: CompteLibelle[] }) {
  const max = Math.max(1, ...lignes.map((l) => l.nombre));
  return (
    <div className="card p-5">
      <h2 className="mb-3 font-semibold text-slate-800">{titre}</h2>
      {lignes.length === 0 ? (
        <p className="text-sm text-slate-400">Aucune donnée.</p>
      ) : (
        <ul className="space-y-2">
          {lignes.map((l) => (
            <li key={l.cle} className="text-sm">
              <div className="flex justify-between">
                <span className="text-slate-700">{l.libelle || "Non renseigné"}</span>
                <span className="chiffres font-medium text-slate-900">{l.nombre}</span>
              </div>
              <div className="mt-1 h-1.5 rounded-full bg-slate-100">
                <div className="h-1.5 rounded-full bg-brand-500" style={{ width: `${(l.nombre / max) * 100}%` }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function ListeAlertes({ titre, vide, lignes }: { titre: string; vide: string; lignes: EquipementAlerte[] }) {
  return (
    <div className="card overflow-hidden">
      <h2 className="border-b border-slate-100 px-5 py-3 font-semibold text-slate-800">
        {titre} <span className="text-sm font-normal text-slate-500">({lignes.length})</span>
      </h2>
      {lignes.length === 0 ? (
        <p className="px-5 py-4 text-sm text-slate-400">{vide}</p>
      ) : (
        <ul className="max-h-80 divide-y divide-slate-100 overflow-y-auto">
          {lignes.map((a) => (
            <li key={a.id} className="px-5 py-2 text-sm">
              <Link to={`/informatique/equipements/${a.id}`} className="font-medium text-brand-700 hover:underline">
                {a.identifiant}
              </Link>{" "}
              <span className="text-slate-700">{a.designation}</span>
              <div className="text-xs text-slate-500">
                {a.detail}
                {a.date ? ` · ${formatDate(a.date)}` : ""}
                {a.agent_nom ? ` · ${a.agent_nom}` : a.service ? ` · ${a.service}` : ""}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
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
    <div className="space-y-6">
      <EnTetePage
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

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Carte titre="Équipements" valeur={data.total} icone={<Laptop className="h-6 w-6 text-brand-600" />} accent="border-t-brand-600" sous="hors réformés" lien="/informatique/equipements" />
        <Carte titre="En service" valeur={etat("en_service")} icone={<PackageCheck className="h-6 w-6 text-emerald-600" />} accent="border-t-emerald-500" lien="/informatique/affectations" />
        <Carte titre="En stock" valeur={etat("en_stock")} icone={<Boxes className="h-6 w-6 text-ciel-500" />} accent="border-t-ciel-400" sous={`${etat("en_pret")} en prêt`} lien="/informatique/equipements" />
        <Carte titre="En maintenance" valeur={etat("en_maintenance")} icone={<Wrench className="h-6 w-6 text-amber-600" />} accent="border-t-amber-500" sous={`${data.interventions_ouvertes} intervention(s) ouverte(s)`} lien="/informatique/interventions" />
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Carte titre="Interventions urgentes" valeur={data.interventions_urgentes} icone={<ShieldAlert className="h-6 w-6 text-direct-600" />} accent="border-t-direct-600" alerte={data.interventions_urgentes > 0} lien="/informatique/interventions" />
        <Carte titre="Prêts en retard" valeur={data.prets_en_retard} icone={<AlarmClock className="h-6 w-6 text-direct-600" />} accent="border-t-direct-600" alerte={data.prets_en_retard > 0} lien="/informatique/affectations" />
        <Carte titre="Garanties sous 90 j" valeur={data.garanties_a_echeance.length} icone={<CalendarClock className="h-6 w-6 text-orange-500" />} accent="border-t-orange-400" />
        <Carte
          titre="Licences"
          valeur={data.licences_a_echeance}
          icone={<CalendarClock className="h-6 w-6 text-orange-500" />}
          accent="border-t-orange-400"
          sous={data.licences_depassees ? `${data.licences_depassees} en dépassement` : "à renouveler"}
          lien="/informatique/logiciels"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Repartition titre="Par type" lignes={data.par_type} />
        <Repartition titre="Par service" lignes={data.par_service} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ListeAlertes titre="Garanties qui expirent sous 90 jours" vide="Aucune garantie n'arrive à échéance." lignes={data.garanties_a_echeance} />
        <ListeAlertes
          titre={`À renouveler (plus de ${data.seuil_renouvellement_ans} ans)`}
          vide="Aucun équipement ne dépasse le seuil."
          lignes={data.a_renouveler}
        />
      </div>
    </div>
  );
}
