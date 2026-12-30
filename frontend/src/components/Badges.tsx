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

type Ton = "vert" | "orange" | "rouge" | "ambre" | "bleu" | "gris";

const POINTS: Record<Ton, string> = {
  vert: "bg-emerald-500",
  orange: "bg-orange-500",
  rouge: "bg-direct-500",
  ambre: "bg-amber-500",
  bleu: "bg-brand-500",
  gris: "bg-slate-400",
};

const FONDS: Partial<Record<Ton, string>> = {
  rouge: "bg-direct-50 text-direct-700",
  ambre: "bg-amber-50 text-amber-800",
};

/**
 * Statut : un point de couleur et le libellé. Seuls les statuts à traiter (`signale`) reçoivent un
 * fond teinté, pour qu'une liste pleine de « Disponible » ne crie pas autant qu'un retard.
 */
export function Statut({
  ton,
  signale = false,
  className = "",
  children,
}: {
  ton: Ton;
  signale?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-[3px] px-2 py-0.5 text-xs ${
        signale ? `font-semibold ${FONDS[ton] ?? ""}` : "font-medium text-slate-600"
      } ${className}`}
    >
      <span aria-hidden className={`h-1.5 w-1.5 shrink-0 rounded-full ${POINTS[ton]}`} />
      {children}
    </span>
  );
}

const STYLES_ETAT: Record<EtatMateriel, { ton: Ton; signale?: boolean }> = {
  disponible: { ton: "vert" },
  en_pret: { ton: "orange" },
  en_reparation: { ton: "gris" },
  hors_service: { ton: "rouge", signale: true },
};

export function BadgeEtat({ etat }: { etat: EtatMateriel }) {
  return <Statut {...STYLES_ETAT[etat]}>{LIBELLES_ETAT[etat]}</Statut>;
}

export function BadgeMouvement({ mouvement }: { mouvement: Mouvement }) {
  if (mouvement.en_retard) {
    return (
      <Statut ton="rouge" signale>
        En retard
      </Statut>
    );
  }
  return mouvement.en_cours ? <Statut ton="orange">En cours</Statut> : <Statut ton="vert">Rendu</Statut>;
}

const STYLES_ROLE: Record<string, string> = {
  super_admin: "bg-brand-900 text-white ring-brand-900",
  admin_magasin: "bg-brand-600 text-white ring-brand-700",
  admin_informatique: "bg-brand-600 text-white ring-brand-700",
  admin_rh: "bg-brand-600 text-white ring-brand-700",
  gestionnaire_rh: "bg-ciel-100 text-brand-800 ring-ciel-400/50",
  chef_service: "bg-violet-50 text-violet-700 ring-violet-600/20",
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
const STYLES_ETAT_EQUIPEMENT: Record<EtatEquipement, { ton: Ton; signale?: boolean }> = {
  en_service: { ton: "vert" },
  en_stock: { ton: "bleu" },
  en_pret: { ton: "orange" },
  en_maintenance: { ton: "ambre", signale: true },
  reforme: { ton: "gris" },
};

export function BadgeEtatEquipement({ etat }: { etat: EtatEquipement }) {
  return <Statut {...STYLES_ETAT_EQUIPEMENT[etat]}>{LIBELLES_ETAT_EQUIPEMENT[etat]}</Statut>;
}

const STYLES_STATUT: Record<Intervention["statut"], { ton: Ton; signale?: boolean }> = {
  ouverte: { ton: "rouge", signale: true },
  en_cours: { ton: "orange" },
  en_attente_pieces: { ton: "ambre", signale: true },
  terminee: { ton: "vert" },
  annulee: { ton: "gris" },
};

export function BadgeStatutIntervention({ statut }: { statut: Intervention["statut"] }) {
  return <Statut {...STYLES_STATUT[statut]}>{LIBELLES_STATUT_INTERVENTION[statut]}</Statut>;
}

const STYLES_PRIORITE: Record<Intervention["priorite"], { ton: Ton; signale?: boolean }> = {
  urgente: { ton: "rouge", signale: true },
  haute: { ton: "orange" },
  normale: { ton: "gris" },
  basse: { ton: "gris" },
};

export function BadgePriorite({ priorite }: { priorite: Intervention["priorite"] }) {
  return <Statut {...STYLES_PRIORITE[priorite]}>{LIBELLES_PRIORITE[priorite]}</Statut>;
}

export function BadgeActif({ actif }: { actif: boolean }) {
  return actif ? <Statut ton="vert">Actif</Statut> : <Statut ton="gris">Inactif</Statut>;
}

// ---------- Réservations ----------
const STYLES_RESERVATION: Record<StatutReservation, { ton: Ton; signale?: boolean; className?: string }> = {
  confirmee: { ton: "bleu" },
  honoree: { ton: "vert" },
  annulee: { ton: "gris", className: "line-through" },
  non_honoree: { ton: "ambre", signale: true },
};

export function BadgeReservation({ statut }: { statut: StatutReservation }) {
  return <Statut {...STYLES_RESERVATION[statut]}>{LIBELLES_STATUT_RESERVATION[statut]}</Statut>;
}
