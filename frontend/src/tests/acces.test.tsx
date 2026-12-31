import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import type { Permission } from "@/types";

const etat = vi.hoisted(() => ({
  permissions: new Set<string>(),
  doitChanger: false,
  connecte: true,
}));

vi.mock("@/auth/AuthContext", () => ({
  useAuth: () => {
    const peut = (p: string) => etat.permissions.has(p);
    return {
      user: etat.connecte
        ? {
            id: 1,
            email: "a@gtv.ga",
            nom_complet: "Agent Test",
            super_admin: false,
            doit_changer_mdp: etat.doitChanger,
            roles: { magasin: "magasinier", informatique: null },
            permissions: [...etat.permissions],
          }
        : null,
      chargement: false,
      peut,
      acces: {
        magasin: peut("magasin.lecture"),
        informatique: peut("informatique.lecture"),
        administration: peut("admin.tableau_bord"),
      },
      logout: () => undefined,
    };
  },
}));

vi.mock("@/components/AlerteRetards", () => ({
  useRetards: () => ({ data: [] }),
  INTERVALLE_RETARDS_MS: 60_000,
  AlerteRetards: () => null,
}));

import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { AppLayout } from "@/layouts/AppLayout";
import { ToastProvider } from "@/components/Toast";

function donner(...p: Permission[]) {
  etat.permissions = new Set(p);
}

function rendre(chemin: string, element: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
      <MemoryRouter initialEntries={[chemin]}>
        <Routes>
          <Route path="/login" element={<p>Écran de connexion</p>} />
          <Route path="/mon-compte" element={<p>Écran mon compte</p>} />
          <Route path="*" element={element} />
        </Routes>
      </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  etat.permissions = new Set();
  etat.doitChanger = false;
  etat.connecte = true;
});
afterEach(cleanup);

describe("ProtectedRoute", () => {
  it("sans session : renvoie à la connexion", () => {
    etat.connecte = false;
    rendre("/magasin", <ProtectedRoute permission="magasin.lecture">contenu</ProtectedRoute>);
    expect(screen.getByText("Écran de connexion")).toBeTruthy();
  });

  it("sans la permission : accès refusé, contenu jamais affiché", () => {
    donner("magasin.lecture");
    rendre("/informatique", <ProtectedRoute permission="informatique.lecture">contenu secret</ProtectedRoute>);
    expect(screen.getByText("Accès refusé")).toBeTruthy();
    expect(screen.queryByText("contenu secret")).toBeNull();
  });

  it("avec la permission : contenu affiché", () => {
    donner("informatique.lecture");
    rendre("/informatique", <ProtectedRoute permission="informatique.lecture">contenu du parc</ProtectedRoute>);
    expect(screen.getByText("contenu du parc")).toBeTruthy();
  });

  it("mot de passe provisoire : changement imposé avant tout écran", () => {
    donner("magasin.lecture");
    etat.doitChanger = true;
    rendre("/magasin", <ProtectedRoute permission="magasin.lecture">contenu</ProtectedRoute>);
    expect(screen.getByText("Écran mon compte")).toBeTruthy();
  });
});

describe("menu selon les droits", () => {
  it("un magasinier ne voit ni l'Informatique ni l'administration", () => {
    donner("magasin.lecture", "magasin.mouvements", "magasin.gestion");
    rendre("/magasin", <AppLayout />);
    expect(screen.getByRole("link", { name: /Matériel/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Parc/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Comptes/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Sauvegardes/ })).toBeNull();
  });

  it("un technicien informatique ne voit pas le Magasin", () => {
    donner("informatique.lecture", "informatique.maintenance");
    rendre("/informatique", <AppLayout />);
    expect(screen.getByRole("link", { name: /Parc/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Matériel/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Comptes/ })).toBeNull();
  });

  it("un administrateur de secteur voit les sauvegardes, pas les comptes", () => {
    donner("magasin.lecture", "magasin.administration", "admin.creer_sauvegarde");
    rendre("/magasin", <AppLayout />);
    expect(screen.getByRole("link", { name: /Sauvegardes/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Comptes/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Paramètres/ })).toBeNull();
  });

  it("le Super Admin voit l'administration", () => {
    donner("admin.tableau_bord", "admin.comptes", "admin.creer_sauvegarde", "admin.sauvegardes", "admin.parametres", "admin.journaux");
    rendre("/admin", <AppLayout />);
    expect(screen.getByRole("link", { name: /Comptes/ })).toBeTruthy();
    expect(screen.getByRole("link", { name: /Sauvegardes/ })).toBeTruthy();
  });
});
