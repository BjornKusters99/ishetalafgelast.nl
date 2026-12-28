// Proefpagina, alleen lokaal: proef/ staat niet in de publicatiebuild (tools/build_site.py).
// Vul hier later de betaallink in (https). Leeg = de knop staat uit.
const BETAALLINK = "";

// Verzonnen voorbeelden: vaknummer (0-39) en teamnaam.
const TEAMS = {
  1: "DVO 5", 4: "SDO 7", 8: "VVO 3", 11: "ODI 4", 14: "DSS 6", 19: "WVV 8",
  22: "EMM 2", 27: "HSC 9", 29: "DTS 35+1", 33: "Zwaluwen 10", 38: "Fortis VR2",
};
const STICKERS = {
  droog: ["05-veld-is-prima", "Henk: het veld is prima."],
  modder: ["02-twijfel", "Henk: twijfel."],
  vorst: ["06-bevroren", "Henk: bevroren."],
  sneeuw: ["01-afgelast", "Henk: afgelast."],
};

const veld = document.querySelector("#veld");
for (let i = 0; i < 40; i++) {
  const vak = document.createElement("li");
  if (TEAMS[i]) {
    const naam = document.createElement("span");
    naam.textContent = TEAMS[i];
    vak.append(naam);
  } else {
    vak.setAttribute("aria-label", "Vrij vakje");
  }
  veld.append(vak);
}

const henk = document.querySelector("#henk");
for (const radio of document.querySelectorAll('input[name="staat"]')) {
  radio.addEventListener("change", () => {
    veld.dataset.staat = radio.value;
    const [sticker, alt] = STICKERS[radio.value];
    henk.src = `/img/stickers/${sticker}.webp`;
    henk.alt = alt;
  });
}

const koop = document.querySelector("#koop");
const open = BETAALLINK.startsWith("https://");
const knop = document.createElement(open ? "a" : "button");
knop.className = "btn-plank";
knop.textContent = "Koop een graszode";
if (open) Object.assign(knop, { href: BETAALLINK, rel: "noopener" });
else Object.assign(knop, { type: "button", disabled: true });
koop.append(knop);
if (!open) {
  const uit = document.createElement("small");
  uit.textContent = "Betalen kan nog niet: er is nog geen betaallink.";
  koop.append(uit);
}
