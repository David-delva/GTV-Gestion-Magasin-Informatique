import { Suspense, useCallback, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  AppWindow,
  ArrowLeftRight,
  BarChart3,
  CalendarClock,
  CalendarRange,
  ChevronDown,
  ClipboardCheck,
  DatabaseBackup,
  FileSignature,
  FolderOpen,
  Gauge,
  History,
  Info,
  KeyRound,
  Landmark,
  LayoutDashboard,
  LogOut,
  Menu,
  Monitor,
  Package,
  ScrollText,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  UserRound,
  Users,
  Wrench,
  X,
} from "lucide-react";
import type { ReactNode } from "react";
import { useAuth } from "@/auth/AuthContext";
import { BoutonRecherche, PaletteCommande, useRaccourciPalette } from "@/components/PaletteCommande";
import { AlerteRetards, useRetards } from "@/components/AlerteRetards";
import { CentreNotifications } from "@/components/CentreNotifications";
import { BadgeRole } from "@/components/Badges";
import { ErreurEcran } from "@/components/ErreurEcran";
import { Chargement } from "@/components/Feedback";
import { FicheSelonAdresse } from "@/components/rh/LienAgent";
import { CartoucheLogo } from "@/components/LogoGTV";
import { FUSEAU } from "@/lib/format";
import type { Permission } from "@/types";

interface Lien {
  to: string;
  libelle: string;
  icone: ReactNode;
  permission: Permission;
  /** Lien exact (sans activer les sous-pages) */
  fin?: boolean;
  /** Pastille rouge : nombre de prêts en retard */
  retards?: boolean;
}

interface Section {
  titre: string;
  /** Début des adresses de la section : elle est dépliée quand l'écran affiché en fait partie */
  racine: string;
  liens: Lien[];
}

const i = (Icone: typeof Package) => <Icone className="h-5 w-5" />;

const SECTIONS: Section[] = [
  {
    titre: "Supervision",
    racine: "/admin",
    liens: [{ to: "/admin", libelle: "Tableau de bord général", icone: i(Gauge), permission: "admin.tableau_bord", fin: true }],
  },
  {
    titre: "Magasin",
    racine: "/magasin",
    liens: [
      { to: "/magasin", libelle: "Tableau de bord", icone: i(LayoutDashboard), permission: "magasin.lecture", fin: true },
      { to: "/magasin/materiels", libelle: "Matériel", icone: i(Package), permission: "magasin.lecture" },
      { to: "/magasin/mouvements", libelle: "Mouvements", icone: i(ArrowLeftRight), permission: "magasin.lecture", retards: true },
      { to: "/magasin/reservations", libelle: "Réservations", icone: i(CalendarClock), permission: "magasin.lecture" },
      { to: "/magasin/planning", libelle: "Planning", icone: i(CalendarRange), permission: "magasin.lecture" },
      { to: "/magasin/inventaires", libelle: "Inventaire", icone: i(ClipboardCheck), permission: "magasin.lecture" },
      { to: "/magasin/emprunteurs", libelle: "Emprunteurs", icone: i(Users), permission: "magasin.lecture" },
      { to: "/magasin/rapports", libelle: "Rapports", icone: i(BarChart3), permission: "magasin.lecture" },
      { to: "/magasin/journal", libelle: "Journal du Magasin", icone: i(History), permission: "magasin.administration" },
    ],
  },
  {
    titre: "Informatique",
    racine: "/informatique",
    liens: [
      { to: "/informatique", libelle: "Tableau de bord", icone: i(LayoutDashboard), permission: "informatique.lecture", fin: true },
      { to: "/informatique/equipements", libelle: "Parc", icone: i(Monitor), permission: "informatique.lecture" },
      { to: "/informatique/affectations", libelle: "Affectations", icone: i(ArrowLeftRight), permission: "informatique.lecture" },
      { to: "/informatique/interventions", libelle: "Maintenance", icone: i(Wrench), permission: "informatique.lecture" },
      { to: "/informatique/logiciels", libelle: "Logiciels", icone: i(AppWindow), permission: "informatique.lecture" },
      { to: "/informatique/agents", libelle: "Agents", icone: i(UserRound), permission: "informatique.lecture" },
      { to: "/informatique/inventaires", libelle: "Inventaire", icone: i(ClipboardCheck), permission: "informatique.lecture" },
      { to: "/informatique/rapports", libelle: "Rapports", icone: i(BarChart3), permission: "informatique.lecture" },
      { to: "/informatique/journal", libelle: "Journal Informatique", icone: i(History), permission: "informatique.administration" },
    ],
  },
  {
    titre: "Ressources humaines",
    racine: "/rh",
    liens: [
      { to: "/rh", libelle: "Tableau de bord", icone: i(LayoutDashboard), permission: "rh.planning", fin: true },
      { to: "/rh/personnel", libelle: "Personnel", icone: i(Users), permission: "rh.lecture" },
      { to: "/rh/contrats", libelle: "Contrats", icone: i(FileSignature), permission: "rh.lecture" },
      { to: "/rh/documents", libelle: "Documents", icone: i(FolderOpen), permission: "rh.lecture" },
      { to: "/rh/historique", libelle: "Historique", icone: i(Landmark), permission: "rh.lecture" },
      { to: "/rh/administration", libelle: "Administration RH", icone: i(SlidersHorizontal), permission: "rh.administration" },
    ],
  },
  {
    titre: "Administration",
    racine: "/admin",
    liens: [
      { to: "/admin/comptes", libelle: "Comptes", icone: i(KeyRound), permission: "admin.comptes" },
      { to: "/admin/roles", libelle: "Rôles et droits", icone: i(ShieldCheck), permission: "admin.comptes" },
      { to: "/admin/journaux", libelle: "Journaux", icone: i(ScrollText), permission: "admin.journaux" },
      { to: "/admin/sauvegardes", libelle: "Sauvegardes", icone: i(DatabaseBackup), permission: "admin.creer_sauvegarde" },
      { to: "/admin/parametres", libelle: "Paramètres", icone: i(Settings), permission: "admin.parametres" },
    ],
  },
];

function LienMenu({ lien, nbRetards }: { lien: Lien; nbRetards: number }) {
  return (
    <NavLink
      to={lien.to}
      end={lien.fin}
      className={({ isActive }) =>
        `relative flex items-center gap-3 py-[0.4rem] pl-5 pr-4 text-[14.5px] font-medium transition-colors ${
          isActive
            ? "coupe-biais bg-[rgb(var(--menu-actif-fond))] text-white"
            : "text-[rgb(var(--menu-texte))] hover:bg-white/5 hover:text-white"
        }`
      }
    >
      {lien.icone}
      <span className="flex-1">{lien.libelle}</span>
      {lien.retards && nbRetards > 0 && (
        <span
          className="chiffres min-w-[1.5rem] rounded-[3px] bg-direct-500 px-1.5 py-0.5 text-center text-xs font-bold leading-none text-white"
          title={`${nbRetards} prêt(s) en retard`}
        >
          {nbRetards}
        </span>
      )}
    </NavLink>
  );
}

const FORMAT_JOUR = new Intl.DateTimeFormat("fr-FR", { timeZone: FUSEAU, weekday: "short", day: "numeric", month: "short" });
const FORMAT_HEURE = new Intl.DateTimeFormat("fr-FR", { timeZone: FUSEAU, hour: "2-digit", minute: "2-digit" });

/** Horloge de régie : date et heure de Libreville. */
function Horloge() {
  const [maintenant, setMaintenant] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setMaintenant(new Date()), 15_000);
    return () => window.clearInterval(id);
  }, []);
  return (
    <div className="chiffres flex items-baseline gap-2 text-slate-500" title="Heure de Libreville">
      <span className="hidden text-sm uppercase tracking-wide sm:inline">{FORMAT_JOUR.format(maintenant)}</span>
      <span className="text-xl font-semibold text-brand-900">{FORMAT_HEURE.format(maintenant)}</span>
    </div>
  );
}

export function AppLayout() {
  const { user, logout, peut, acces } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { data: retards } = useRetards();
  // Sous 1024 px, le menu devient un tiroir : fermé par défaut, refermé à chaque changement d'écran
  const [menuOuvert, setMenuOuvert] = useState(false);
  const [paletteOuverte, setPaletteOuverte] = useState(false);
  const ouvrirPalette = useCallback(() => {
    if (!user?.doit_changer_mdp) setPaletteOuverte(true);
  }, [user?.doit_changer_mdp]);
  useRaccourciPalette(ouvrirPalette);
  useEffect(() => setMenuOuvert(false), [location.pathname, location.search]);
  // Sections dépliées ou repliées à la main ; oubliées quand on change de secteur
  const [deplie, setDeplie] = useState<Record<string, boolean>>({});
  const racine = `/${location.pathname.split("/")[1] ?? ""}`;
  useEffect(() => setDeplie({}), [racine]);
  useEffect(() => {
    if (!menuOuvert) return;
    const surTouche = (e: KeyboardEvent) => e.key === "Escape" && setMenuOuvert(false);
    window.addEventListener("keydown", surTouche);
    return () => window.removeEventListener("keydown", surTouche);
  }, [menuOuvert]);
  if (!user) return null;

  const sections = SECTIONS.map((s) => ({ ...s, liens: s.liens.filter((l) => peut(l.permission)) })).filter(
    (s) => s.liens.length > 0,
  );
  const nbRetards = retards?.length ?? 0;
  const motDePasseProvisoire = user.doit_changer_mdp;

  const deconnexion = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="flex h-full">
      {menuOuvert && (
        <div
          className="fixed inset-0 z-40 bg-brand-950/50 lg:hidden"
          aria-hidden
          onClick={() => setMenuOuvert(false)}
        />
      )}
      <aside
        id="menu-principal"
        className={`fixed inset-y-0 left-0 z-50 flex w-[var(--menu-largeur)] shrink-0 flex-col bg-[rgb(var(--menu-fond))] shadow-2xl transition-[transform,visibility] duration-200 ease-out motion-reduce:transition-none lg:static lg:visible lg:translate-x-0 lg:shadow-none ${
          menuOuvert ? "translate-x-0" : "invisible -translate-x-full"
        }`}
      >
        <div className="filet-gtv h-1 shrink-0" />
        <div className="flex items-center gap-3 py-5 pr-4">
          <CartoucheLogo />
          <div className="flex-1 leading-tight">
            <div className="font-display text-xl font-bold uppercase tracking-wide text-white">GTV Gestion</div>
            <div className="text-xs text-ciel-300">Magasin · Informatique · RH</div>
          </div>
          <button
            type="button"
            className="flex h-9 w-9 items-center justify-center rounded text-brand-200 hover:bg-white/10 hover:text-white lg:hidden"
            onClick={() => setMenuOuvert(false)}
            aria-label="Fermer le menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <nav className="flex-1 overflow-y-auto pb-4 pr-3">
          {!motDePasseProvisoire &&
            sections.map((s, i) => {
              const repliable = sections.length > 2 && s.liens.length > 1;
              // Écran hors secteur (mon compte, à propos) : la première section reste dépliée
              const ailleurs = !sections.some((x) => x.racine === racine);
              const ouvert = !repliable || (deplie[s.titre] ?? (s.racine === racine || (ailleurs && i === 0)));
              return (
                <div key={s.titre}>
                  {repliable ? (
                    <button
                      type="button"
                      className="titre-section flex w-full items-center gap-2 px-5 pb-1.5 pt-4 text-brand-400 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ciel-400"
                      aria-expanded={ouvert}
                      onClick={() => setDeplie((d) => ({ ...d, [s.titre]: !ouvert }))}
                    >
                      <span className="flex-1 text-left">{s.titre}</span>
                      {!ouvert && nbRetards > 0 && s.liens.some((l) => l.retards) && (
                        <span className="chiffres rounded-[3px] bg-direct-500 px-1.5 py-0.5 text-xs font-bold leading-none text-white" title={`${nbRetards} prêt(s) en retard`}>
                          {nbRetards}
                        </span>
                      )}
                      <ChevronDown className={`h-4 w-4 transition-transform ${ouvert ? "" : "-rotate-90"}`} aria-hidden />
                    </button>
                  ) : (
                    <div className="titre-section px-5 pb-1.5 pt-4 text-brand-400">{s.titre}</div>
                  )}
                  {ouvert && (
                    <div className="space-y-0.5">
                      {s.liens.map((l) => (
                        <LienMenu key={l.to} lien={l} nbRetards={nbRetards} />
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
        </nav>
        <Link
          to="/a-propos"
          className="flex items-center gap-2 border-t border-white/10 px-5 py-3.5 text-xs text-brand-300 hover:text-white"
          title="À propos de GTV Gestion"
        >
          <Info className="h-3.5 w-3.5" /> Gabon Télévision · v{__APP_VERSION__}
        </Link>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-[var(--entete-hauteur)] shrink-0 items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="flex h-10 w-10 items-center justify-center rounded text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ciel-400 lg:hidden"
              onClick={() => setMenuOuvert(true)}
              aria-label="Ouvrir le menu"
              aria-controls="menu-principal"
              aria-expanded={menuOuvert}
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="hidden h-6 w-1 bg-brand-600 lg:block" aria-hidden />
            <Horloge />
          </div>
          <div className="flex min-w-0 items-center gap-2 sm:gap-4">
            {!motDePasseProvisoire && <BoutonRecherche onClick={ouvrirPalette} />}
            {!motDePasseProvisoire && <CentreNotifications />}
            <Link to="/mon-compte" className="min-w-0 rounded px-2 py-1 text-right hover:bg-slate-50" title="Mon compte">
              <div className="truncate text-sm font-semibold text-slate-700">{user.nom_complet}</div>
              <div className="hidden justify-end gap-1 md:flex">
                {user.super_admin ? (
                  <BadgeRole role="super_admin" />
                ) : (
                  <>
                    {user.roles.magasin && <BadgeRole role={user.roles.magasin} prefixe="Magasin" />}
                    {user.roles.informatique && <BadgeRole role={user.roles.informatique} prefixe="Informatique" />}
                    {user.roles.rh && <BadgeRole role={user.roles.rh} prefixe="RH" />}
                  </>
                )}
              </div>
            </Link>
            <button type="button" className="btn-secondary btn-sm shrink-0" onClick={deconnexion} title="Déconnexion" aria-label="Déconnexion">
              <LogOut className="h-4 w-4" /> <span className="hidden sm:inline">Déconnexion</span>
            </button>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto p-4 sm:p-6">
          <ErreurEcran cle={location.pathname}>
            <Suspense fallback={<Chargement />}>
              <Outlet />
            </Suspense>
          </ErreurEcran>
        </main>
        {!motDePasseProvisoire && acces.magasin && <AlerteRetards />}
        {!motDePasseProvisoire && acces.rh && <FicheSelonAdresse />}
        <PaletteCommande ouvert={paletteOuverte} onFermer={() => setPaletteOuverte(false)} />
      </div>
    </div>
  );
}
