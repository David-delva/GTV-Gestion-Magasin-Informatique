/** Vrai si le code est un EAN-13 avec chiffre de contrôle correct. */
export function estEan13(code: string): boolean {
  if (!/^\d{13}$/.test(code)) return false;
  const somme = code
    .slice(0, 12)
    .split("")
    .reduce((total, c, i) => total + Number(c) * (i % 2 ? 3 : 1), 0);
  return (10 - (somme % 10)) % 10 === Number(code[12]);
}
