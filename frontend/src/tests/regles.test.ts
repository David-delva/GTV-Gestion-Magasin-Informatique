import { describe, expect, it } from "vitest";
import { pageAccueil } from "@/auth/AuthContext";
import { sujetEquipement } from "@/components/Etiquette";
import { texteOuNull } from "@/components/informatique/communs";
import { formatFCFA, libelleRole, localVersIso } from "@/lib/format";
import { nouveauMotDePasse } from "@/lib/motDePasse";
import type { Moi } from "@/types";

function compte(partiel: Partial<Moi>): Moi {
  return {
    id: 1,
    email: "a@gtv.ga",
    nom_complet: "Agent Test",
    service: null,
    telephone: null,
    super_admin: false,
    actif: true,
    doit_changer_mdp: false,
    motif_desactivation: null,
    roles: { magasin: null, informatique: null, rh: null },
    cree_le: "2026-01-01T00:00:00Z",
    derniere_connexion: null,
    permissions: [],
    inactivite_minutes: 30,
    ...partiel,
  };
}

describe("mot de passe (même règle que le serveur)", () => {
  it("refuse moins de 8 caractères, sans chiffre ou sans lettre", () => {
    expect(nouveauMotDePasse.safeParse("Ab1").success).toBe(false);
    expect(nouveauMotDePasse.safeParse("abcdefgh").success).toBe(false);
    expect(nouveauMotDePasse.safeParse("12345678").success).toBe(false);
  });
  it("accepte une lettre accentuée comme lettre", () => {
    expect(nouveauMotDePasse.safeParse("éééééé12").success).toBe(true);
  });
  it("refuse plus de 72 octets (limite de bcrypt)", () => {
    expect(nouveauMotDePasse.safeParse(`a1${"é".repeat(36)}`).success).toBe(false);
    expect(nouveauMotDePasse.safeParse(`a1${"x".repeat(70)}`).success).toBe(true);
  });
});

describe("page d'accueil selon les droits", () => {
  it("sans compte : connexion", () => {
    expect(pageAccueil(null)).toBe("/login");
  });
  it("mot de passe provisoire : changement obligatoire d'abord", () => {
    expect(pageAccueil(compte({ doit_changer_mdp: true, permissions: ["admin.tableau_bord"] }))).toBe("/mon-compte");
  });
  it("Super Admin, Magasin, Informatique, aucun droit", () => {
    expect(pageAccueil(compte({ permissions: ["admin.tableau_bord", "magasin.lecture"] }))).toBe("/admin");
    expect(pageAccueil(compte({ permissions: ["magasin.lecture", "informatique.lecture"] }))).toBe("/magasin");
    expect(pageAccueil(compte({ permissions: ["informatique.lecture"] }))).toBe("/informatique");
    expect(pageAccueil(compte({ permissions: [] }))).toBe("/mon-compte");
  });
});

describe("formats", () => {
  it("montants en FCFA avec séparateur de milliers", () => {
    expect(formatFCFA(4950000).replace(/\s/g, " ")).toBe("4 950 000 FCFA");
  });
  it("heure saisie à Libreville envoyée avec son fuseau", () => {
    expect(localVersIso("2026-12-19T18:00")).toBe("2026-12-19T18:00:00+01:00");
  });
  it("libellés de rôles, rôle inconnu affiché tel quel", () => {
    expect(libelleRole("technicien")).toMatch(/Technicien/);
    expect(libelleRole("role_futur")).toBe("role_futur");
  });
  it("texte vide envoyé comme null", () => {
    expect(texteOuNull("  ")).toBeNull();
    expect(texteOuNull(" Bureau 12 ")).toBe("Bureau 12");
  });
  it("un équipement s'imprime avec son identifiant comme référence", () => {
    expect(sujetEquipement({ id: 3, identifiant: "GTV-IT-PC-001", designation: "HP 840", code_barre: "2100000000017" })).toEqual({
      id: 3,
      reference: "GTV-IT-PC-001",
      designation: "HP 840",
      code_barre: "2100000000017",
    });
  });
});
