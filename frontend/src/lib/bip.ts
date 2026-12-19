/** Bip court de confirmation (douchette) ; grave et double en cas d'erreur. */
export function bip(succes: boolean): void {
  try {
    const ctx = new AudioContext();
    const jouer = (debut: number, frequence: number) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.value = frequence;
      gain.gain.value = 0.08;
      osc.connect(gain).connect(ctx.destination);
      osc.start(ctx.currentTime + debut);
      osc.stop(ctx.currentTime + debut + 0.09);
    };
    if (succes) jouer(0, 1320);
    else {
      jouer(0, 330);
      jouer(0.14, 330);
    }
    window.setTimeout(() => void ctx.close(), 600);
  } catch {
    // audio indisponible : pas de bip
  }
}
