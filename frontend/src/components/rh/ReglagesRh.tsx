import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { personnelApi, referentielsRhApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { BadgeActif } from "@/components/Badges";
import { Champ } from "@/components/Champ";
import { Chargement } from "@/components/Feedback";
import { Modal } from "@/components/Modal";
import { Panneau, PanneauVide } from "@/components/Panneau";
import { SelectRecherche } from "@/components/SelectRecherche";
import { useToast } from "@/components/Toast";
import type { PosteOut, ServiceOut } from "@/types";
import { useActualiserRh, usePostesRh, useServicesRh } from "./communs";

/** Création ou modification d'un service ou d'un poste (même formulaire, chef en plus pour un service). */
function ReferenceForm({ type, cible, onFermer }: { type: "service" | "poste"; cible?: ServiceOut | PosteOut; onFermer: () => void }) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const service = type === "service";
  const [nom, setNom] = useState(cible?.nom ?? "");
  const [actif, setActif] = useState(cible?.actif ?? true);
  const [chef, setChef] = useState<number | null>(service ? ((cible as ServiceOut | undefined)?.chef_agent_id ?? null) : null);
  const agents = useQuery({
    queryKey: ["rh", "personnel", "choix"],
    queryFn: () => personnelApi.lister({ actif: true, page_size: 500 }),
    enabled: service,
  });

  const enregistrer = useMutation({
    mutationFn: (): Promise<unknown> => {
      const commun = { nom: nom.trim(), actif };
      if (service) {
        const data = { ...commun, chef_agent_id: chef };
        return cible ? referentielsRhApi.modifierService(cible.id, data) : referentielsRhApi.creerService(data);
      }
      return cible ? referentielsRhApi.modifierPoste(cible.id, commun) : referentielsRhApi.creerPoste(commun);
    },
    onSuccess: async () => {
      toast.succes(service ? "Service enregistré." : "Poste enregistré.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  return (
    <Modal
      ouvert
      titre={cible ? `Modifier ${cible.nom}` : service ? "Nouveau service" : "Nouveau poste"}
      onFermer={onFermer}
      largeur="sm"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={!nom.trim() || enregistrer.isPending} onClick={() => enregistrer.mutate()}>
            Enregistrer
          </button>
        </>
      }
    >
      <div className={`space-y-4 ${service ? "min-h-[20rem]" : ""}`}>
        <Champ label="Nom" requis>
          <input autoFocus className="input" value={nom} onChange={(e) => setNom(e.target.value)} maxLength={100} />
        </Champ>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={actif} onChange={(e) => setActif(e.target.checked)} />
          Proposé dans les nouveaux dossiers
        </label>
        {service && (
          <Champ label="Chef de service" aide="Effacez le champ s'il n'y en a pas.">
            <SelectRecherche
              options={(agents.data?.items ?? []).map((a) => ({
                valeur: a.id,
                libelle: a.nom_complet,
                detail: [a.matricule, a.poste_nom].filter(Boolean).join(" · "),
              }))}
              valeur={chef}
              onChange={setChef}
              placeholder="Aucun"
            />
          </Champ>
        )}
      </div>
    </Modal>
  );
}

function AgeRetraite() {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const { data } = useQuery({ queryKey: ["rh", "reglages"], queryFn: referentielsRhApi.reglages });
  const [saisie, setSaisie] = useState<string | null>(null);
  const valeur = saisie ?? String(data?.age_retraite ?? "");
  const nombre = Number(valeur);
  const valide = Number.isInteger(nombre) && nombre >= 40 && nombre <= 80;
  const enregistrer = useMutation({
    mutationFn: () => referentielsRhApi.modifierReglages({ age_retraite: nombre }),
    onSuccess: async () => {
      toast.succes("Âge de la retraite enregistré.");
      await actualiser();
      setSaisie(null);
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });
  return (
    <section className="card flex flex-wrap items-end gap-3 p-4">
      <Champ label="Âge de départ à la retraite" erreur={data && !valide ? "Entre 40 et 80 ans." : undefined}>
        <input type="number" min={40} max={80} className="input w-32" value={valeur} onChange={(e) => setSaisie(e.target.value)} />
      </Champ>
      <button type="button" className="btn-primary" disabled={!valide || nombre === data?.age_retraite || enregistrer.isPending} onClick={() => enregistrer.mutate()}>
        Enregistrer
      </button>
      <p className="min-w-[14rem] flex-1 text-xs text-slate-500">Sert à prévoir les départs sur le tableau de bord. À vérifier avec le règlement de GTV.</p>
    </section>
  );
}

export function ReglagesRhPanneau() {
  const services = useServicesRh();
  const postes = usePostesRh();
  const [formulaire, setFormulaire] = useState<{ type: "service" | "poste"; cible?: ServiceOut | PosteOut } | null>(null);

  const ajouter = (type: "service" | "poste") => (
    <button type="button" className="btn-secondary btn-sm" onClick={() => setFormulaire({ type })}>
      <Plus className="h-3.5 w-3.5" /> Ajouter
    </button>
  );
  const modifier = (type: "service" | "poste", cible: ServiceOut | PosteOut) => (
    <button type="button" className="btn-ghost btn-sm" title="Modifier" aria-label={`Modifier ${cible.nom}`} onClick={() => setFormulaire({ type, cible })}>
      <Pencil className="h-4 w-4" />
    </button>
  );

  return (
    <div className="space-y-4">
      <AgeRetraite />
      <div className="grid gap-4 xl:grid-cols-[3fr_2fr]">
        <Panneau titre="Services" compteur={services.data?.length} actions={ajouter("service")} className="max-h-[32rem]">
          {!services.data ? (
            <Chargement />
          ) : services.data.length === 0 ? (
            <PanneauVide texte="Aucun service. Ajoutez ceux de la chaîne." />
          ) : (
            <table className="table-base">
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Chef</th>
                  <th>Agents</th>
                  <th>État</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {services.data.map((s) => (
                  <tr key={s.id}>
                    <td>{s.nom}</td>
                    <td>{s.chef_nom ?? "—"}</td>
                    <td>{s.nb_agents}</td>
                    <td>
                      <BadgeActif actif={s.actif} />
                    </td>
                    <td className="text-right">{modifier("service", s)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panneau>
        <Panneau titre="Postes" compteur={postes.data?.length} actions={ajouter("poste")} className="max-h-[32rem]">
          {!postes.data ? (
            <Chargement />
          ) : postes.data.length === 0 ? (
            <PanneauVide texte="Aucun poste." />
          ) : (
            <table className="table-base">
              <thead>
                <tr>
                  <th>Poste</th>
                  <th>Agents</th>
                  <th>État</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {postes.data.map((p) => (
                  <tr key={p.id}>
                    <td>{p.nom}</td>
                    <td>{p.nb_agents}</td>
                    <td>
                      <BadgeActif actif={p.actif} />
                    </td>
                    <td className="text-right">{modifier("poste", p)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panneau>
      </div>
      {formulaire && <ReferenceForm type={formulaire.type} cible={formulaire.cible} onFermer={() => setFormulaire(null)} />}
    </div>
  );
}
