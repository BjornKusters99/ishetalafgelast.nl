import assert from "node:assert/strict";
import test from "node:test";
import { ADVERTENTIE, advertentie } from "../js/advertentie.js";

const sponsor = { stand: "sponsor", tekst: "Sportzaak Voorbeeld", link: "https://voorbeeld.nl/" };

test("het advertentieblok staat standaard uit", () => {
  assert.equal(ADVERTENTIE.stand, "uit");
  assert.equal(advertentie(ADVERTENTIE), null);
});

test("sponsor vraagt een https-link en tekst of eigen afbeelding", () => {
  assert.equal(advertentie(sponsor).tekst, "Sportzaak Voorbeeld");
  assert.equal(advertentie({ ...sponsor, link: "javascript:alert(1)" }), null);
  assert.equal(advertentie({ ...sponsor, tekst: "" }), null);
  assert.equal(advertentie({ ...sponsor, tekst: "", afbeelding: "https://elders.nl/a.png" }), null);
  assert.ok(advertentie({ ...sponsor, tekst: "", afbeelding: "/img/sponsor.webp" }));
});

test("de netwerkstand is niet gebouwd", () => {
  assert.equal(advertentie({ ...sponsor, stand: "netwerk" }), null);
});
