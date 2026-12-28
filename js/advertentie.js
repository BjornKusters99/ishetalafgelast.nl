// Advertentieblok onder de uitslag. Staat uit. Stappen en voorwaarden: docs/ADVERTENTIES.md.
//
// stand "uit":     er gebeurt niets.
// stand "sponsor": eigen tekst en/of een afbeelding uit /img/, met een https-link. Geen extern script, geen cookie.
// stand "netwerk": bewust niet gebouwd; toont niets.
export const ADVERTENTIE = {
  stand: "uit",
  tekst: "",
  afbeelding: "", // bijv. "/img/sponsor-naam.webp"
  alt: "",        // wat er op de afbeelding staat
  link: "",       // bijv. "https://voorbeeld.nl/"
};

/** De te tonen advertentie, of null als het blok dicht blijft. */
export function advertentie(config) {
  if (config?.stand !== "sponsor") return null;
  const tekst = String(config.tekst || "").trim();
  const afbeelding = /^\/img\/[a-z0-9-]+\.(?:webp|png|jpg)$/.test(config.afbeelding || "") ? config.afbeelding : "";
  const link = String(config.link || "");
  if (!/^https:\/\/[^/\s]+/.test(link) || !(tekst || afbeelding)) return null;
  return { tekst, afbeelding, alt: String(config.alt || "").trim(), link };
}

/** Zet het blok direct na het element `na`. */
export function toonAdvertentie(na, config = ADVERTENTIE) {
  const ad = advertentie(config);
  if (!ad || !na) return;
  const blok = document.createElement("aside");
  blok.className = "advertentie";
  blok.setAttribute("aria-label", "Advertentie");
  const label = document.createElement("p");
  label.textContent = "Advertentie";
  const link = document.createElement("a");
  Object.assign(link, { href: ad.link, target: "_blank", rel: "sponsored noopener" });
  if (ad.afbeelding) {
    const img = document.createElement("img");
    Object.assign(img, { src: ad.afbeelding, alt: ad.tekst ? "" : ad.alt || "Advertentie van de sponsor" });
    link.append(img);
  }
  if (ad.tekst) link.append(ad.tekst);
  blok.append(label, link);
  na.after(blok);
}
