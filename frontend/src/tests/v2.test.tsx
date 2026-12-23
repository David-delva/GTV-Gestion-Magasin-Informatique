import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { prochainTri, sensDe } from "@/lib/tri";
import { ajouterJours, dernierDuMois, indiceJour, joursPeriode, lundiDe, positionBarre } from "@/lib/planning";

const recherche = vi.hoisted(() => ({ reponse: { q: "", groupes: [] as unknown[], exact: null as unknown } }));

vi.mock("@/auth/AuthContext", () => ({
  useAuth: () => ({ peut: (p: string) => p.startsWith("magasin."), user: { doit_changer_mdp: false } }),
}));
vi.mock("@/api/endpoints", () => ({
  rechercheApi: { chercher: vi.fn(async (q: string) => ({ ...recherche.reponse, q })) },
}));

import { PaletteCommande, routeResultat } from "@/components/PaletteCommande";

afterEach(() => {
  cleanup();
  localStorage.clear();
});

describe("tri des colonnes", () => {
  it("passe de croissant à décroissant puis à l'ordre par défaut", () => {
    expect(prochainTri(null, "reference")).toBe("reference");
    expect(prochainTri("reference", "reference")).toBe("-reference");
    expect(prochainTri("-reference", "reference")).toBeNull();
    expect(prochainTri("-etat", "reference")).toBe("reference");
    expect(sensDe("-etat", "etat")).toBe("desc");
    expect(sensDe("etat", "etat")).toBe("asc");
    expect(sensDe("etat", "reference")).toBeNull();
  });
});

describe("calculs du planning", () => {
  it("découpe la période en jours de Libreville", () => {
    expect(lundiDe("2026-12-23")).toBe("2026-12-21");
    expect(lundiDe("2026-12-27")).toBe("2026-12-21");
    expect(ajouterJours("2026-12-31", 1)).toBe("2027-01-01");
    expect(dernierDuMois("2027-02-10")).toBe("2027-02-28");
    const jours = joursPeriode("2026-12-21", "2026-12-27", "2026-12-23");
    expect(jours).toHaveLength(7);
    expect(jours.filter((j) => j.weekend).map((j) => j.numero)).toEqual([26, 27]);
    expect(jours.find((j) => j.aujourdhui)?.numero).toBe(23);
  });

  it("place les barres en pourcentage et les coupe aux bords", () => {
    // 2 jours sur 4 : du 2e jour 00:00 au 4e jour 00:00 (heure de Libreville)
    const p = positionBarre("2026-12-21T23:00:00Z", "2026-12-23T23:00:00Z", "2026-12-21", "2026-12-24");
    expect(p?.gauche).toBeCloseTo(25);
    expect(p?.largeur).toBeCloseTo(50);
    const coupee = positionBarre("2026-12-01T10:00:00Z", "2026-12-21T23:00:00Z", "2026-12-21", "2026-12-24");
    expect(coupee?.gauche).toBe(0);
    expect(coupee?.coupeAvant).toBe(true);
    expect(positionBarre("2026-12-01T10:00:00Z", "2026-12-02T10:00:00Z", "2026-12-21", "2026-12-24")).toBeNull();
    expect(indiceJour(150, 400, 4)).toBe(1);
    expect(indiceJour(-5, 400, 4)).toBe(0);
    expect(indiceJour(999, 400, 4)).toBe(3);
  });
});

function Adresse() {
  const l = useLocation();
  return <div data-testid="adresse">{l.pathname + l.search}</div>;
}

function rendrePalette() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const fermer = vi.fn();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route path="*" element={<><PaletteCommande ouvert onFermer={fermer} /><Adresse /></>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return fermer;
}

describe("palette Ctrl+K", () => {
  it("propose les actions permises et se pilote au clavier", async () => {
    const fermer = rendrePalette();
    expect(screen.getByText("Nouvelle réservation")).toBeTruthy();
    expect(screen.queryByText("Ajouter un équipement")).toBeNull(); // pas de droit Informatique
    const champ = screen.getByRole("combobox");
    fireEvent.keyDown(champ, { key: "ArrowDown" });
    const choisie = screen.getAllByRole("option").find((o) => o.getAttribute("aria-selected") === "true");
    expect(choisie?.textContent).toContain("Nouvelle réservation");
    fireEvent.keyDown(champ, { key: "Enter" });
    await waitFor(() => expect(screen.getByTestId("adresse").textContent).toBe("/magasin/reservations?nouvelle=1"));
    expect(fermer).toHaveBeenCalled();
  });

  it("ouvre directement la fiche d'un code-barre scanné", async () => {
    recherche.reponse = {
      q: "",
      groupes: [],
      exact: { type: "materiel", id: 42, titre: "CAM-042", sous_titre: null, badge: null },
    };
    rendrePalette();
    const champ = screen.getByRole("combobox");
    fireEvent.change(champ, { target: { value: "2000000000015" } });
    fireEvent.keyDown(champ, { key: "Enter" });
    await waitFor(() => expect(screen.getByTestId("adresse").textContent).toBe("/magasin/materiels/42"));
    expect(JSON.parse(localStorage.getItem("gtvgestion.recherches-recentes") ?? "[]")).toEqual(["2000000000015"]);
  });

  it("associe chaque type de résultat à son écran", () => {
    const r = (type: string, id = 7, titre = "X") => routeResultat({ type, id, titre, sous_titre: "x@gtv.ga", badge: null });
    expect(r("equipement")).toBe("/informatique/equipements/7");
    expect(r("mouvement")).toBe("/magasin/mouvements?bon=7");
    expect(r("reservation")).toBe("/magasin/reservations?ouvrir=7");
    expect(r("compte")).toBe("/admin/comptes?q=x%40gtv.ga");
  });
});
