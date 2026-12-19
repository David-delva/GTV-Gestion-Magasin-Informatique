import type { ReactNode } from "react";
import { Printer } from "lucide-react";
import { CodeBarre } from "@/components/CodeBarre";
import { Modal } from "@/components/Modal";
import { FeuilleA4, PAGE_A4_SANS_MARGE, ZoneImpression } from "@/components/ZoneImpression";
import { dureeLisible, formatDateHeure, libelleEtatSortie } from "@/lib/format";
import type { Mouvement } from "@/types";
import { IMAGES_GTV } from "@/components/LogoGTV";

export function numeroBon(m: Mouvement): string {
  return `S-${String(m.id).padStart(6, "0")}`;
}

const BLEU = "rgb(var(--p-bleu-600))";

/** Titre de section numéroté, avec filet bleu GTV. */
function Section({ numero, titre, children }: { numero: number; titre: string; children: ReactNode }) {
  return (
    <section className="mt-[4mm]">
      <h2 className="mb-[2mm] flex items-center gap-[2mm] border-b-[0.6mm] pb-[1mm] text-[10.5pt] font-bold uppercase tracking-wide" style={{ borderColor: BLEU, color: "#000" }}>
        <span className="flex h-[5mm] w-[5mm] items-center justify-center text-[9pt] text-white" style={{ background: BLEU }}>
          {numero}
        </span>
        {titre}
      </h2>
      {children}
    </section>
  );
}

/** Champ « libellé au-dessus, valeur en dessous », sur une grille à bordures fines. */
function Champ({ label, children, colonnes = 1 }: { label: string; children: ReactNode; colonnes?: 1 | 2 | 3 }) {
  const span = { 1: "", 2: "col-span-2", 3: "col-span-3" }[colonnes];
  return (
    <div className={`border border-slate-400 px-[2mm] py-[1.2mm] ${span}`}>
      <div className="text-[7.5pt] font-semibold uppercase tracking-wide text-slate-500">{label}</div>
      <div className="min-h-[4.5mm] text-[10pt]">{children}</div>
    </div>
  );
}

function Case({ cochee, libelle }: { cochee: boolean; libelle: string }) {
  return (
    <span className="mr-[5mm] inline-flex items-center gap-[1.5mm]">
      <span className="inline-flex h-[3.5mm] w-[3.5mm] items-center justify-center border border-black text-[8pt] font-bold leading-none">
        {cochee ? "X" : ""}
      </span>
      {libelle}
    </span>
  );
}

function Signature({ titre, nom }: { titre: string; nom?: string | null }) {
  return (
    <div className="flex-1 border border-slate-400 px-[2mm] py-[1.5mm]">
      <div className="text-[8pt] font-bold uppercase tracking-wide">{titre}</div>
      <div className="text-[9pt]">{nom ?? "Nom : ...................................................."}</div>
      <div className="mt-[11mm] flex justify-between border-t border-dotted border-slate-500 pt-[1mm] text-[7.5pt] text-slate-500">
        <span>Date : ....../....../..........</span>
        <span>Signature</span>
      </div>
    </div>
  );
}

function statut(m: Mouvement): { libelle: string; couleur: string } {
  if (m.date_retour_effective !== null) return { libelle: "Clôturé", couleur: "#047857" };
  if (m.en_retard) return { libelle: "En retard", couleur: "rgb(var(--p-direct-600))" };
  return { libelle: "En cours", couleur: "#c2410c" };
}

/** Retard constaté au retour, en heures (null si rendu à temps ou pas encore rendu). */
function retardAuRetour(m: Mouvement): number | null {
  if (!m.date_retour_effective || !m.date_retour_prevue) return null;
  const ecart = (new Date(m.date_retour_effective).getTime() - new Date(m.date_retour_prevue).getTime()) / 3_600_000;
  return ecart > 0 ? ecart : null;
}

/**
 * Bon de sortie (et de retour si le prêt est clôturé), format A4, à signer par les deux parties.
 * Partie haute : remise du matériel. Partie basse, détachable : retour au magasin.
 */
export function BonMouvement({ mouvement: m }: { mouvement: Mouvement }) {
  const rendu = m.date_retour_effective !== null;
  const etat = statut(m);
  const retard = retardAuRetour(m);
  return (
    <div className="flex h-full w-full flex-col bg-white font-sans text-[10pt] leading-snug text-black">
      {/* ---- En-tête ---- */}
      <header className="flex items-stretch justify-between">
        <div className="flex items-center gap-[3mm]">
          <img src={IMAGES_GTV.logo} alt="Gabon Télévision" className="h-[17mm] w-[20mm] object-contain" />
          <div>
            <div className="text-[14pt] font-bold leading-tight">Gabon Télévision</div>
            <div className="text-[9pt] text-slate-600">Service magasin</div>
            <div className="text-[8pt] text-slate-500">Magasin · GTV Gestion</div>
          </div>
        </div>
        <div className="flex flex-col items-end justify-center">
          <div className="font-display text-[17pt] font-bold uppercase leading-none tracking-wide">
            {rendu ? "Bon de sortie et de retour" : "Bon de sortie"}
          </div>
          <div className="mt-[1.5mm] border-[0.4mm] border-black px-[2.5mm] py-[0.5mm] text-[12pt] font-bold">N° {numeroBon(m)}</div>
        </div>
      </header>
      <div className="mt-[3mm] h-[1.2mm]" style={{ background: "var(--degrade-gtv)" }} />

      {/* ---- Bandeau récapitulatif ---- */}
      <div className="mt-[3mm] grid grid-cols-4 border border-slate-400 text-center">
        {[
          ["Date de sortie", formatDateHeure(m.date_mouvement)],
          ["Retour prévu le", formatDateHeure(m.date_retour_prevue)],
          [rendu ? "Rendu le" : "Édité le", rendu ? formatDateHeure(m.date_retour_effective) : formatDateHeure(new Date().toISOString())],
        ].map(([label, valeur]) => (
          <div key={label} className="border-r border-slate-400 px-[2mm] py-[1.5mm]">
            <div className="text-[7.5pt] font-semibold uppercase tracking-wide text-slate-500">{label}</div>
            <div className="text-[10.5pt] font-bold">{valeur}</div>
          </div>
        ))}
        <div className="px-[2mm] py-[1.5mm]">
          <div className="text-[7.5pt] font-semibold uppercase tracking-wide text-slate-500">Statut</div>
          <div className="text-[10.5pt] font-bold uppercase" style={{ color: etat.couleur }}>
            {etat.libelle}
          </div>
        </div>
      </div>

      {/* ---- 1. Matériel ---- */}
      <Section numero={1} titre="Matériel prêté">
        <div className="flex gap-[3mm]">
          <div className="grid flex-1 grid-cols-2 [&>div]:-mb-px [&>div]:-mr-px">
            <Champ label="Référence">
              <span className="font-bold">{m.materiel_reference}</span>
            </Champ>
            <Champ label="État à la sortie">{libelleEtatSortie(m.etat_sortie)}</Champ>
            <Champ label="Désignation" colonnes={2}>
              {m.materiel_designation}
            </Champ>
          </div>
          {m.materiel_code_barre && (
            <div className="flex w-[50mm] shrink-0 items-center justify-center border border-slate-400 px-[2mm]">
              <CodeBarre valeur={m.materiel_code_barre} className="h-[17mm] w-full" hauteur={45} taillePolice={13} />
            </div>
          )}
        </div>
      </Section>

      {/* ---- 2. Emprunteur ---- */}
      <Section numero={2} titre="Emprunteur">
        <div className="grid grid-cols-3 [&>div]:-mb-px [&>div]:-mr-px">
          <Champ label="Nom et prénom">
            <span className="font-bold">{m.emprunteur_nom}</span>
          </Champ>
          <Champ label="Service">{m.emprunteur_service ?? "—"}</Champ>
          <Champ label="Téléphone">{m.emprunteur_telephone ?? "—"}</Champ>
        </div>
      </Section>

      {/* ---- 3. Prêt ---- */}
      <Section numero={3} titre="Conditions du prêt">
        <div className="grid grid-cols-3 [&>div]:-mb-px [&>div]:-mr-px">
          <Champ label="Motif" colonnes={2}>
            {m.motif ?? "—"}
          </Champ>
          <Champ label="Sortie validée par">{m.valide_par ?? "—"}</Champ>
          {/* Le champ remarque est remplacé par celui du retour : on ne l'affiche ici que pendant le prêt */}
          {!rendu && (
            <Champ label="Remarque à la sortie" colonnes={3}>
              {m.remarque ?? "—"}
            </Champ>
          )}
        </div>
        <p className="mt-[2.5mm] text-[8.5pt] text-slate-700">
          L'emprunteur reconnaît avoir reçu le matériel ci-dessus dans l'état indiqué. Il s'engage à le rapporter au
          magasin au plus tard à la date prévue, dans le même état. Toute perte, panne ou détérioration doit être
          signalée sans délai au service magasin.
        </p>
        <div className="mt-[3mm] flex gap-[4mm]">
          <Signature titre="Remis par (magasinier)" nom={m.valide_par} />
          <Signature titre="Reçu par (emprunteur)" nom={m.emprunteur_nom} />
        </div>
      </Section>

      {/* ---- Ligne de coupe ---- */}
      <div className="relative mt-[5mm] border-t-[0.3mm] border-dashed border-slate-500">
        <span className="absolute -top-[2.3mm] left-1/2 -translate-x-1/2 bg-white px-[2mm] text-[7.5pt] uppercase tracking-wider text-slate-500">
          Partie retour · {numeroBon(m)}
        </span>
      </div>

      {/* ---- 4. Retour ---- */}
      <Section numero={4} titre="Retour au magasin">
        <div className="grid grid-cols-3 [&>div]:-mb-px [&>div]:-mr-px">
          <Champ label="Rendu le">{rendu ? formatDateHeure(m.date_retour_effective) : ""}</Champ>
          <Champ label="Retard">{rendu ? (retard ? dureeLisible(retard) : "Aucun") : ""}</Champ>
          {/* Même règle que le serveur : bon état = disponible, sinon en réparation */}
          <Champ label="Suite donnée">{rendu ? (m.etat_retour === "bon" ? "Remis en stock" : "Envoyé en réparation") : ""}</Champ>
          <Champ label="État constaté au retour" colonnes={3}>
            <div className="pt-[0.5mm]">
              <Case cochee={m.etat_retour === "bon"} libelle="Bon état" />
              <Case cochee={m.etat_retour === "endommage"} libelle="Endommagé" />
              <Case cochee={m.etat_retour === "panne"} libelle="En panne" />
            </div>
          </Champ>
          <Champ label="Remarque au retour" colonnes={3}>
            <div className="min-h-[8mm]">{rendu && m.remarque ? m.remarque : ""}</div>
          </Champ>
        </div>
        <div className="mt-[3mm] flex gap-[4mm]">
          <Signature titre="Rendu par (emprunteur)" nom={m.emprunteur_nom} />
          <Signature titre="Reçu et vérifié par (magasin)" />
        </div>
      </Section>

      {/* ---- Pied ---- */}
      {/* Espace minimal, puis pied calé en bas de la feuille */}
      <div className="h-[4mm] shrink-0" />
      <footer className="mt-auto flex justify-between border-t border-slate-300 pt-[1.5mm] text-[7.5pt] text-slate-500">
        <span>Gabon Télévision · Service magasin · Document à conserver par le magasin</span>
        <span>
          {numeroBon(m)} · édité le {formatDateHeure(new Date().toISOString())}
        </span>
      </footer>
    </div>
  );
}

interface ImpressionProps {
  mouvement: Mouvement | null;
  onFermer: () => void;
}

/** Aperçu et impression du bon (A4). Le PDF s'obtient avec l'imprimante « Microsoft Print to PDF ». */
export function ImpressionBon({ mouvement, onFermer }: ImpressionProps) {
  return (
    <>
      <Modal
        ouvert={mouvement !== null}
        titre={mouvement ? `Bon n° ${numeroBon(mouvement)}` : "Bon"}
        onFermer={onFermer}
        largeur="lg"
        pied={
          <>
            <button type="button" className="btn-secondary" onClick={onFermer}>
              Fermer
            </button>
            <button type="button" className="btn-primary" onClick={() => window.print()}>
              <Printer className="h-4 w-4" /> Imprimer
            </button>
          </>
        }
      >
        {mouvement && (
          <div className="space-y-3">
            <div className="overflow-hidden rounded-lg bg-slate-100 p-4">
              {/* Aperçu fidèle : la feuille A4 imprimée, réduite à 55 % (210 × 296 mm → 115,5 × 162,8 mm) */}
              <div className="mx-auto shadow-md" style={{ width: "115.5mm", height: "162.8mm" }}>
                <div className="origin-top-left scale-[0.55]">
                  <FeuilleA4>
                    <BonMouvement mouvement={mouvement} />
                  </FeuilleA4>
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-500">
              Dans la fenêtre d'impression : format A4, échelle « Par défaut » (100 %), marges « Par défaut ». Pour un
              PDF, choisissez l'imprimante « Microsoft Print to PDF ».
            </p>
          </div>
        )}
      </Modal>
      {mouvement && (
        <ZoneImpression page={PAGE_A4_SANS_MARGE}>
          <FeuilleA4>
            <BonMouvement mouvement={mouvement} />
          </FeuilleA4>
        </ZoneImpression>
      )}
    </>
  );
}
