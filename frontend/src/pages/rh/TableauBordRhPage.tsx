import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Plus, ShieldAlert, Users } from "lucide-react";
import { tableauBordRhApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { Barres } from "@/components/Barres";
import { Bandeau, Carte, EnteteRangee } from "@/components/Carte";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import { Panneau, PanneauVide } from "@/components/Panneau";
import { LienAgent } from "@/components/rh/LienAgent";
import { BadgeContrat, BadgeDocument, LIBELLES_STATUT_AGENT, LIBELLES_TYPE_CONTRAT, joursRestants, type StatutAgent } from "@/components/rh/communs";
import { formatDate } from "@/lib/format";
import type { TableauBordRh } from "@/types";

const rien = <CheckCircle2 className="text-emerald-400" />;

/** Vue d'un chef de service : son équipe, sans donnée personnelle. */
function Equipe({ data }: { data: TableauBordRh }) {
  if (data.services.length === 0) {
    return (
      <div>
        <EnTetePage titre="Mon équipe" />
        <div className="card p-6 text-sm text-slate-600">
          Aucun service n'est rattaché à votre compte. Demandez à l'administrateur RH de relier ce compte à votre
          dossier et de vous désigner chef de service.
        </div>
      </div>
    );
  }
  return (
    <div>
      <EnTetePage titre="Mon équipe" sousTitre={`${data.services.join(", ")} · ${data.effectif} agent(s)`} />
      <div className="card overflow-hidden">
        {data.equipe.length === 0 ? (
          <PanneauVide icone={<Users />} texte="Aucun agent dans ce service." />
        ) : (
          <div className="overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Nom</th>
                  <th>Poste</th>
                  <th>Statut</th>
                  <th>Service</th>
                  <th>Téléphone</th>
                </tr>
              </thead>
              <tbody>
                {data.equipe.map((m) => (
                  <tr key={m.id}>
                    <td>{m.nom_complet}</td>
                    <td>{m.poste_nom ?? "—"}</td>
                    <td>{LIBELLES_STATUT_AGENT[m.statut]}</td>
                    <td>{m.service_nom ?? "—"}</td>
                    <td>{m.telephone ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export function TableauBordRhPage() {
  const { peut } = useAuth();
  const { data, isLoading, error } = useQuery({
    queryKey: ["rh", "tableau-bord"],
    queryFn: tableauBordRhApi.lire,
    refetchInterval: 60_000,
  });

  if (isLoading) return <Chargement />;
  if (error || !data) return <MessageErreur message={messageErreur(error)} />;
  if (data.perimetre === "service") return <Equipe data={data} />;

  // Le serveur renvoie des libellés : on retrouve le code pour les nombres et les liens
  const nombre = (s: StatutAgent) => data.par_statut.find((r) => r.libelle === LIBELLES_STATUT_AGENT[s])?.nombre ?? 0;
  // « À préciser » n'est pas une catégorie d'effectif : un simple rappel dans le sous-titre
  const statuts = (Object.keys(LIBELLES_STATUT_AGENT) as StatutAgent[]).filter((s) => s !== "a_preciser");
  const aPreciser = nombre("a_preciser");

  return (
    <div className="flex flex-col gap-4 tb:h-full tb:min-h-0">
      <EnTetePage
        compact
        titre="Ressources humaines"
        sousTitre={
          <>
            {data.effectif} agent(s) en activité.
            {aPreciser > 0 && (
              <>
                {" "}
                <Link to="/rh/personnel?statut=a_preciser" className="text-brand-700 hover:underline">
                  {aPreciser} statut(s) à préciser
                </Link>
              </>
            )}
          </>
        }
        actions={
          peut("rh.gestion") && (
            <Link to="/rh/personnel?nouveau=1" className="btn-primary">
              <Plus className="h-4 w-4" /> Nouvel agent
            </Link>
          )
        }
      />

      <Bandeau className="grid-cols-2 sm:grid-cols-4 lg:grid-cols-[9rem_repeat(4,minmax(0,1fr))]">
        <EnteteRangee titre="Effectifs" icone={<Users />} />
        {statuts.map((s) => (
          <Carte key={s} titre={`${LIBELLES_STATUT_AGENT[s]}s`} valeur={nombre(s)} lien={`/rh/personnel?statut=${s}`} />
        ))}
        <EnteteRangee titre="À traiter" icone={<ShieldAlert />} />
        <Carte titre="Contrats expirés" valeur={data.nb_contrats_expires} alerte={data.nb_contrats_expires > 0} sous="non renouvelés" lien="/rh/contrats?echeance=expire" />
        <Carte titre="Contrats sous 90 jours" valeur={data.nb_contrats_echeance} lien="/rh/contrats?echeance=90" />
        <Carte titre="Documents à échéance" valeur={data.nb_documents_echeance} sous="expirés ou sous 90 jours" lien="/rh/documents" />
        <Carte titre="Retraites sous 12 mois" valeur={data.nb_retraites} />
      </Bandeau>

      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-[17rem_minmax(0,1fr)_minmax(0,1fr)] tb:min-h-[17rem] tb:flex-1 tb:grid-rows-[minmax(0,1fr)]">
        <Panneau titre="Par service" className="max-h-[24rem] tb:max-h-none lg:col-span-2 xl:col-span-1">
          {data.par_service.length === 0 ? (
            <PanneauVide texte="Aucun agent enregistré." />
          ) : (
            <Barres lignes={data.par_service.map((l) => ({ cle: l.libelle, libelle: l.libelle, nombre: l.nombre }))} />
          )}
        </Panneau>

        <Panneau titre="Contrats à traiter" lien="/rh/contrats" className="max-h-[24rem] tb:max-h-none">
          {data.contrats.length === 0 ? (
            <PanneauVide icone={rien} texte="Aucun contrat expiré ni proche de son terme." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {data.contrats.map((c) => (
                <li key={c.id} className="px-4 py-2 text-sm">
                  <div className="flex items-center justify-between gap-3">
                    <LienAgent id={c.agent_id} className="min-w-0 truncate font-medium text-brand-700 hover:underline">
                      {c.agent_nom}
                    </LienAgent>
                    <BadgeContrat etat={c.etat} jours={c.jours_restants} />
                  </div>
                  <div className="truncate text-xs text-slate-500">
                    {LIBELLES_TYPE_CONTRAT[c.type]} · fin le {formatDate(c.date_fin)}
                    {c.service_nom ? ` · ${c.service_nom}` : ""}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Panneau>

        <div className="flex min-h-0 min-w-0 flex-col gap-4">
          <Panneau titre="Documents à échéance" lien="/rh/documents" className="max-h-[18rem] tb:max-h-none tb:flex-1">
            {data.documents.length === 0 ? (
              <PanneauVide icone={rien} texte="Aucun document à renouveler." />
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.documents.map((d) => (
                  <li key={d.id} className="px-4 py-2 text-sm">
                    <div className="flex items-center justify-between gap-3">
                      <LienAgent id={d.agent_id} className="min-w-0 truncate font-medium text-brand-700 hover:underline">
                        {d.agent_nom}
                      </LienAgent>
                      <BadgeDocument etat={d.etat} jours={d.jours_restants} />
                    </div>
                    <div className="truncate text-xs text-slate-500">{d.titre}</div>
                  </li>
                ))}
              </ul>
            )}
          </Panneau>
          <Panneau titre="Départs à la retraite" className="max-h-[18rem] tb:max-h-none tb:flex-1">
            {data.retraites.length === 0 ? (
              <PanneauVide icone={rien} texte="Aucun départ prévu dans les 12 mois." />
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.retraites.map((r) => (
                  <li key={r.id} className="px-4 py-2 text-sm">
                    <div className="flex items-baseline justify-between gap-3">
                      <LienAgent id={r.id} className="min-w-0 truncate font-medium text-brand-700 hover:underline">
                        {r.nom_complet}
                      </LienAgent>
                      <span className="chiffres shrink-0 text-xs font-semibold text-slate-600">{formatDate(r.date_retraite)}</span>
                    </div>
                    <div className="truncate text-xs text-slate-500">
                      {r.service_nom ?? "Sans service"} · {r.jours_restants < 0 ? "âge atteint" : joursRestants(r.jours_restants)}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panneau>
        </div>
      </div>
    </div>
  );
}
