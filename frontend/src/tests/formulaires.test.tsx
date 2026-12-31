import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import type { Equipement, Materiel, Mouvement } from "@/types";

const api = vi.hoisted(() => ({
  categories: Promise.resolve([]) as Promise<unknown>,
  types: Promise.resolve([]) as Promise<unknown>,
  materiel: null as unknown,
  mouvement: null as unknown,
}));

vi.mock("@/api/endpoints", () => ({
  categoriesApi: { lister: () => api.categories },
  materielsApi: { detail: async () => api.materiel, lister: async () => ({ items: [], total: 0 }) },
  emprunteursApi: {
    lister: async () => ({ items: [{ id: 3, nom_complet: "Estelle Nkoghe", service: "Culture", telephone: null }] }),
  },
  mouvementsApi: {
    detail: async () => api.mouvement,
    sortie: async () => api.mouvement,
    retour: async () => ({ ...(api.mouvement as object), en_cours: false, etat_retour: "bon" }),
  },
}));

vi.mock("@/api/informatique", () => ({ typesApi: { lister: () => api.types } }));

import { MaterielForm } from "@/components/MaterielForm";
import { EquipementForm } from "@/components/informatique/EquipementForm";
import { ToastProvider } from "@/components/Toast";
import { RetourPage } from "@/pages/magasin/RetourPage";
import { SortiePage } from "@/pages/magasin/SortiePage";

afterEach(cleanup);

function Adresse() {
  const l = useLocation();
  return <div data-testid="adresse">{l.pathname + l.search}</div>;
}

function rendre(element: ReactNode, chemin = "/", route = "*") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={[chemin]}>
          <Routes>
            <Route path={route} element={element} />
            <Route path="/magasin/materiels/:id" element={null} />
          </Routes>
          <Adresse />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

/** Réponse du serveur livrée au moment voulu par le test. */
function enAttente() {
  let livrer: (v: unknown) => void = () => undefined;
  const promesse = new Promise<unknown>((r) => {
    livrer = r;
  });
  return { promesse, livrer };
}

const MATERIEL = {
  id: 5,
  reference: "GTV-MAC-001",
  designation: "Trépied vidéo",
  categorie_id: 6,
  categorie_nom: "Machinerie & plateau",
  code_barre: "2000000000305",
  etat: "disponible",
  date_achat: null,
  valeur_achat: null,
  notes: null,
} as unknown as Materiel;

const EQUIPEMENT = {
  id: 8,
  identifiant: "GTV-IT-PC-001",
  type_id: 2,
  type_nom: "Ordinateur portable",
  marque: "HP",
  valeur_achat: null,
} as unknown as Equipement;

const MOUVEMENT = {
  id: 12,
  materiel_id: 5,
  materiel_reference: "GTV-MAC-001",
  materiel_designation: "Trépied vidéo",
  emprunteur_id: 3,
  emprunteur_nom: "Estelle Nkoghe",
  date_mouvement: "2026-12-15T09:00:00Z",
  date_retour_prevue: "2026-12-16T17:00:00Z",
  motif: "Reportage",
  etat_sortie: "bon",
  en_cours: true,
  en_retard: false,
} as unknown as Mouvement;

describe("liste de choix reçue après l'ouverture du formulaire", () => {
  it("garde la catégorie du matériel", async () => {
    const { promesse, livrer } = enAttente();
    api.categories = promesse;
    const onValider = vi.fn(async () => undefined);
    const { container } = rendre(<MaterielForm initial={MATERIEL} libelleValider="Enregistrer" onValider={onValider} />);
    const champ = container.querySelector("select") as HTMLSelectElement;
    expect(champ.selectedOptions[0].text).toBe("Machinerie & plateau");
    fireEvent.blur(champ); // passage au clavier avant l'arrivée de la liste
    await act(async () => livrer([{ id: 1, nom: "Caméras & optiques" }, { id: 6, nom: "Machinerie & plateau" }]));
    await waitFor(() => expect(champ.options).toHaveLength(3));
    expect(champ.value).toBe("6");
    fireEvent.blur(champ);
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(onValider).toHaveBeenCalledWith(expect.objectContaining({ categorie_id: 6 })));
  });

  it("garde le type de l'équipement, même désactivé", async () => {
    const { promesse, livrer } = enAttente();
    api.types = promesse;
    const onValider = vi.fn(async () => undefined);
    const { container } = rendre(<EquipementForm initial={EQUIPEMENT} onValider={onValider} onAnnuler={() => undefined} />);
    const champ = container.querySelector("select") as HTMLSelectElement;
    expect(champ.selectedOptions[0].text).toBe("Ordinateur portable");
    fireEvent.blur(champ);
    await act(async () =>
      livrer([
        { id: 1, nom: "Écran", prefixe: "EC", actif: true },
        { id: 2, nom: "Ordinateur portable", prefixe: "PC", actif: false },
        { id: 3, nom: "Ancien type", prefixe: "AN", actif: false },
      ]),
    );
    await waitFor(() => expect(champ.selectedOptions[0].text).toBe("Ordinateur portable (PC)"));
    expect([...champ.options].map((o) => o.value)).toEqual(["", "1", "2"]);
    fireEvent.blur(champ);
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(onValider).toHaveBeenCalledWith(expect.objectContaining({ type_id: 2 })));
  });
});

describe("bouton « Imprimer le bon » du message de confirmation", () => {
  const adresse = () => screen.getByTestId("adresse").textContent;

  it("ouvre le bon après un retour", async () => {
    api.mouvement = MOUVEMENT;
    rendre(<RetourPage />, "/magasin/mouvements/12/retour", "/magasin/mouvements/:id/retour");
    fireEvent.click(await screen.findByRole("button", { name: "Valider le retour" }));
    fireEvent.click(await screen.findByRole("button", { name: "Confirmer le retour" }));
    const bouton = await screen.findByRole("button", { name: "Imprimer le bon de retour" });
    await waitFor(() => expect(adresse()).toBe("/magasin/materiels/5"));
    fireEvent.click(bouton);
    await waitFor(() => expect(adresse()).toBe("/magasin/materiels/5?bon=12"));
  });

  it("ouvre le bon après une sortie", async () => {
    api.materiel = MATERIEL;
    api.mouvement = MOUVEMENT;
    const chemin = "/magasin/mouvements/sortie";
    rendre(<SortiePage />, `${chemin}?materiel_id=5`, chemin);
    await screen.findByText("GTV-MAC-001");
    const emprunteur = screen.getByPlaceholderText(/Rechercher un emprunteur/);
    fireEvent.focus(emprunteur);
    fireEvent.mouseDown(await screen.findByText("Estelle Nkoghe"));
    fireEvent.change(screen.getByPlaceholderText(/Reportage/), { target: { value: "Reportage" } });
    fireEvent.click(screen.getByRole("button", { name: "Valider la sortie" }));
    fireEvent.click(await screen.findByRole("button", { name: "Imprimer le bon de sortie" }));
    await waitFor(() => expect(adresse()).toBe("/magasin/materiels/5?bon=12"));
  });
});
