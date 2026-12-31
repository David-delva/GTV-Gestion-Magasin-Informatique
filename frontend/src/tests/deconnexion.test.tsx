import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SESSION_EXPIREE, tokenStorage } from "@/api/client";
import { AuthProvider, useAuth } from "@/auth/AuthContext";
import { ToastProvider } from "@/components/Toast";

const appels = vi.hoisted(() => ({ logout: [] as string[] }));

vi.mock("@/api/endpoints", () => ({
  authApi: {
    me: async () => ({
      id: 1,
      email: "a@gtv.ga",
      nom_complet: "Agent Test",
      super_admin: false,
      doit_changer_mdp: false,
      roles: { magasin: "magasinier", informatique: null },
      permissions: ["magasin.lecture"],
      inactivite_minutes: 30,
    }),
    logout: async (jeton: string) => {
      appels.logout.push(jeton);
    },
    activite: async () => undefined,
  },
}));

function Sonde() {
  const { user, logout } = useAuth();
  return (
    <div>
      <span>{user ? `connecté ${user.nom_complet}` : "déconnecté"}</span>
      <button type="button" onClick={() => logout()}>
        Déconnexion
      </button>
    </div>
  );
}

function monter(client: QueryClient) {
  render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <AuthProvider>
          <Sonde />
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe("déconnexion", () => {
  beforeEach(() => {
    appels.logout = [];
    sessionStorage.clear();
    tokenStorage.set("jeton-test");
  });
  afterEach(cleanup);

  it("révoque la session avec le jeton, même effacé aussitôt", async () => {
    monter(new QueryClient());
    await screen.findByText("connecté Agent Test");
    act(() => screen.getByText("Déconnexion").click());
    expect(screen.getByText("déconnecté")).toBeTruthy();
    expect(tokenStorage.get()).toBeNull();
    await waitFor(() => expect(appels.logout).toEqual(["jeton-test"]));
  });

  it("un 401 tardif ne vide pas le cache de l'écran de connexion", async () => {
    const client = new QueryClient();
    monter(client);
    await screen.findByText("connecté Agent Test");
    act(() => screen.getByText("Déconnexion").click());
    // L'écran de connexion a chargé son état ; puis arrive le 401 d'une requête partie avant.
    client.setQueryData(["etat-installation"], { installe: true });
    act(() => {
      window.dispatchEvent(new Event(SESSION_EXPIREE));
    });
    expect(client.getQueryData(["etat-installation"])).toEqual({ installe: true });
  });

  it("une session expirée pendant l'utilisation déconnecte", async () => {
    monter(new QueryClient());
    await screen.findByText("connecté Agent Test");
    act(() => {
      window.dispatchEvent(new Event(SESSION_EXPIREE));
    });
    expect(screen.getByText("déconnecté")).toBeTruthy();
  });
});
