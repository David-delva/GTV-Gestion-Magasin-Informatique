import { useSearchParams } from "react-router-dom";
import { journalRhApi } from "@/api/rh";
import { EnTetePage } from "@/components/Feedback";
import { ComptesRh } from "@/components/rh/ComptesRh";
import { CorbeilleRh } from "@/components/rh/CorbeilleRh";
import { ReglagesRhPanneau } from "@/components/rh/ReglagesRh";
import { VueJournal } from "@/components/VueJournal";

const ONGLETS = [
  { code: "comptes", libelle: "Comptes et accès" },
  { code: "reglages", libelle: "Réglages" },
  { code: "journal", libelle: "Journal" },
  { code: "corbeille", libelle: "Corbeille" },
] as const;

export function AdministrationRhPage() {
  const [params, setParams] = useSearchParams();
  const onglet = params.get("onglet") ?? "comptes";
  return (
    <div>
      <EnTetePage titre="Administration RH" />
      <div className="mb-4 flex flex-wrap gap-1 border-b border-slate-200" role="tablist">
        {ONGLETS.map((o) => (
          <button
            key={o.code}
            type="button"
            role="tab"
            aria-selected={onglet === o.code}
            onClick={() => setParams({ onglet: o.code }, { replace: true })}
            className={`rounded-t-md px-3 py-2 text-sm ${onglet === o.code ? "border-b-2 border-brand-600 font-medium text-brand-800" : "text-slate-500 hover:text-slate-800"}`}
          >
            {o.libelle}
          </button>
        ))}
      </div>
      {onglet === "comptes" && <ComptesRh />}
      {onglet === "reglages" && <ReglagesRhPanneau />}
      {onglet === "journal" && (
        <VueJournal sansEntete cle="journal-rh" lister={journalRhApi.lister} actions={journalRhApi.actions} />
      )}
      {onglet === "corbeille" && <CorbeilleRh />}
    </div>
  );
}
