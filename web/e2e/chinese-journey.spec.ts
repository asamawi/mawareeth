// Story 19.4: the Simplified Chinese journey; the steps are in locale-journey.ts.
import { localeJourney } from "./locale-journey";

localeJourney({
  code: "zh",
  ownName: "简体中文",
  languageTag: "zh-Hans",
  pairs: [["妻子", "زوجة"], ["儿子", "ابن"], ["女儿", "بنت"]],
  characters: "遗赠嘱裔斐仪",
  catalogCharacters: "遗赠嘱斐仪",
  font: "Noto Sans SC",
  parentheses: ["（", "）"],
  outsideParentheses: true,
  noSynthesis: true,
});
