import { useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ImagePlus } from "lucide-react";
import { directionApi, personnelApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { texteOuNull } from "@/components/informatique/communs";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import type { DirigeantIn, DirigeantOut } from "@/types";
import { options, useActualiserRh } from "./communs";
import { useUrlObjet } from "@/components/personne/Portrait";
import { PortraitDirigeant } from "./PhotoAgent";

export type Epoque = DirigeantOut["epoque"];

export const LIBELLES_EPOQUE: Record<Epoque, string> = {
  gabon_television: "Gabon Télévision et Gabon 1ère",
  rtg: "RTG et RTG 1",
};

function versSaisie(d?: DirigeantOut) {
  return {
    nom: d?.nom ?? "",
    fonction: d?.fonction ?? "Directeur général",
    epoque: (d?.epoque ?? "gabon_television") as Epoque,
    periode: d?.periode ?? "",
    annee_debut: d?.annee_debut ? String(d.annee_debut) : "",
    note: d?.note ?? "",
    en_fonction: d?.en_fonction ?? false,
    a_confirmer: d?.a_confirmer ?? false,
    agent_id: d?.agent_id ? String(d.agent_id) : "",
  };
}

/** Ajout ou correction d'une personne de l'historique. Monté seulement quand il est ouvert. */
export function DirigeantForm({ cible, onFermer }: { cible?: DirigeantOut; onFermer: () => void }) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const [s, setS] = useState(() => versSaisie(cible));
  const maj = <K extends keyof typeof s>(cle: K, v: (typeof s)[K]) => setS((x) => ({ ...x, [cle]: v }));
  const [fichier, setFichier] = useState<File | null>(null);
  const [retirer, setRetirer] = useState(false);
  const champFichier = useRef<HTMLInputElement>(null);
  const apercu = useUrlObjet(fichier ?? undefined);
  const agents = useQuery({
    queryKey: ["rh", "agents", "choix"],
    queryFn: () => personnelApi.lister({ page_size: 500 }),
  });
  const annee = Number(s.annee_debut);
  const anneeValide = s.annee_debut === "" || (Number.isInteger(annee) && annee >= 1900 && annee <= 2100);

  const enregistrer = useMutation({
    mutationFn: async () => {
      const payload: DirigeantIn = {
        nom: s.nom.trim(),
        fonction: s.fonction.trim(),
        epoque: s.epoque,
        periode: s.periode.trim(),
        annee_debut: s.annee_debut ? annee : null,
        note: texteOuNull(s.note),
        en_fonction: s.en_fonction,
        a_confirmer: s.a_confirmer,
        agent_id: s.agent_id ? Number(s.agent_id) : null,
      };
      const d = cible ? await directionApi.modifier(cible.id, payload) : await directionApi.creer(payload);
      // La fiche est enregistrée : un portrait refusé ne doit pas la faire ressaisir
      try {
        if (fichier) await directionApi.enregistrerPortrait(d.id, fichier);
        else if (retirer && d.photo) await directionApi.retirerPortrait(d.id);
      } catch (e) {
        return messageErreur(e);
      }
      return null;
    },
    onSuccess: async (refus) => {
      if (refus) toast.erreur(`Enregistré, mais le portrait n'a pas été changé : ${refus}`);
      else toast.succes("Historique mis à jour.");
      await actualiser();
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  const complet = s.nom.trim() && s.fonction.trim() && s.periode.trim() && anneeValide;
  const cadre = "h-28 w-[5.6rem] shrink-0 rounded-[8px] text-xl";

  return (
    <Modal
      ouvert
      titre={cible ? `Modifier ${cible.nom}` : "Ajouter à l'historique"}
      onFermer={onFermer}
      largeur="lg"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button type="button" className="btn-primary" disabled={!complet || enregistrer.isPending} onClick={() => enregistrer.mutate()}>
            Enregistrer
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Champ label="Nom complet" requis>
          <input autoFocus className="input" value={s.nom} onChange={(e) => maj("nom", e.target.value)} maxLength={150} />
        </Champ>
        <Champ label="Fonction" requis>
          <input className="input" value={s.fonction} onChange={(e) => maj("fonction", e.target.value)} maxLength={150} />
        </Champ>
        <Champ label="Période affichée" requis aide="Texte libre : « 2020 – 2023 », « années 2010 »…">
          <input className="input" value={s.periode} onChange={(e) => maj("periode", e.target.value)} maxLength={100} />
        </Champ>
        <Champ
          label="Année de début"
          aide="Sert seulement au classement."
          erreur={anneeValide ? undefined : "Année entre 1900 et 2100."}
        >
          <input type="number" className="input" min={1900} max={2100} value={s.annee_debut} onChange={(e) => maj("annee_debut", e.target.value)} />
        </Champ>
        <Champ label="Époque" requis>
          <select className="input" value={s.epoque} onChange={(e) => maj("epoque", e.target.value as Epoque)}>
            {options(LIBELLES_EPOQUE)}
          </select>
        </Champ>
        <Champ label="Fiche du personnel" aide="Sa photo est reprise s'il n'y a pas de portrait.">
          <select className="input" value={s.agent_id} onChange={(e) => maj("agent_id", e.target.value)}>
            <option value="">Aucune</option>
            {(agents.data?.items ?? []).map((a) => (
              <option key={a.id} value={a.id}>
                {a.nom_complet}
              </option>
            ))}
          </select>
        </Champ>
        <Champ label="Note" className="md:col-span-2">
          <textarea className="input" rows={2} value={s.note} onChange={(e) => maj("note", e.target.value)} maxLength={500} />
        </Champ>
        <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-700 md:col-span-2">
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={s.en_fonction} onChange={(e) => maj("en_fonction", e.target.checked)} />
            En fonction aujourd'hui
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={s.a_confirmer} onChange={(e) => maj("a_confirmer", e.target.checked)} />
            Information à confirmer
          </label>
        </div>
        <div className="flex items-center gap-4 md:col-span-2">
          {apercu ? (
            <img src={apercu} alt="Portrait choisi" className={`object-cover object-top ${cadre}`} />
          ) : cible && !retirer ? (
            <PortraitDirigeant d={cible} className={cadre} />
          ) : (
            <div className={`bg-slate-100 ${cadre}`} />
          )}
          <div className="flex flex-wrap gap-2">
            <input
              ref={champFichier}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="sr-only"
              aria-label="Fichier du portrait"
              onChange={(e) => {
                setFichier(e.target.files?.[0] ?? null);
                setRetirer(false);
                e.target.value = "";
              }}
            />
            <button type="button" className="btn-secondary btn-sm" onClick={() => champFichier.current?.click()}>
              <ImagePlus className="h-4 w-4" /> Choisir un portrait
            </button>
            {(fichier || (cible?.photo && !retirer)) && (
              <button
                type="button"
                className="btn-ghost btn-sm text-red-600"
                onClick={() => {
                  setRetirer(!fichier);
                  setFichier(null);
                }}
              >
                {fichier ? "Annuler ce choix" : "Retirer le portrait"}
              </button>
            )}
          </div>
        </div>
      </div>
    </Modal>
  );
}
