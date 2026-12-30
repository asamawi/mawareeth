// Story 19.1: the German journey; the steps are in locale-journey.ts.
import { localeJourney } from "./locale-journey";

localeJourney({
  code: "de",
  ownName: "Deutsch",
  languageTag: "de",
  pairs: [["Ehefrau", "زوجة"], ["Sohn", "ابن"], ["Tochter", "بنت"]],
  characters: "äöüÄÖÜß",
  catalogCharacters: "äöüÄÖÜß",
});
