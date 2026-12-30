import assert from "node:assert/strict";
import { test } from "node:test";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";

import { installDom, teardownDom } from "@/test/dom";
import { languageTag } from "@/i18n/locale";
import { locales, messages } from "@/i18n/messages";
import { publicText } from "@/i18n/public-pages";
import { withNotices } from "@/test/notices";

import AboutPage, { generateMetadata as aboutMetadata } from "./about/page.tsx";
import { LandingRedirect } from "./landing-redirect.tsx";
import LandingPage, { generateMetadata as landingMetadata } from "./page.tsx";
import PrivacyPage, { generateMetadata as privacyMetadata } from "./privacy/page.tsx";
import { SiteFooter } from "./site-footer.tsx";
import { versionMarkup } from "../../../scripts/app-version.mjs";
import TermsPage, { generateMetadata as termsMetadata } from "./terms/page.tsx";

const params = (locale: string) => ({ params: Promise.resolve({ locale }) });

async function html(page: (props: { params: Promise<{ locale: string }> }) => Promise<React.ReactElement>, locale: string) {
  return renderToStaticMarkup(await page(params(locale)));
}

test("landing metadata is indexable with canonical, hreflang and x-default", async () => {
  const metadata = await landingMetadata(params("en"));
  assert.deepEqual(metadata.robots, { index: true, follow: true });
  assert.equal(metadata.title, publicText.en.landing.metaTitle);
  assert.equal(metadata.description, publicText.en.landing.metaDescription);
  assert.equal(metadata.alternates?.canonical, "https://www.mawareeth.com/en/");
  assert.deepEqual(metadata.alternates?.languages, {
    ar: "https://www.mawareeth.com/ar/",
    en: "https://www.mawareeth.com/en/",
    fr: "https://www.mawareeth.com/fr/",
    ur: "https://www.mawareeth.com/ur/",
    hi: "https://www.mawareeth.com/hi/",
    id: "https://www.mawareeth.com/id/",
    ms: "https://www.mawareeth.com/ms/",
    tr: "https://www.mawareeth.com/tr/",
    de: "https://www.mawareeth.com/de/",
    es: "https://www.mawareeth.com/es/",
    it: "https://www.mawareeth.com/it/",
    "zh-Hans": "https://www.mawareeth.com/zh/",
    "x-default": "https://www.mawareeth.com/",
  });
});

test("about, terms and privacy are indexable with their own canonical URLs", async () => {
  for (const [page, metadataOf] of [["about", aboutMetadata], ["terms", termsMetadata], ["privacy", privacyMetadata]] as const) {
    for (const locale of locales) {
      const metadata = await metadataOf(params(locale));
      assert.deepEqual(metadata.robots, { index: true, follow: true });
      assert.equal(metadata.alternates?.canonical, `https://www.mawareeth.com/${locale}/${page}/`);
      const languages = metadata.alternates?.languages as Record<string, string>;
      assert.equal(languages["x-default"], `https://www.mawareeth.com/en/${page}/`);
      for (const other of locales) assert.equal(languages[languageTag(other)], `https://www.mawareeth.com/${other}/${page}/`);
    }
  }
});

test("the landing page has one h1, the CTA to the interview, the visible FAQ and parseable JSON-LD", async () => {
  for (const locale of locales) {
    const markup = await html(LandingPage, locale);
    assert.equal(markup.match(/<h1\b/g)?.length, 1);
    assert.ok(markup.includes(`href="/${locale}/interview/"`));
    for (const item of publicText[locale].faq.items) {
      assert.ok(markup.includes(item.q.replace(/'/g, "&#x27;")) || markup.includes(item.q), item.q);
    }
    assert.ok(markup.includes(publicText[locale].landing.disclaimer.replace(/'/g, "&#x27;")), locale);
    const open = '<script type="application/ld+json">';
    const start = markup.indexOf(open) + open.length;
    const script = markup.slice(start, markup.indexOf("</script>", start));
    assert.ok(script);
    const data = JSON.parse(script.replace(/&quot;/g, '"').replace(/&#x27;/g, "'"));
    assert.equal(data["@graph"].length, 3);
    assert.ok(!script.includes("<"));
  }
});

test("a locale outside ar, en and fr is not found", async () => {
  await assert.rejects(LandingPage(params("nl")), { message: "notFound" });
});

test("terms and privacy keep every source block and the about page has its sections", async () => {
  for (const locale of locales) {
    const terms = await html(TermsPage, locale);
    assert.ok(terms.includes(publicText[locale].terms.title));
    assert.equal(terms.match(/<p>/g)?.length, publicText[locale].terms.blocks.filter((block) => block.kind === "p").length);
    const privacy = await html(PrivacyPage, locale);
    assert.equal(privacy.match(/<h2\b/g)?.length, publicText[locale].privacy.blocks.filter((block) => block.kind === "h2").length);
    const about = await html(AboutPage, locale);
    assert.ok(about.replace(/&#x27;/g, "'").includes(publicText[locale].about.limitsBody));
  }
});

test("the footer links to about, terms and privacy in each language", () => {
  for (const locale of locales) {
    const markup = renderToStaticMarkup(<SiteFooter locale={locale} footer={messages[locale].footer} />);
    for (const page of ["about", "api", "terms", "privacy"]) assert.ok(markup.includes(`href="/${locale}/${page}/"`), `${locale}/${page}`);
    assert.ok(markup.includes(messages[locale].footer.note));
  }
});

test("the footer shows the release version it is given, in each language", () => {
  for (const locale of locales) {
    const markup = renderToStaticMarkup(<SiteFooter locale={locale} footer={messages[locale].footer} version="3.0.16" />);
    assert.ok(markup.includes(versionMarkup("3.0.16")), locale);
  }
  const without = renderToStaticMarkup(<SiteFooter locale="ar" footer={messages.ar.footer} />);
  assert.ok(!without.includes("data-app-version"));
});

const nativeFetch = globalThis.fetch;

async function visit(authenticated: boolean | "failed") {
  const dom = installDom("https://localhost/en/");
  const replaced: string[] = [];
  window.location.replace = (target: string | URL) => { replaced.push(String(target)); };
  globalThis.fetch = async () => {
    if (authenticated === "failed") throw new Error("offline");
    return new Response(JSON.stringify({ authenticated }));
  };
  const node = document.createElement("div");
  document.body.append(node);
  const root = createRoot(node);
  await act(async () => { root.render(<LandingRedirect locale="en" />); });
  await act(async () => { await new Promise<void>((resolve) => setTimeout(resolve, 20)); });
  await act(async () => root.unmount());
  await teardownDom(dom);
  globalThis.fetch = nativeFetch;
  return replaced;
}

test("a signed-in visitor on the landing page is sent to My saved cases", async () => {
  assert.deepEqual(await visit(true), ["/en/cases/"]);
});

test("anonymous visitors and failed checks stay on the landing page", async () => {
  assert.deepEqual(await visit(false), []);
  assert.deepEqual(await visit("failed"), []);
});

const GITHUB = "https://github.com/asamawi/mawareeth";
const oldMeta = {
  ar: { terms: "الأحكام والشروط الخاصة باستخدام موقع Mawareeth.com.", privacy: "كيف يجمع موقع Mawareeth.com المعلومات ويستخدمها، وملفات تعريف الارتباط، وحقوقك في حماية بياناتك." },
  en: { terms: "The terms and conditions for using Mawareeth.com.", privacy: "How Mawareeth.com collects and uses information, cookies and your data protection rights." },
  fr: { terms: "Les termes et conditions d’utilisation de Mawareeth.com.", privacy: "Comment Mawareeth.com collecte et utilise les informations, les cookies et vos droits en matière de protection des données." },
  ur: { terms: "Mawareeth.com کے استعمال کی شرائط و ضوابط۔", privacy: "Mawareeth.com معلومات اور کوکیز کیسے جمع اور استعمال کرتا ہے، اور آپ کے ڈیٹا کے تحفظ کے حقوق۔" },
  hi: { terms: "Mawareeth.com के इस्तेमाल के नियम और शर्तें।", privacy: "Mawareeth.com जानकारी और कुकीज़ कैसे इकट्ठा और इस्तेमाल करता है, और आपके डेटा सुरक्षा के अधिकार।" },
  id: { terms: "Syarat dan ketentuan penggunaan Mawareeth.com.", privacy: "Cara Mawareeth.com mengumpulkan dan menggunakan informasi, kuki, dan hak perlindungan data Anda." },
  ms: { terms: "Terma dan syarat penggunaan Mawareeth.com.", privacy: "Cara Mawareeth.com mengumpul dan menggunakan maklumat, kuki dan hak perlindungan data anda." },
  tr: { terms: "Mawareeth.com kullanımına ilişkin şartlar ve koşullar.", privacy: "Mawareeth.com bilgileri ve çerezleri nasıl toplar ve kullanır, ve veri koruma haklarınız." },
  de: { terms: "Die Nutzungsbedingungen für Mawareeth.com.", privacy: "Wie Mawareeth.com Informationen erhebt und verwendet, Cookies und Ihre Datenschutzrechte." },
  es: { terms: "Los términos y condiciones de uso de Mawareeth.com.", privacy: "Cómo Mawareeth.com recoge y usa la información, las cookies y sus derechos de protección de datos." },
  it: { terms: "I termini e le condizioni d'uso di Mawareeth.com.", privacy: "Come Mawareeth.com raccoglie e usa le informazioni, i cookie e i Suoi diritti di protezione dei dati." },
  zh: { terms: "Mawareeth.com的使用条款和条件。", privacy: "Mawareeth.com如何收集和使用信息、Cookie，以及您的数据保护权利。" },
} as const;

function legalText(blocks: (typeof publicText)["en"]["terms"]["blocks"]) {
  const part = (p: string | { href: string; text: string }) => (typeof p === "string" ? p : `${p.text} ${p.href}`);
  return blocks.map((b) => (b.kind === "ul" ? b.items.map((i) => i.map(part).join("")).join("\n") : b.parts.map(part).join(""))).join("\n");
}

test("terms state the AGPL-3.0 licence with the GitHub link and drop the old claims", () => {
  for (const locale of locales) {
    const { blocks } = publicText[locale].terms;
    const text = legalText(blocks);
    assert.ok(text.includes("AGPL-3.0"), locale);
    assert.ok(blocks.some((b) => b.kind === "p" && b.parts.some((p) => typeof p !== "string" && p.href === GITHUB)), locale);
    for (const banned of ["webste", "intellectual property rights are reserved", "republish", "iFrame", "Company", "Client", "droits de propriété intellectuelle", "republier", "حقوق الملكية الفكرية"]) {
      assert.ok(!text.includes(banned), `${locale}: ${banned}`);
    }
  }
});

test("the legal pages drop the old advertising boilerplate; privacy only names Google Analytics to say it is not used", () => {
  for (const locale of locales) {
    for (const page of ["terms", "privacy"] as const) {
      const text = legalText(publicText[locale][page].blocks);
      for (const banned of ["webste", "Google Ads", "DoubleClick", "Google AdSense", "Web Beacons"]) {
        assert.ok(!text.includes(banned), `${locale}/${page}: ${banned}`);
      }
    }
    const terms = legalText(publicText[locale].terms.blocks);
    for (const banned of ["Google", "advertis", "publicit", "إعلان"]) assert.ok(!terms.includes(banned), `${locale}/terms: ${banned}`);
    assert.ok(legalText(publicText[locale].privacy.blocks).split("Google").length === 2, locale);
    assert.ok(legalText(publicText[locale].privacy.blocks).includes("Google Analytics"), locale);
  }
});

test("privacy names Cloudflare Web Analytics, 24 hours and the rights section, and calls no feature planned", () => {
  for (const locale of locales) {
    const { blocks } = publicText[locale].privacy;
    const text = legalText(blocks);
    assert.ok(text.includes("Cloudflare Web Analytics"), locale);
    assert.ok({ ar: /24 ساعة/, en: /24 hours/, fr: /24 heures/, ur: /24 گھنٹے/, hi: /24 घंटे/, id: /24 jam/, ms: /24 jam/, tr: /24 saat/, de: /24 Stunden/, es: /24 horas/, it: /24 ore/, zh: /24小时/ }[locale].test(text), `${locale}: 24 hours`);
    const headings = blocks.filter((b) => b.kind === "h2").map((b) => (b as { parts: string[] }).parts[0]);
    // Tickets, the API and prefilled links all exist now.
    const planned = { ar: "ميزات مخطَّطة", en: "Planned features", fr: "Fonctions prévues", ur: "منصوبہ بند سہولیات", hi: "प्रस्तावित सुविधाएँ", id: "Fitur yang direncanakan", ms: "Ciri yang dirancang", tr: "Planlanan özellikler", de: "Geplante Funktionen", es: "Funciones previstas", it: "Funzioni previste", zh: "计划中的功能" }[locale];
    assert.ok(!headings.includes(planned), locale);
    assert.ok({ ar: /12 شهرًا/, en: /12 months/, fr: /12 mois/, ur: /12 ماہ/, hi: /12 महीने/, id: /12 bulan/, ms: /12 bulan/, tr: /12 ay/, de: /12 Monate/, es: /12 meses/, it: /12 mesi/, zh: /12个月/ }[locale].test(text), `${locale}: 12 months`);
    assert.ok({ ar: /30 يومًا/, en: /30 days/, fr: /30 jours/, ur: /30 دن/, hi: /30 दिन/, id: /30 hari/, ms: /30 hari/, tr: /30 gün/, de: /30 Tagen?/, es: /30 días/, it: /30 giorni/, zh: /30天/ }[locale].test(text), `${locale}: 30 days`);
    const rights = { ar: "حقوق الأسر التي تُدخل بياناتها", en: "Rights of the families whose information is entered", fr: "Droits des familles dont les informations sont saisies", ur: "ان خاندانوں کے حقوق جن کی معلومات درج کی جاتی ہیں", hi: "उन परिवारों के अधिकार जिनकी जानकारी भरी जाती है", id: "Hak keluarga yang informasinya dimasukkan", ms: "Hak keluarga yang maklumatnya dimasukkan", tr: "Bilgileri girilen ailelerin hakları", de: "Rechte der Familien, deren Daten eingegeben werden", es: "Derechos de las familias cuya información se introduce", it: "Diritti delle famiglie le cui informazioni vengono inserite", zh: "信息被输入的家庭的权利" }[locale];
    assert.ok(headings.includes(rights), `${locale}: rights section`);
    assert.ok({ ar: /المتوفى/, en: /the Deceased/, fr: /personne décédée/, ur: /مرحوم/, hi: /मृतक/, id: /pewaris/, ms: /si mati/, tr: /miras bırakan/, de: /verstorbene Person/, es: /persona fallecida/, it: /persona defunta/, zh: /被继承人/ }[locale].test(text), `${locale}: Deceased`);
    assert.ok(!/AD-22/.test(text), locale);
  }
});

test("terms and privacy meta descriptions are corrected in every language", async () => {
  for (const locale of locales) {
    for (const [page, metadataOf] of [["terms", termsMetadata], ["privacy", privacyMetadata]] as const) {
      const description = publicText[locale][page].metaDescription;
      assert.ok(description.length > 0);
      assert.notEqual(description, oldMeta[locale][page]);
      assert.equal((await metadataOf(params(locale))).description, description);
    }
  }
});

test("no public page mentions the Ja'fari school", async () => {
  const { terms } = await import("@/i18n/terms.generated");
  const jafari = /ja.?fari|jafarite|جعفري/i;
  for (const locale of locales) {
    assert.doesNotMatch(JSON.stringify(publicText[locale]), jafari, locale);
    const ownName = terms[locale]["school.jafari"].toLowerCase();
    assert.ok(!JSON.stringify(publicText[locale]).toLowerCase().includes(ownName), `${locale}: ${ownName}`);
  }
});

test("the footer shows the Locale Beta pill and note only for an unreviewed Locale, with no hide control", async () => {
  const { localeConfig } = await import("@/i18n/catalog.generated");
  const { terms } = await import("@/i18n/terms.generated");
  for (const locale of locales) {
    const hasBeta = renderToStaticMarkup(withNotices(<SiteFooter locale={locale} footer={messages[locale].footer} />, locale)).includes('data-notice="locale_beta"');
    assert.equal(hasBeta, localeConfig[locale].review === "pending", locale);
  }
  const config = localeConfig.en as { review: string };
  const real = config.review;
  config.review = "pending";
  try {
    const markup = renderToStaticMarkup(withNotices(<SiteFooter locale="en" footer={messages.en.footer} />));
    assert.ok(markup.includes('data-notice="locale_beta"'));
    assert.ok(markup.includes(terms.en["basis.beta"]) && markup.includes(terms.en["notice.locale_beta"]));
    assert.ok(!markup.includes("<button"));
  } finally { config.review = real; }
});
