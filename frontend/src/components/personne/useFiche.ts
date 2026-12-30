import { useSearchParams } from "react-router-dom";

/** Fiche ouverte sur l'écran courant, inscrite dans l'adresse (?fiche=<id>). */
export function useFiche() {
  const [params, setParams] = useSearchParams();
  const valeur = Number(params.get("fiche"));
  const changer = (id: number | null) =>
    setParams(
      (actuels) => {
        const suite = new URLSearchParams(actuels);
        if (id === null) suite.delete("fiche");
        else suite.set("fiche", String(id));
        return suite;
      },
      { replace: true },
    );
  return {
    fiche: Number.isInteger(valeur) && valeur > 0 ? valeur : null,
    ouvrirFiche: (id: number) => changer(id),
    fermerFiche: () => changer(null),
  };
}
