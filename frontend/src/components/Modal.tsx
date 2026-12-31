import { useEffect, useRef, type ReactNode } from "react";
import { AlertTriangle, X } from "lucide-react";

interface ModalProps {
  ouvert: boolean;
  titre: string;
  onFermer: () => void;
  children: ReactNode;
  pied?: ReactNode;
  largeur?: "sm" | "md" | "lg" | "xl";
  /** Remplace les classes du corps (marges et défilement) */
  corps?: string;
}

const LARGEURS = { sm: "max-w-md", md: "max-w-xl", lg: "max-w-3xl", xl: "max-w-5xl !rounded-[16px]" };

// Fenêtres ouvertes, la dernière au-dessus : Échap ne ferme qu'elle
const pile: { fermer: () => void }[] = [];

function surTouche(e: KeyboardEvent) {
  if (e.key === "Escape") pile[pile.length - 1]?.fermer();
}

function useEchap(ouvert: boolean, onFermer: () => void) {
  const dernier = useRef(onFermer);
  dernier.current = onFermer;
  useEffect(() => {
    if (!ouvert) return;
    // Inscrite à l'ouverture seulement : l'ordre de la pile reste l'ordre d'affichage
    const fenetre = { fermer: () => dernier.current() };
    pile.push(fenetre);
    if (pile.length === 1) window.addEventListener("keydown", surTouche);
    return () => {
      pile.splice(pile.indexOf(fenetre), 1);
      if (pile.length === 0) window.removeEventListener("keydown", surTouche);
    };
  }, [ouvert]);
}

export function Modal({ ouvert, titre, onFermer, children, pied, largeur = "md", corps }: ModalProps) {
  useEchap(ouvert, onFermer);

  if (!ouvert) return null;
  return (
    <div
      className={`fixed inset-0 z-50 flex items-center justify-center bg-brand-950/60 p-2 sm:p-4 ${largeur === "xl" ? "backdrop-blur-sm" : ""}`}
      onMouseDown={onFermer}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={titre}
        className={`card flex max-h-[90vh] w-full flex-col overflow-hidden shadow-2xl ${LARGEURS[largeur]}`}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="filet-gtv h-1 shrink-0" />
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
          <h2 className="text-xl font-semibold">{titre}</h2>
          <button type="button" className="btn-ghost p-1.5" onClick={onFermer} aria-label="Fermer">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className={corps ?? "overflow-y-auto px-4 py-4 sm:px-5"}>{children}</div>
        {pied && <div className="flex flex-wrap justify-end gap-2 border-t border-slate-200 px-4 py-3 sm:px-5">{pied}</div>}
      </div>
    </div>
  );
}

interface ConfirmProps {
  ouvert: boolean;
  titre: string;
  message: ReactNode;
  libelleConfirmer?: string;
  danger?: boolean;
  enCours?: boolean;
  onConfirmer: () => void;
  onAnnuler: () => void;
}

export function ConfirmDialog({
  ouvert,
  titre,
  message,
  libelleConfirmer = "Confirmer",
  danger = false,
  enCours = false,
  onConfirmer,
  onAnnuler,
}: ConfirmProps) {
  return (
    <Modal
      ouvert={ouvert}
      titre={titre}
      onFermer={onAnnuler}
      largeur="sm"
      pied={
        <>
          <button type="button" className="btn-secondary" onClick={onAnnuler} disabled={enCours}>
            Annuler
          </button>
          <button
            type="button"
            className={danger ? "btn-danger" : "btn-primary"}
            onClick={onConfirmer}
            disabled={enCours}
            autoFocus
          >
            {enCours ? "Veuillez patienter…" : libelleConfirmer}
          </button>
        </>
      }
    >
      <div className="flex gap-3">
        {danger && <AlertTriangle className="h-6 w-6 shrink-0 text-red-500" />}
        <div className="text-sm text-slate-600">{message}</div>
      </div>
    </Modal>
  );
}
