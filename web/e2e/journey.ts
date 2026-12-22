// Helpers the per-Locale journeys share (french-journey.spec.ts, urdu-journey.spec.ts).
import type { Page } from "@playwright/test";

import { expect } from "./api";

const RAW_KEY = /^[a-z]+(\.[a-zA-Z_]+)+$/;

/**
 * No visible text in `main` (or an open sheet) is a raw message key, and no visible button, link, heading,
 * label or legend is empty. An icon-only control counts as named by its aria-label.
 */
export async function noEmptyOrRawText(page: Page): Promise<void> {
  const bad = await page.evaluate((source) => {
    const rawKey = new RegExp(source);
    const found: string[] = [];
    for (const root of document.querySelectorAll("main, dialog[open]")) {
      const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const text = (node.textContent ?? "").trim();
        const element = node.parentElement;
        if (text !== "" && rawKey.test(text) && element?.checkVisibility()) found.push(`raw key: ${text}`);
        if (text !== "" && /\{[a-zA-Z_]+\}/.test(text) && element?.checkVisibility()) found.push(`placeholder: ${text}`);
      }
      for (const element of root.querySelectorAll<HTMLElement>("button, a[href], h1, h2, h3, legend, label")) {
        if (!element.checkVisibility()) continue;
        const named = (element.textContent ?? "").trim() !== "" || (element.getAttribute("aria-label") ?? "").trim() !== "" || element.hasAttribute("aria-labelledby");
        if (!named) found.push(`empty <${element.tagName.toLowerCase()}>`);
      }
    }
    return found;
  }, RAW_KEY.source);
  expect(bad).toEqual([]);
}
