// Story 19.2: the Spanish journey; the steps are in locale-journey.ts.
import { localeJourney } from "./locale-journey";

localeJourney({
  code: "es",
  ownName: "Español",
  languageTag: "es",
  pairs: [["Esposa", "زوجة"], ["Hijo", "ابن"], ["Hija", "بنت"]],
  characters: "áéíóúüñÑ¿¡",
  // ü, Ñ and ¡ are in no Spanish catalog text.
  catalogCharacters: "áéíóúñ¿",
});
