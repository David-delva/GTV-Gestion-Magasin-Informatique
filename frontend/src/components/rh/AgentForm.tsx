import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { personnelApi } from "@/api/rh";
import { messageErreur } from "@/api/client";
import { Champ } from "@/components/Champ";
import { texteOuNull } from "@/components/informatique/communs";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";
import { aujourdhui } from "@/lib/format";
import type { AgentRhIn, AgentRhOut } from "@/types";
import { LIBELLES_STATUT_AGENT, options, useActualiserRh, usePostesRh, useServicesRh, type StatutAgent } from "./communs";

function versSaisie(a?: AgentRhOut) {
  return {
    nom_complet: a?.nom_complet ?? "",
    statut: (a?.statut ?? "") as StatutAgent | "",
    matricule: a?.matricule ?? "",
    poste_id: a?.poste_id ? String(a.poste_id) : "",
    service_id: a?.service_id ? String(a.service_id) : "",
    date_naissance: a?.date_naissance ?? "",
    date_embauche: a?.date_embauche ?? "",
    telephone: a?.telephone ?? "",
    email: a?.email ?? "",
    adresse: a?.adresse ?? "",
    numero_cnss: a?.numero_cnss ?? "",
    numero_cnamgs: a?.numero_cnamgs ?? "",
  };
}

interface Props {
  cible?: AgentRhOut;
  onFermer: () => void;
  onEnregistre?: (a: AgentRhOut) => void;
}

/** Identité d'un agent : création ou modification du dossier. Monté seulement quand il est ouvert. */
export function AgentForm({ cible, onFermer, onEnregistre }: Props) {
  const toast = useToast();
  const actualiser = useActualiserRh();
  const services = useServicesRh();
  const postes = usePostesRh();
  const [s, setS] = useState(() => versSaisie(cible));
  const maj = (cle: keyof typeof s, v: string) => setS((x) => ({ ...x, [cle]: v }));
  const emailValide = s.email.trim() === "" || /^[^\s@]+@[^\s@]+$/.test(s.email.trim());

  const enregistrer = useMutation({
    mutationFn: () => {
      const payload: AgentRhIn = {
        nom_complet: s.nom_complet.trim(),
        statut: s.statut as StatutAgent,
        matricule: texteOuNull(s.matricule),
        poste_id: s.poste_id ? Number(s.poste_id) : null,
        service_id: s.service_id ? Number(s.service_id) : null,
        date_naissance: s.date_naissance || null,
        date_embauche: s.date_embauche || null,
        telephone: texteOuNull(s.telephone),
        email: texteOuNull(s.email),
        adresse: texteOuNull(s.adresse),
        numero_cnss: texteOuNull(s.numero_cnss),
        numero_cnamgs: texteOuNull(s.numero_cnamgs),
      };
      return cible ? personnelApi.modifier(cible.id, payload) : personnelApi.creer(payload);
    },
    onSuccess: async (a) => {
      toast.succes("Dossier enregistré.");
      await actualiser();
      onEnregistre?.(a);
      onFermer();
    },
    onError: (e) => toast.erreur(messageErreur(e)),
  });

  // Services et postes retirés : gardés seulement s'ils sont déjà ceux du dossier
  const choix = (liste: { id: number; nom: string; actif: boolean }[] | undefined, courant: string) =>
    (liste ?? [])
      .filter((x) => x.actif || String(x.id) === courant)
      .map((x) => (
        <option key={x.id} value={x.id}>
          {x.nom}
        </option>
      ));

  return (
    <Modal
      ouvert
      titre={cible ? `Modifier ${cible.nom_complet}` : "Nouvel agent"}
      onFermer={onFermer}
      largeur="lg"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onFermer} disabled={enregistrer.isPending}>
            Annuler
          </button>
          <button
            type="button"
            className="btn-primary"
            disabled={!s.nom_complet.trim() || !s.statut || !emailValide || enregistrer.isPending}
            onClick={() => enregistrer.mutate()}
          >
            Enregistrer
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Champ label="Nom complet" requis>
          <input autoFocus className="input" value={s.nom_complet} onChange={(e) => maj("nom_complet", e.target.value)} maxLength={150} />
        </Champ>
        <Champ label="Statut" requis>
          <select className="input" value={s.statut} onChange={(e) => maj("statut", e.target.value)}>
            <option value="">Choisir…</option>
            {options(LIBELLES_STATUT_AGENT)}
          </select>
        </Champ>
        <Champ label="Matricule">
          <input className="input" value={s.matricule} onChange={(e) => maj("matricule", e.target.value)} maxLength={50} />
        </Champ>
        <Champ label="Poste">
          <select className="input" value={s.poste_id} onChange={(e) => maj("poste_id", e.target.value)}>
            <option value="">Non renseigné</option>
            {choix(postes.data, s.poste_id)}
          </select>
        </Champ>
        <Champ label="Service" aide="Services et postes : Administration RH, onglet Réglages.">
          <select className="input" value={s.service_id} onChange={(e) => maj("service_id", e.target.value)}>
            <option value="">Sans service</option>
            {choix(services.data, s.service_id)}
          </select>
        </Champ>
        <Champ label="Date d'embauche">
          <input type="date" className="input" value={s.date_embauche} onChange={(e) => maj("date_embauche", e.target.value)} />
        </Champ>
        <Champ label="Date de naissance" aide="Sert à prévoir les départs à la retraite.">
          <input type="date" className="input" min="1900-01-01" max={aujourdhui()} value={s.date_naissance} onChange={(e) => maj("date_naissance", e.target.value)} />
        </Champ>
        <Champ label="Téléphone">
          <input className="input" value={s.telephone} onChange={(e) => maj("telephone", e.target.value)} maxLength={30} />
        </Champ>
        <Champ label="E-mail" erreur={emailValide ? undefined : "Adresse e-mail invalide."}>
          <input type="email" className="input" value={s.email} onChange={(e) => maj("email", e.target.value)} maxLength={150} />
        </Champ>
        <Champ label="Adresse">
          <input className="input" value={s.adresse} onChange={(e) => maj("adresse", e.target.value)} maxLength={200} />
        </Champ>
        <Champ label="Numéro CNSS">
          <input className="input" value={s.numero_cnss} onChange={(e) => maj("numero_cnss", e.target.value)} maxLength={40} />
        </Champ>
        <Champ label="Numéro CNAMGS">
          <input className="input" value={s.numero_cnamgs} onChange={(e) => maj("numero_cnamgs", e.target.value)} maxLength={40} />
        </Champ>
      </div>
    </Modal>
  );
}
