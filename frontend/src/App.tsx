import { lazy, type ComponentType, type ReactNode } from "react";
import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { pageAccueil, useAuth } from "@/auth/AuthContext";
import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { Chargement } from "@/components/Feedback";
import { AppLayout } from "@/layouts/AppLayout";
import { LoginPage } from "@/pages/LoginPage";
import type { Permission } from "@/types";

/** Écran chargé à la demande : le démarrage n'attend que l'écran de connexion. */
function page<M extends Record<string, unknown>>(charger: () => Promise<M>, nom: keyof M) {
  return lazy(async () => ({ default: (await charger())[nom] as ComponentType }));
}

// Premier lancement et récupération
const InstallationPage = page(() => import("@/pages/InstallationPage"), "InstallationPage");
const RecuperationPage = page(() => import("@/pages/RecuperationPage"), "RecuperationPage");
const MonComptePage = page(() => import("@/pages/MonComptePage"), "MonComptePage");
const AProposPage = page(() => import("@/pages/AProposPage"), "AProposPage");

// Magasin
const DashboardPage = page(() => import("@/pages/magasin/DashboardPage"), "DashboardPage");
const MaterielsPage = page(() => import("@/pages/magasin/MaterielsPage"), "MaterielsPage");
const MaterielNouveauPage = page(() => import("@/pages/magasin/MaterielNouveauPage"), "MaterielNouveauPage");
const MaterielDetailPage = page(() => import("@/pages/magasin/MaterielDetailPage"), "MaterielDetailPage");
const MouvementsPage = page(() => import("@/pages/magasin/MouvementsPage"), "MouvementsPage");
const SortiePage = page(() => import("@/pages/magasin/SortiePage"), "SortiePage");
const RetourPage = page(() => import("@/pages/magasin/RetourPage"), "RetourPage");
const EmprunteursPage = page(() => import("@/pages/magasin/EmprunteursPage"), "EmprunteursPage");
const RapportsPage = page(() => import("@/pages/magasin/RapportsPage"), "RapportsPage");
const InventairesPage = page(() => import("@/pages/magasin/InventairesPage"), "InventairesPage");
const InventaireSessionPage = page(() => import("@/pages/magasin/InventaireSessionPage"), "InventaireSessionPage");
const JournalPage = page(() => import("@/pages/magasin/JournalPage"), "JournalPage");
const ReservationsPage = page(() => import("@/pages/magasin/ReservationsPage"), "ReservationsPage");
const PlanningPage = page(() => import("@/pages/magasin/PlanningPage"), "PlanningPage");

// Informatique
const TableauBordInfoPage = page(() => import("@/pages/informatique/TableauBordInfoPage"), "TableauBordInfoPage");
const EquipementsPage = page(() => import("@/pages/informatique/EquipementsPage"), "EquipementsPage");
const EquipementNouveauPage = page(() => import("@/pages/informatique/EquipementNouveauPage"), "EquipementNouveauPage");
const EquipementDetailPage = page(() => import("@/pages/informatique/EquipementDetailPage"), "EquipementDetailPage");
const AffectationsPage = page(() => import("@/pages/informatique/AffectationsPage"), "AffectationsPage");
const InterventionsPage = page(() => import("@/pages/informatique/InterventionsPage"), "InterventionsPage");
const InterventionDetailPage = page(() => import("@/pages/informatique/InterventionDetailPage"), "InterventionDetailPage");
const LogicielsPage = page(() => import("@/pages/informatique/LogicielsPage"), "LogicielsPage");
const AgentsPage = page(() => import("@/pages/informatique/AgentsPage"), "AgentsPage");
const InventairesInfoPage = page(() => import("@/pages/informatique/InventairesInfoPage"), "InventairesInfoPage");
const InventaireInfoSessionPage = page(
  () => import("@/pages/informatique/InventaireInfoSessionPage"),
  "InventaireInfoSessionPage",
);
const RapportsInfoPage = page(() => import("@/pages/informatique/RapportsInfoPage"), "RapportsInfoPage");
const JournalInfoPage = page(() => import("@/pages/informatique/JournalInfoPage"), "JournalInfoPage");

// Ressources humaines
const TableauBordRhPage = page(() => import("@/pages/rh/TableauBordRhPage"), "TableauBordRhPage");
const PersonnelPage = page(() => import("@/pages/rh/PersonnelPage"), "PersonnelPage");
const AgentRhPage = page(() => import("@/pages/rh/AgentRhPage"), "AgentRhPage");
const ContratsPage = page(() => import("@/pages/rh/ContratsPage"), "ContratsPage");
const DocumentsPage = page(() => import("@/pages/rh/DocumentsPage"), "DocumentsPage");
const HistoriquePage = page(() => import("@/pages/rh/HistoriquePage"), "HistoriquePage");
const AdministrationRhPage = page(() => import("@/pages/rh/AdministrationRhPage"), "AdministrationRhPage");

// Administration (Super Admin)
const TableauBordGeneralPage = page(() => import("@/pages/admin/TableauBordGeneralPage"), "TableauBordGeneralPage");
const ComptesPage = page(() => import("@/pages/admin/ComptesPage"), "ComptesPage");
const RolesPage = page(() => import("@/pages/admin/RolesPage"), "RolesPage");
const JournauxPage = page(() => import("@/pages/admin/JournauxPage"), "JournauxPage");
const SauvegardesPage = page(() => import("@/pages/admin/SauvegardesPage"), "SauvegardesPage");
const ParametresPage = page(() => import("@/pages/admin/ParametresPage"), "ParametresPage");

/** Page réservée : la permission est aussi vérifiée par le serveur à chaque appel. */
function R({ p, children }: { p: Permission; children: ReactNode }) {
  return <ProtectedRoute permission={p}>{children}</ProtectedRoute>;
}

function Accueil() {
  const { user, chargement } = useAuth();
  if (chargement) return <Chargement plein />;
  return <Navigate to={pageAccueil(user)} replace />;
}

export default function App() {
  return (
    <HashRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/installation" element={<InstallationPage />} />
        <Route path="/recuperation" element={<RecuperationPage />} />
        <Route
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          {/* ---------------- Magasin ---------------- */}
          <Route path="/magasin" element={<R p="magasin.lecture"><DashboardPage /></R>} />
          <Route path="/magasin/materiels" element={<R p="magasin.lecture"><MaterielsPage /></R>} />
          <Route path="/magasin/materiels/nouveau" element={<R p="magasin.gestion"><MaterielNouveauPage /></R>} />
          <Route path="/magasin/materiels/:id" element={<R p="magasin.lecture"><MaterielDetailPage /></R>} />
          <Route path="/magasin/mouvements" element={<R p="magasin.lecture"><MouvementsPage /></R>} />
          <Route path="/magasin/mouvements/sortie" element={<R p="magasin.mouvements"><SortiePage /></R>} />
          <Route path="/magasin/mouvements/:id/retour" element={<R p="magasin.mouvements"><RetourPage /></R>} />
          <Route path="/magasin/emprunteurs" element={<R p="magasin.lecture"><EmprunteursPage /></R>} />
          <Route path="/magasin/reservations" element={<R p="magasin.lecture"><ReservationsPage /></R>} />
          <Route path="/magasin/planning" element={<R p="magasin.lecture"><PlanningPage /></R>} />
          <Route path="/magasin/rapports" element={<R p="magasin.lecture"><RapportsPage /></R>} />
          <Route path="/magasin/inventaires" element={<R p="magasin.lecture"><InventairesPage /></R>} />
          <Route path="/magasin/inventaires/:ref" element={<R p="magasin.lecture"><InventaireSessionPage /></R>} />
          <Route path="/magasin/journal" element={<R p="magasin.administration"><JournalPage /></R>} />

          {/* ---------------- Informatique ---------------- */}
          <Route path="/informatique" element={<R p="informatique.lecture"><TableauBordInfoPage /></R>} />
          <Route path="/informatique/equipements" element={<R p="informatique.lecture"><EquipementsPage /></R>} />
          <Route
            path="/informatique/equipements/nouveau"
            element={<R p="informatique.gestion"><EquipementNouveauPage /></R>}
          />
          <Route path="/informatique/equipements/:id" element={<R p="informatique.lecture"><EquipementDetailPage /></R>} />
          <Route path="/informatique/affectations" element={<R p="informatique.lecture"><AffectationsPage /></R>} />
          <Route path="/informatique/interventions" element={<R p="informatique.lecture"><InterventionsPage /></R>} />
          <Route
            path="/informatique/interventions/:id"
            element={<R p="informatique.lecture"><InterventionDetailPage /></R>}
          />
          <Route path="/informatique/logiciels" element={<R p="informatique.lecture"><LogicielsPage /></R>} />
          <Route path="/informatique/agents" element={<R p="informatique.lecture"><AgentsPage /></R>} />
          <Route path="/informatique/inventaires" element={<R p="informatique.lecture"><InventairesInfoPage /></R>} />
          <Route
            path="/informatique/inventaires/:ref"
            element={<R p="informatique.lecture"><InventaireInfoSessionPage /></R>}
          />
          <Route path="/informatique/rapports" element={<R p="informatique.lecture"><RapportsInfoPage /></R>} />
          <Route path="/informatique/journal" element={<R p="informatique.administration"><JournalInfoPage /></R>} />

          {/* ---------------- Ressources humaines ---------------- */}
          <Route path="/rh" element={<R p="rh.planning"><TableauBordRhPage /></R>} />
          <Route path="/rh/personnel" element={<R p="rh.lecture"><PersonnelPage /></R>} />
          <Route path="/rh/personnel/:id" element={<R p="rh.lecture"><AgentRhPage /></R>} />
          <Route path="/rh/contrats" element={<R p="rh.lecture"><ContratsPage /></R>} />
          <Route path="/rh/documents" element={<R p="rh.lecture"><DocumentsPage /></R>} />
          <Route path="/rh/historique" element={<R p="rh.lecture"><HistoriquePage /></R>} />
          <Route path="/rh/administration" element={<R p="rh.administration"><AdministrationRhPage /></R>} />

          {/* ---------------- Administration ---------------- */}
          <Route path="/admin" element={<R p="admin.tableau_bord"><TableauBordGeneralPage /></R>} />
          <Route path="/admin/comptes" element={<R p="admin.comptes"><ComptesPage /></R>} />
          <Route path="/admin/roles" element={<R p="admin.comptes"><RolesPage /></R>} />
          <Route path="/admin/journaux" element={<R p="admin.journaux"><JournauxPage /></R>} />
          <Route path="/admin/sauvegardes" element={<R p="admin.creer_sauvegarde"><SauvegardesPage /></R>} />
          <Route path="/admin/parametres" element={<R p="admin.parametres"><ParametresPage /></R>} />

          <Route path="/mon-compte" element={<MonComptePage />} />
          <Route path="/a-propos" element={<AProposPage />} />
        </Route>
        <Route path="*" element={<Accueil />} />
      </Routes>
    </HashRouter>
  );
}
