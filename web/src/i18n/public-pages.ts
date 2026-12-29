export { publicText } from "./public-pages.generated.ts";

/** A run of legal text: plain, or a link whose text is the link label. */
export type LegalPart = string | { href: string; text: string };

export type LegalBlock =
  | { kind: "h2" | "h3" | "p"; parts: LegalPart[] }
  | { kind: "ul"; items: LegalPart[][] };

/**
 * The text of the public pages. Server components only: it is kept out of messages.ts so
 * the client chunks of the private pages do not carry it.
 */
export type PublicPageText = {
  landing: {
    metaTitle: string; metaDescription: string; eyebrow: string; heading: string; lede: string; cta: string; secondary: string; note: string;
    howHeading: string; steps: { title: string; body: string }[];
    coverageHeading: string; coverage: { title: string; body: string }[];
    disclaimerHeading: string; disclaimer: string; finalHeading: string; finalBody: string;
  };
  about: {
    metaTitle: string; metaDescription: string; heading: string; history: string[];
    todayHeading: string; todayItems: string[]; limitsHeading: string; limitsBody: string;
    promiseHeading: string; promiseBody: string; contributeHeading: string; contributeBody: string; githubLabel: string;
  };
  faq: { heading: string; items: { q: string; a: string }[] };
  terms: { title: string; metaDescription: string; blocks: LegalBlock[] };
  privacy: { title: string; metaDescription: string; blocks: LegalBlock[] };
  /** The page that explains the public API and MCP server, `/{locale}/api/`. */
  api: {
    metaTitle: string; metaDescription: string; heading: string; intro: string;
    openapiHeading: string; openapiBody: string; openapiLink: string;
    mcpHeading: string; mcpBody: string; mcpUrlLabel: string; mcpProtocol: string; mcpToolsIntro: string;
    toolCalculate: string; toolRelationships: string; toolBases: string; mcpKeyBody: string; keyHeaderLabel: string;
    examplesHeading: string; exampleCalculate: string; exampleRelationships: string; exampleMcp: string;
    limitHeading: string; limitValue: string; limitUnknown: string;
    termsHeading: string; terms: string[];
    keyHeading: string; keyBody: string; keyHow: string;
    copy: string; copyName: string; copied: string; copyFailed: string;
  };
};
