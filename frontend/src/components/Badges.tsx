import type { EtatEquipement, EtatMateriel, Intervention, Mouvement, StatutReservation } from "@/types";
import {
  LIBELLES_ETAT,
  LIBELLES_ETAT_EQUIPEMENT,
  LIBELLES_PRIORITE,
  LIBELLES_STATUT_INTERVENTION,
  LIBELLES_STATUT_RESERVATION,
  libelleRole,
} from "@/lib/format";

// Étiquettes rectangulaires (rayon 3 px), cohérentes avec les angles nets de la charte
const BASE = "inline-flex items-center gap-1 rounded-[3px] px-2 py-0.5 text-xs font-semibold ring-1 ring-inset";

// vert = disponible, orange = en prêt, rouge = retard / hors service, gris = réparation
const STYLES_ETAT: Record<EtatMateriel, string> = {
  disponible: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  en_pret: "bg-orange-50 text-orange-700 ring-orange-600/20",
  en_reparation: "bg-slate-100 text-slate-600 ring-slate-500/20",
  hors_service: "bg-red-50 text-red-700 ring-red-600/20",
};

export function BadgeEtat({ etat }: { etat: EtatMateriel }) {
  return <span className={`${BASE} ${STYLES_ETAT[etat]}`}>{LIBELLES_ETAT[etat]}</span>;
}

export function BadgeMouvement({ mouvement }: { mouvement: Mouvement }) {
  if (mouvement.en_retard) {
    return <span className={`${BASE} bg-red-50 text-red-700 ring-red-600/20`}>En retard</span>;
  }
  if (mouvement.en_cours) {
    return <span className={`${BASE} bg-orange-50 text-orange-700 ring-orange-600/20`}>En cours</span>;
  }
  return <span className={`${BASE} bg-emerald-50 text-emerald-700 ring-emerald-600/20`}>Rendu</span>;
}

const STYLES_ROLE: Record<string, string> = {
  super_admin: "bg-brand-900 text-white ring-brand-900",
  admin_magasin: "bg-brand-600 text-white ring-brand-700",
  admin_informatique: "bg-brand-600 text-white ring-brand-700",
  magasinier: "bg-ciel-100 text-brand-800 ring-ciel-400/50",
  technicien: "bg-ciel-100 text-brand-800 ring-ciel-400/50",
  chef_magasin: "bg-violet-50 text-violet-700 ring-violet-600/20",
  consultation: "bg-slate-100 text-slate-600 ring-slate-500/20",
};

/** Rôle d'un secteur ; `prefixe` précise le secteur quand plusieurs badges se suivent. */
export function BadgeRole({ role, prefixe }: { role: string; prefixe?: string }) {
  return (
    <span className={`${BASE} ${STYLES_ROLE[role] ?? STYLES_ROLE.consultation}`}>
      {prefixe ? `${prefixe} · ` : ""}
      {libelleRole(role)}
    </span>
  );
}

// ---------- Informatique ----------
const STYLES_ETAT_EQUIPEMENT: Record<EtatEquipement, string> = {
  en_service: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  en_stock: "bg-ciel-100 text-brand-800 ring-ciel-400/50",
  en_pret: "bg-orange-50 text-orange-700 ring-orange-600/20",
  en_maintenance: "bg-amber-50 text-amber-800 ring-amber-600/30",
  reforme: "bg-slate-100 text-slate-500 ring-slate-500/20",
};

export function BadgeEtatEquipement({ etat }: { etat: EtatEquipement }) {
  return <span className={`${BASE} ${STYLES_ETAT_EQUIPEMENT[etat]}`}>{LIBELLES_ETAT_EQUIPEMENT[etat]}</span>;
}

const STYLES_STATUT: Record<Intervention["statut"], string> = {
  ouverte: "bg-red-50 text-red-700 ring-red-600/20",
  en_cours: "bg-orange-50 text-orange-700 ring-orange-600/20",
  en_attente_pieces: "bg-amber-50 text-amber-800 ring-amber-600/30",
  terminee: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  annulee: "bg-slate-100 text-slate-500 ring-slate-500/20",
};

export function BadgeStatutIntervention({ statut }: { statut: Intervention["statut"] }) {
  return <span className={`${BASE} ${STYLES_STATUT[statut]}`}>{LIBELLES_STATUT_INTERVENTION[statut]}</span>;
}

export function BadgePriorite({ priorite }: { priorite: Intervention["priorite"] }) {
  const style =
    priorite === "urgente"
      ? "bg-red-600 text-white ring-red-700"
      : priorite === "haute"
        ? "bg-orange-50 text-orange-700 ring-orange-600/20"
        : "bg-slate-100 text-slate-600 ring-slate-500/20";
  return <span className={`${BASE} ${style}`}>{LIBELLES_PRIORITE[priorite]}</span>;
}

export function BadgeActif({ actif }: { actif: boolean }) {
  return actif ? (
    <span className={`${BASE} bg-emerald-50 text-emerald-700 ring-emerald-600/20`}>Actif</span>
  ) : (
    <span className={`${BASE} bg-slate-100 text-slate-500 ring-slate-500/20`}>Inactif</span>
  );
}

// ---------- Réservations ----------
const STYLES_RESERVATION: Record<StatutReservation, string> = {
  confirmee: "bg-brand-50 text-brand-700 ring-brand-600/20",
  honoree: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  annulee: "bg-slate-100 text-slate-500 ring-slate-500/20 line-through",
  non_honoree: "bg-amber-50 text-amber-800 ring-amber-600/30",
};

export function BadgeReservation({ statut }: { statut: StatutReservation }) {
  return <span className={`${BASE} ${STYLES_RESERVATION[statut]}`}>{LIBELLES_STATUT_RESERVATION[statut]}</span>;
}
