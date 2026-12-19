import { useEffect, useRef, useState } from "react";
import JsBarcode from "jsbarcode";
import { estEan13 } from "@/lib/codeBarre";

interface Props {
  valeur: string;
  className?: string;
  /** Hauteur des barres (unités internes, le SVG est ensuite mis à l'échelle). */
  hauteur?: number;
  taillePolice?: number;
}

/** Code-barre en SVG : EAN-13 si le code est un EAN valide, Code 128 sinon. */
export function CodeBarre({ valeur, className = "", hauteur = 60, taillePolice = 16 }: Props) {
  const svg = useRef<SVGSVGElement>(null);
  const [erreur, setErreur] = useState(false);

  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    try {
      JsBarcode(el, valeur, {
        format: estEan13(valeur) ? "EAN13" : "CODE128",
        height: hauteur,
        width: 2,
        margin: 0,
        fontSize: taillePolice,
        textMargin: 1,
        displayValue: true,
        background: "#ffffff",
        lineColor: "#000000",
      });
      // Rend le SVG extensible : la taille est fixée par le CSS du conteneur
      const l = el.getAttribute("width");
      const h = el.getAttribute("height");
      if (l && h) {
        el.setAttribute("viewBox", `0 0 ${parseFloat(l)} ${parseFloat(h)}`);
        el.removeAttribute("width");
        el.removeAttribute("height");
        el.setAttribute("preserveAspectRatio", "xMidYMid meet");
      }
      setErreur(false);
    } catch {
      setErreur(true);
    }
  }, [valeur, hauteur, taillePolice]);

  if (erreur) {
    return <div className={`text-center text-xs text-red-600 ${className}`}>Code-barre non imprimable : « {valeur} »</div>;
  }
  return <svg ref={svg} className={className} role="img" aria-label={`Code-barre ${valeur}`} />;
}
