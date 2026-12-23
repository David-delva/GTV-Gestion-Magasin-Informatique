import type { Config } from "tailwindcss";

/** Lie une teinte Tailwind à un token primitif de src/index.css (canaux RVB, opacité gérée). */
const teinte = (nom: string, niveaux: (number | string)[]) =>
  Object.fromEntries(niveaux.map((n) => [n, `rgb(var(--p-${nom}-${n}) / <alpha-value>)`]));

const ECHELLE = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950];

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      screens: {
        // Grand écran de bureau (1920 px) : indicateurs sur une seule rangée
        large: "1600px",
        // Tableaux de bord ajustés à la fenêtre (sans défilement de page) quand l'écran le permet
        tb: { raw: "(min-width: 1280px) and (min-height: 700px)" },
      },
      colors: {
        // Bleu GTV (logo) : les classes brand-* existantes suivent la charte
        brand: teinte("bleu", ECHELLE),
        // Gris bleutés « encre » à la place des gris neutres
        slate: teinte("encre", ECHELLE),
        ciel: teinte("ciel", [100, 300, 400, 500]),
        direct: teinte("direct", [50, 100, 500, 600, 700]),
      },
      fontFamily: {
        sans: ["var(--police-texte)"],
        display: ["var(--police-titre)"],
      },
      borderRadius: {
        md: "var(--rayon-controle)",
        lg: "var(--rayon-controle)",
        xl: "var(--rayon-carte)",
        "2xl": "var(--rayon-carte)",
      },
    },
  },
  plugins: [],
} satisfies Config;
