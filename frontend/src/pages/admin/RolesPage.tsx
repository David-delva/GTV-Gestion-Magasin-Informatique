import { useQuery } from "@tanstack/react-query";
import { Check, Minus } from "lucide-react";
import { comptesApi } from "@/api/endpoints";
import { messageErreur } from "@/api/client";
import { Chargement, EnTetePage, MessageErreur } from "@/components/Feedback";
import type { Secteur } from "@/types";

const SECTEURS: { code: Secteur; titre: string }[] = [
  { code: "magasin", titre: "Magasin" },
  { code: "informatique", titre: "Informatique" },
  { code: "rh", titre: "Ressources humaines" },
];

/** Matrice rôles → permissions, définie dans le code du serveur. Lecture seule. */
export function RolesPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["matrice-roles"], queryFn: comptesApi.matrice, staleTime: Infinity });

  return (
    <div>
      <EnTetePage
        titre="Rôles et permissions"
        sousTitre="Ce que chaque rôle permet de faire. Le serveur vérifie ces droits à chaque action ; ils ne se modifient pas ici."
      />
      {error && <MessageErreur message={messageErreur(error)} />}
      {isLoading || !data ? (
        <Chargement />
      ) : (
        <div className="space-y-6">
          {SECTEURS.map(({ code, titre }) => {
            const roles = data.secteurs[code] ?? [];
            const permissions = Object.keys(data.permissions).filter(
              (p) => p.startsWith(`${code}.`) || roles.some((r) => r.permissions.includes(p)),
            );
            return (
              <section key={code} className="card overflow-hidden">
                <h2 className="border-b border-slate-100 px-4 py-3 font-semibold text-slate-800">{titre}</h2>
                <div className="overflow-x-auto">
                  <table className="table-base">
                    <thead>
                      <tr>
                        <th>Permission</th>
                        {roles.map((r) => (
                          <th key={r.code} className="text-center">
                            {r.libelle}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {permissions.map((p) => (
                        <tr key={p}>
                          <td>
                            <div className="text-sm text-slate-800">{data.permissions[p]}</div>
                            <div className="font-mono text-xs text-slate-400">{p}</div>
                          </td>
                          {roles.map((r) => (
                            <td key={r.code} className="text-center">
                              {r.permissions.includes(p) ? (
                                <Check className="mx-auto h-4 w-4 text-emerald-600" aria-label="Oui" />
                              ) : (
                                <Minus className="mx-auto h-4 w-4 text-slate-300" aria-label="Non" />
                              )}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            );
          })}
          <section className="card p-4 text-sm">
            <h2 className="mb-2 font-semibold text-slate-800">Super Admin</h2>
            <p className="mb-2 text-slate-600">
              Le Super Admin a toutes les permissions ci-dessus, dans les trois secteurs, plus celles de
              l'administration générale :
            </p>
            <ul className="list-inside list-disc text-slate-700">
              {Object.entries(data.permissions)
                .filter(([p]) => p.startsWith("admin."))
                .map(([p, libelle]) => (
                  <li key={p}>
                    {libelle} <span className="font-mono text-xs text-slate-400">({p})</span>
                  </li>
                ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
