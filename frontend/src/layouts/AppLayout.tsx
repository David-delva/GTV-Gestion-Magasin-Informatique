import { Suspense, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  AppWindow,
  ArrowLeftRight,
  BarChart3,
  ClipboardCheck,
  DatabaseBackup,
  Gauge,
  History,
  Info,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Monitor,
  Package,
  ScrollText,
  Settings,
  ShieldCheck,
  UserRound,
  Users,
  Wrench,
} from "lucide-react";
import type { ReactNode } from "react";
import { useAuth } from "@/auth/AuthContext";
import { AlerteRetards, useRetards } from "@/components/AlerteRetards";
import { CentreNotifications } from "@/components/CentreNotifications";
import { BadgeRole } from "@/components/Badges";
import { ErreurEcran } from "@/components/ErreurEcran";
import { Chargement } from "@/components/Feedback";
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
  liens: Lien[];
}

const i = (Icone: typeof Package) => <Icone className="h-5 w-5" />;

const SECTIONS: Section[] = [
  {
    titre: "Supervision",
    liens: [{ to: "/admin", libelle: "Tableau de bord général", icone: i(Gauge), permission: "admin.tableau_bord", fin: true }],
  },
  {
    titre: "Magasin",
    liens: [
      { to: "/magasin", libelle: "Tableau de bord", icone: i(LayoutDashboard), permission: "magasin.lecture", fin: true },
      { to: "/magasin/materiels", libelle: "Matériel", icone: i(Package), permission: "magasin.lecture" },
      { to: "/magasin/mouvements", libelle: "Mouvements", icone: i(ArrowLeftRight), permission: "magasin.lecture", retards: true },
      { to: "/magasin/inventaires", libelle: "Inventaire", icone: i(ClipboardCheck), permission: "magasin.lecture" },
      { to: "/magasin/emprunteurs", libelle: "Emprunteurs", icone: i(Users), permission: "magasin.lecture" },
      { to: "/magasin/rapports", libelle: "Rapports", icone: i(BarChart3), permission: "magasin.lecture" },
      { to: "/magasin/journal", libelle: "Journal du Magasin", icone: i(History), permission: "magasin.administration" },
    ],
  },
  {
    titre: "Informatique",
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
    titre: "Administration",
    liens: [
      { to: "/admin/comptes", libelle: "Comptes", icone: i(KeyRound), permission: "admin.comptes" },
      { to: "/admin/roles", libelle: "Rôles et droits", icone: i(ShieldCheck), permission: "admin.comptes" },
      { to: "/admin/journaux", libelle: "Journaux", icone: i(ScrollText), permission: "admin.journaux" },
      { to: "/admin/sauvegardes", libelle: "Sauvegardes", icone: i(DatabaseBackup), permission: "admin.sauvegardes" },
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
        `relative flex items-center gap-3 py-2 pl-5 pr-4 text-[15px] font-medium transition-colors ${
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
      <span className="text-sm uppercase tracking-wide">{FORMAT_JOUR.format(maintenant)}</span>
      <span className="text-xl font-semibold text-brand-900">{FORMAT_HEURE.format(maintenant)}</span>
    </div>
  );
}

export function AppLayout() {
  const { user, logout, peut, acces } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { data: retards } = useRetards();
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
      <aside className="flex w-[var(--menu-largeur)] shrink-0 flex-col bg-[rgb(var(--menu-fond))]">
        <div className="filet-gtv h-1 shrink-0" />
        <div className="flex items-center gap-3 py-5 pr-4">
          <CartoucheLogo />
          <div className="leading-tight">
            <div className="font-display text-xl font-bold uppercase tracking-wide text-white">GTV Gestion</div>
            <div className="text-xs text-ciel-300">Magasin · Informatique</div>
          </div>
        </div>
        <nav className="flex-1 overflow-y-auto pb-4 pr-3">
          {!motDePasseProvisoire &&
            sections.map((s) => (
              <div key={s.titre}>
                <div className="titre-section px-5 pb-1.5 pt-5 text-brand-400">{s.titre}</div>
                <div className="space-y-0.5">
                  {s.liens.map((l) => (
                    <LienMenu key={l.to} lien={l} nbRetards={nbRetards} />
                  ))}
                </div>
              </div>
            ))}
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
        <header className="flex h-[var(--entete-hauteur)] shrink-0 items-center justify-between border-b border-slate-200 bg-white px-6">
          <div className="flex items-center gap-3">
            <span className="h-6 w-1 bg-brand-600" aria-hidden />
            <Horloge />
          </div>
          <div className="flex items-center gap-4">
            {!motDePasseProvisoire && <CentreNotifications />}
            <Link to="/mon-compte" className="rounded px-2 py-1 text-right hover:bg-slate-50" title="Mon compte">
              <div className="text-sm font-semibold text-slate-700">{user.nom_complet}</div>
              <div className="flex justify-end gap-1">
                {user.super_admin ? (
                  <BadgeRole role="super_admin" />
                ) : (
                  <>
                    {user.roles.magasin && <BadgeRole role={user.roles.magasin} prefixe="Magasin" />}
                    {user.roles.informatique && <BadgeRole role={user.roles.informatique} prefixe="Informatique" />}
                  </>
                )}
              </div>
            </Link>
            <button type="button" className="btn-secondary btn-sm" onClick={deconnexion}>
              <LogOut className="h-4 w-4" /> Déconnexion
            </button>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto p-6">
          <ErreurEcran cle={location.pathname}>
            <Suspense fallback={<Chargement />}>
              <Outlet />
            </Suspense>
          </ErreurEcran>
        </main>
        {!motDePasseProvisoire && acces.magasin && <AlerteRetards />}
      </div>
    </div>
  );
}
