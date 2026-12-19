import { CheckCircle2, AlertTriangle, XCircle } from "lucide-react";
import type { RapportImport } from "@/types";

const LIBELLES: Record<string, string> = {
  categories: "Catégories",
  materiels: "Matériels",
  emprunteurs: "Emprunteurs",
  utilisateurs: "Utilisateurs (GTV Stock)",
  mouvements: "Mouvements",
  inventaires: "Lignes d'inventaire",
  journal: "Entrées du journal",
  comptes: "Comptes de connexion",
  comptes_connectables: "Comptes de connexion",
  prets_en_cours: "Prêts en cours",
  valeur_achat: "Valeur d'achat totale (FCFA)",
  photos: "Photos",
  taille_photos: "Taille des photos (octets)",
};

/** Rapport de l'import GTV Stock : compteurs source et importés côte à côte, contrôles, écarts, comptes. */
export function RapportImportVue({ rapport }: { rapport: RapportImport }) {
  const cles = Array.from(new Set([...Object.keys(rapport.compteurs_source), ...Object.keys(rapport.compteurs_importes)]));
  return (
    <div className="space-y-4 text-sm">
      <div
        className={`flex items-start gap-2 rounded p-3 ${rapport.ok ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`}
      >
        {rapport.ok ? <CheckCircle2 className="h-5 w-5 shrink-0" /> : <XCircle className="h-5 w-5 shrink-0" />}
        <div>
          <p className="font-semibold">{rapport.message}</p>
          {rapport.fichier_rapport && <p className="text-xs">Rapport enregistré : logs\{rapport.fichier_rapport}</p>}
        </div>
      </div>
      <table className="table-base">
        <thead>
          <tr>
            <th>Élément</th>
            <th className="text-right">GTV Stock</th>
            <th className="text-right">Importé</th>
          </tr>
        </thead>
        <tbody>
          {cles.map((c) => (
            <tr key={c}>
              <td>{LIBELLES[c] ?? c}</td>
              <td className="chiffres text-right">{rapport.compteurs_source[c] ?? "—"}</td>
              <td className="chiffres text-right">{rapport.compteurs_importes[c] ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {rapport.ecarts.length > 0 && (
        <div className="rounded border border-red-200 bg-red-50 p-3 text-red-800">
          <p className="font-semibold">Écarts détectés (rien n'a été installé)</p>
          <ul className="ml-5 list-disc">
            {rapport.ecarts.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        </div>
      )}
      {rapport.controles.length > 0 && (
        <details>
          <summary className="cursor-pointer text-slate-600">Contrôles effectués ({rapport.controles.length})</summary>
          <ul className="ml-5 mt-1 list-disc text-slate-600">
            {rapport.controles.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </details>
      )}
      {rapport.comptes_importes.length > 0 && (
        <div>
          <p className="font-semibold text-slate-700">Comptes repris (même mot de passe qu'avant)</p>
          <ul className="ml-5 list-disc text-slate-600">
            {rapport.comptes_importes.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      )}
      {rapport.comptes_desactives.length > 0 && (
        <div className="flex items-start gap-2 rounded bg-orange-50 p-3 text-orange-900">
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <div>
            <p className="font-semibold">Comptes désactivés par sécurité</p>
            <p>
              Ils utilisaient encore un mot de passe connu de tous. Le Super Admin pourra les réactiver avec un mot de
              passe provisoire : {rapport.comptes_desactives.join(", ")}.
            </p>
          </div>
        </div>
      )}
      {rapport.avertissements.length > 0 && (
        <ul className="ml-5 list-disc text-orange-800">
          {rapport.avertissements.map((a) => (
            <li key={a}>{a}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
