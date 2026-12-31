import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AppWindow,
  ArrowLeftRight,
  CalendarClock,
  CalendarRange,
  ClipboardList,
  CornerDownLeft,
  History,
  KeyRound,
  Loader2,
  LogOut,
  Monitor,
  Package,
  PackagePlus,
  Search,
  UserRound,
  Users,
  Wrench,
} from "lucide-react";
import { rechercheApi } from "@/api/endpoints";
import { useAuth } from "@/auth/AuthContext";
import { useDebounce } from "@/lib/useDebounce";
import type { ElementRecherche, Permission } from "@/types";

const CLE_RECENTES = "gtvgestion.recherches-recentes";
const MAX_RECENTES = 6;

const ICONES: Record<string, typeof Package> = {
  materiel: Package,
  emprunteur: Users,
  mouvement: ArrowLeftRight,
  reservation: CalendarClock,
  equipement: Monitor,
  agent: UserRound,
  intervention: Wrench,
  logiciel: AppWindow,
  compte: KeyRound,
};

/** Adresse de l'écran qui montre un résultat de recherche. */
export function routeResultat(r: ElementRecherche): string {
  const q = encodeURIComponent(r.titre.split(" · ")[0]);
  switch (r.type) {
    case "materiel":
      return `/magasin/materiels/${r.id}`;
    case "emprunteur":
      return `/magasin/emprunteurs?q=${encodeURIComponent(r.titre)}`;
    case "mouvement":
      return `/magasin/mouvements?bon=${r.id}`;
    case "reservation":
      return `/magasin/reservations?ouvrir=${r.id}`;
    case "equipement":
      return `/informatique/equipements/${r.id}`;
    case "agent":
      return `/informatique/agents?q=${encodeURIComponent(r.titre)}`;
    case "intervention":
      return `/informatique/interventions/${r.id}`;
    case "logiciel":
      return `/informatique/logiciels?q=${q}`;
    case "compte":
      return `/admin/comptes?q=${encodeURIComponent(r.sous_titre ?? r.titre)}`;
    default:
      return "/";
  }
}

interface Commande {
  id: string;
  libelle: string;
  mots: string;
  to: string;
  icone: typeof Package;
  permission: Permission;
}

const COMMANDES: Commande[] = [
  { id: "sortie", libelle: "Nouvelle sortie de matériel", mots: "sortie prêt emprunt", to: "/magasin/mouvements/sortie", icone: LogOut, permission: "magasin.mouvements" },
  { id: "reservation", libelle: "Nouvelle réservation", mots: "réserver réservation tournage", to: "/magasin/reservations?nouvelle=1", icone: CalendarClock, permission: "magasin.reservations" },
  { id: "planning", libelle: "Planning du matériel", mots: "planning calendrier disponibilité", to: "/magasin/planning", icone: CalendarRange, permission: "magasin.lecture" },
  { id: "ajout-materiel", libelle: "Ajouter du matériel", mots: "ajouter nouveau matériel article", to: "/magasin/materiels/nouveau", icone: PackagePlus, permission: "magasin.gestion" },
  { id: "retards", libelle: "Prêts en retard", mots: "retard retour", to: "/magasin/mouvements?statut=en_retard", icone: History, permission: "magasin.lecture" },
  { id: "inventaire", libelle: "Inventaire du Magasin", mots: "inventaire pointage", to: "/magasin/inventaires", icone: ClipboardList, permission: "magasin.lecture" },
  { id: "ajout-equipement", libelle: "Ajouter un équipement", mots: "ajouter équipement ordinateur parc", to: "/informatique/equipements/nouveau", icone: Monitor, permission: "informatique.gestion" },
  { id: "interventions", libelle: "Demandes d'intervention", mots: "maintenance panne intervention", to: "/informatique/interventions", icone: Wrench, permission: "informatique.lecture" },
  { id: "comptes", libelle: "Comptes utilisateurs", mots: "comptes utilisateurs rôles", to: "/admin/comptes", icone: KeyRound, permission: "admin.comptes" },
];

function normaliser(t: string): string {
  return t
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function lireRecentes(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(CLE_RECENTES) ?? "[]");
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string").slice(0, MAX_RECENTES) : [];
  } catch {
    return [];
  }
}

function noterRecente(q: string) {
  const t = q.trim();
  if (t.length < 2) return;
  const liste = [t, ...lireRecentes().filter((x) => x.toLowerCase() !== t.toLowerCase())].slice(0, MAX_RECENTES);
  localStorage.setItem(CLE_RECENTES, JSON.stringify(liste));
}

/** Recherches récentes liées au poste, pas au compte : à effacer à la déconnexion (poste partagé). */
export function viderRecherchesRecentes(): void {
  localStorage.removeItem(CLE_RECENTES);
}

interface Option {
  cle: string;
  groupe: string;
  libelle: ReactNode;
  detail?: string | null;
  badge?: string | null;
  icone: typeof Package;
  action: () => void;
}

/** Ouvre la palette sur Ctrl+K (ou ⌘K) depuis n'importe quel écran. */
export function useRaccourciPalette(ouvrir: () => void) {
  useEffect(() => {
    const surTouche = (e: globalThis.KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") {
        e.preventDefault();
        ouvrir();
      }
    };
    window.addEventListener("keydown", surTouche);
    return () => window.removeEventListener("keydown", surTouche);
  }, [ouvrir]);
}

export function BoutonRecherche({ onClick }: { onClick: () => void }) {
  return (
    <button type="button" className="bouton-recherche" onClick={onClick} aria-label="Rechercher (Ctrl+K)">
      <Search className="h-4 w-4" />
      <span className="hidden md:inline">Rechercher…</span>
      <kbd className="touche hidden md:inline-flex">Ctrl K</kbd>
    </button>
  );
}

/** Recherche globale et commandes rapides (Ctrl+K). Une douchette qui scanne ici ouvre directement la fiche. */
export function PaletteCommande({ ouvert, onFermer }: { ouvert: boolean; onFermer: () => void }) {
  const { peut } = useAuth();
  const navigate = useNavigate();
  const champ = useRef<HTMLInputElement>(null);
  const liste = useRef<HTMLDivElement>(null);
  const [saisie, setSaisie] = useState("");
  const [actif, setActif] = useState(0);
  const [recentes, setRecentes] = useState<string[]>([]);
  const q = useDebounce(saisie.trim(), 200);

  useEffect(() => {
    if (!ouvert) return;
    setSaisie("");
    setActif(0);
    setRecentes(lireRecentes());
    window.setTimeout(() => champ.current?.focus(), 0);
  }, [ouvert]);

  const { data, isFetching } = useQuery({
    queryKey: ["recherche", q],
    queryFn: ({ signal }) => rechercheApi.chercher(q, signal),
    enabled: ouvert && (q.length >= 2 || /^\d+$/.test(q)),
    staleTime: 15_000,
  });

  const aller = useCallback(
    (to: string, texte?: string) => {
      if (texte) noterRecente(texte);
      onFermer();
      navigate(to);
    },
    [navigate, onFermer],
  );

  const options: Option[] = useMemo(() => {
    const commandes = COMMANDES.filter((c) => peut(c.permission));
    const t = normaliser(saisie.trim());
    const sorties: Option[] = [];
    if (!t) {
      for (const r of recentes) {
        sorties.push({ cle: `recente-${r}`, groupe: "Recherches récentes", libelle: r, icone: History, action: () => setSaisie(r) });
      }
      for (const c of commandes) {
        sorties.push({ cle: c.id, groupe: "Actions rapides", libelle: c.libelle, icone: c.icone, action: () => aller(c.to) });
      }
      return sorties;
    }
    for (const c of commandes) {
      if (normaliser(`${c.libelle} ${c.mots}`).includes(t)) {
        sorties.push({ cle: c.id, groupe: "Actions rapides", libelle: c.libelle, icone: c.icone, action: () => aller(c.to) });
      }
    }
    if (data && data.q === saisie.trim()) {
      for (const g of data.groupes) {
        for (const r of g.items) {
          sorties.push({
            cle: `${r.type}-${r.id}`,
            groupe: g.libelle,
            libelle: r.titre,
            detail: r.sous_titre,
            badge: r.badge,
            icone: ICONES[r.type] ?? Search,
            action: () => aller(routeResultat(r), saisie),
          });
        }
      }
    }
    return sorties;
  }, [saisie, recentes, data, peut, aller]);

  useEffect(() => setActif(0), [saisie, data]);
  useEffect(() => {
    liste.current?.querySelector<HTMLElement>(`[data-indice="${actif}"]`)?.scrollIntoView?.({ block: "nearest" });
  }, [actif]);

  const surTouche = async (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActif((i) => (options.length ? (i + 1) % options.length : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActif((i) => (options.length ? (i - 1 + options.length) % options.length : 0));
    } else if (e.key === "Escape") {
      e.preventDefault();
      onFermer();
    } else if (e.key === "Enter") {
      e.preventDefault();
      const texte = saisie.trim();
      let resultat = data && data.q === texte ? data : null;
      // Douchette : le code arrive d'un coup suivi d'Entrée, avant la fin de l'attente de saisie
      if (!resultat && (texte.length >= 2 || /^\d+$/.test(texte))) {
        try {
          resultat = await rechercheApi.chercher(texte);
        } catch {
          return;
        }
      }
      // Code-barres ou référence exacte : ouverture directe de la fiche
      if (actif === 0 && resultat?.exact) return aller(routeResultat(resultat.exact), texte);
      options[actif]?.action();
    }
  };

  if (!ouvert) return null;
  const vide = saisie.trim().length > 0 && !isFetching && options.length === 0 && (q.length >= 2 || /^\d+$/.test(q));
  let groupeCourant = "";

  return (
    <div className="fixed inset-0 z-[60] flex items-start justify-center bg-brand-950/50 px-3 pt-[12vh]" onMouseDown={onFermer}>
      <div className="palette" role="dialog" aria-modal="true" aria-label="Recherche globale" onMouseDown={(e) => e.stopPropagation()}>
        <div className="relative border-b border-slate-200">
          <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
          <input
            ref={champ}
            className="palette-saisie"
            value={saisie}
            onChange={(e) => setSaisie(e.target.value)}
            onKeyDown={surTouche}
            placeholder="Rechercher un matériel, un bon, un agent… ou scanner un code-barre"
            role="combobox"
            aria-expanded="true"
            aria-controls="palette-resultats"
            aria-activedescendant={options[actif] ? `palette-${options[actif].cle}` : undefined}
            autoComplete="off"
            spellCheck={false}
          />
          <span className="absolute right-4 top-1/2 -translate-y-1/2">
            {isFetching ? <Loader2 className="h-4 w-4 animate-spin text-slate-400" /> : <kbd className="touche">Échap</kbd>}
          </span>
        </div>
        <div ref={liste} id="palette-resultats" role="listbox" className="flex-1 overflow-y-auto pb-2">
          {data?.exact && data.q === saisie.trim() && (
            <div className="mx-2 mt-2 rounded px-3 py-2 text-xs text-brand-800" style={{ background: "rgb(var(--couleur-primaire-doux))" }}>
              Code exact : <b>{data.exact.titre}</b>. Appuyez sur Entrée pour ouvrir la fiche.
            </div>
          )}
          {options.map((o, n) => {
            const entete = o.groupe !== groupeCourant ? o.groupe : null;
            groupeCourant = o.groupe;
            const Icone = o.icone;
            return (
              <div key={o.cle}>
                {entete && <div className="palette-groupe">{entete}</div>}
                <div
                  id={`palette-${o.cle}`}
                  role="option"
                  aria-selected={n === actif}
                  data-indice={n}
                  className="palette-option"
                  onMouseMove={() => n !== actif && setActif(n)}
                  onClick={o.action}
                >
                  <span className="palette-option-icone">
                    <Icone className="h-4 w-4" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate">{o.libelle}</span>
                    {o.detail && <span className="block truncate text-xs text-slate-500">{o.detail}</span>}
                  </span>
                  {o.badge && <span className="shrink-0 rounded-[3px] bg-slate-100 px-1.5 py-0.5 text-[0.7rem] font-semibold text-slate-600">{o.badge}</span>}
                  {n === actif && <CornerDownLeft className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />}
                </div>
              </div>
            );
          })}
          {vide && <p className="px-4 py-8 text-center text-sm text-slate-500">Aucun résultat pour « {saisie.trim()} ».</p>}
          {!saisie.trim() && options.length === 0 && (
            <p className="px-4 py-8 text-center text-sm text-slate-500">Tapez au moins 2 caractères.</p>
          )}
        </div>
        <div className="flex items-center gap-4 border-t border-slate-200 px-4 py-2 text-[0.72rem] text-slate-500">
          <span>
            <kbd className="touche">↑</kbd> <kbd className="touche">↓</kbd> naviguer
          </span>
          <span>
            <kbd className="touche">Entrée</kbd> ouvrir
          </span>
          <span>
            <kbd className="touche">Échap</kbd> fermer
          </span>
        </div>
      </div>
    </div>
  );
}
