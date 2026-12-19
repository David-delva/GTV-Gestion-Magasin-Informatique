import { useState } from "react";
import { Printer, ShieldCheck } from "lucide-react";
import { FeuilleA4, PAGE_A4_SANS_MARGE, ZoneImpression } from "@/components/ZoneImpression";
import { CartoucheLogo } from "@/components/LogoGTV";

interface Props {
  code: string;
  email: string;
  /** Appelé quand l'utilisateur confirme avoir mis le code en lieu sûr. */
  onContinuer: () => void;
  libelleContinuer?: string;
}

/**
 * Affiche une seule fois le code de récupération du Super Admin.
 * Le serveur n'en garde qu'une empreinte : s'il est perdu, il faut en générer un nouveau depuis « Mon compte ».
 */
export function CodeRecuperation({ code, email, onContinuer, libelleContinuer = "Continuer" }: Props) {
  const [note, setNote] = useState(false);
  const [imprimer, setImprimer] = useState(false);

  const lancerImpression = () => {
    setImprimer(true);
    window.setTimeout(() => {
      window.print();
      setImprimer(false);
    }, 50);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-start gap-3 rounded border-l-4 border-orange-400 bg-orange-50 p-4 text-sm text-orange-900">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-orange-500" />
        <div>
          <p className="font-semibold">Code de récupération du Super Admin</p>
          <p>
            Ce code permet de reprendre la main si le mot de passe du Super Admin est oublié. Il ne sera plus jamais
            affiché. Imprimez-le ou recopiez-le, puis rangez-le dans un endroit fermé (coffre, armoire du chef de
            service). Ne le conservez pas sur ce poste.
          </p>
        </div>
      </div>
      <div className="rounded-lg border-2 border-dashed border-brand-300 bg-brand-50 p-5 text-center">
        <div className="text-xs uppercase tracking-wide text-slate-500">Compte {email}</div>
        <div className="chiffres mt-2 select-all font-mono text-3xl font-bold tracking-[0.2em] text-brand-900">{code}</div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" className="btn-secondary" onClick={lancerImpression}>
          <Printer className="h-4 w-4" /> Imprimer le code
        </button>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" className="h-4 w-4" checked={note} onChange={(e) => setNote(e.target.checked)} />
          J'ai imprimé ou recopié ce code
        </label>
      </div>
      <div className="flex justify-end border-t border-slate-100 pt-4">
        <button type="button" className="btn-primary" disabled={!note} onClick={onContinuer}>
          {libelleContinuer}
        </button>
      </div>
      {imprimer && (
        <ZoneImpression page={PAGE_A4_SANS_MARGE}>
          <FeuilleA4>
            <div className="flex items-center gap-4 border-b-2 border-brand-600 pb-4">
              <CartoucheLogo />
              <div>
                <div className="text-xl font-bold text-brand-900">GTV Gestion</div>
                <div className="text-sm text-slate-600">Code de récupération du Super Admin</div>
              </div>
            </div>
            <div className="mt-10 text-sm text-slate-700">Compte : {email}</div>
            <div className="mt-4 rounded border-2 border-slate-800 p-6 text-center font-mono text-4xl font-bold tracking-[0.2em]">
              {code}
            </div>
            <div className="mt-8 space-y-2 text-sm text-slate-700">
              <p>
                En cas d'oubli du mot de passe : écran de connexion, lien « Mot de passe Super Admin oublié », puis saisir
                l'adresse e-mail, ce code et un nouveau mot de passe. Un nouveau code est alors remis.
              </p>
              <p>Document confidentiel : à conserver sous clé, hors du poste.</p>
            </div>
            <div className="mt-auto text-xs text-slate-400">Imprimé le {new Date().toLocaleString("fr-FR")}</div>
          </FeuilleA4>
        </ZoneImpression>
      )}
    </div>
  );
}
