/** Images fournies par Gabon Télévision (dossier public/images, servies localement). */
const DOSSIER = `${import.meta.env.BASE_URL}images/`;

export const IMAGES_GTV = {
  logo: `${DOSSIER}Logo_GabonTV.png`,
  plateau: `${DOSSIER}login_page.jpg`,
  siege: `${DOSSIER}Gabon-TV.jpg`,
} as const;

/**
 * Logo GTV sur un cartouche blanc coupé en biais à droite (rappel de la pointe du logo).
 * Le cartouche garde le logo lisible sur les fonds bleu foncé.
 */
export function CartoucheLogo({ taille = "md" }: { taille?: "sm" | "md" | "lg" }) {
  const dimensions = {
    sm: "h-9 w-12 pl-1.5 pr-3",
    md: "h-11 w-14 pl-2 pr-3.5",
    lg: "h-20 w-28 pl-3 pr-6",
  }[taille];
  return (
    <div className={`coupe-biais flex shrink-0 items-center bg-white ${dimensions}`}>
      <img src={IMAGES_GTV.logo} alt="Gabon Télévision" className="h-full w-full object-contain py-1" draggable={false} />
    </div>
  );
}
