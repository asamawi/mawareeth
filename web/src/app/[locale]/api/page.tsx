import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { isLocale, messages } from "@/i18n/messages";
import { apiKeyRequestPath } from "@/i18n/paths";
import { publicText } from "@/i18n/public-pages";
import { SITE_URL } from "@/seo/site";

import { focusRing, secondaryButton, sectionClass } from "../ui";
import { CodeBlock } from "./code-block";
import examples from "./examples.json" with { type: "json" };
import { FreeLimit } from "./free-limit";
import { RetryNotice } from "./retry-notice";

const API_PATH = "/api/public/v1/";
const API_URL = `${SITE_URL}${API_PATH}`;
const KEY_HEADER = "Authorization: Bearer <key>";

/** A curl command that posts `body` as it is in examples.json. */
function curlPost(path: string, headers: Record<string, string>, body: unknown): string {
  return [
    `curl "${API_URL}${path}"`,
    ...Object.entries(headers).map(([name, value]) => `  -H "${name}: ${value}"`),
    `  --data '${JSON.stringify(body, null, 2)}'`,
  ].join(" \\\n");
}

const calculateExample = curlPost(examples.calculate.path, { "Content-Type": "application/json" }, examples.calculate.body);
const relationshipsExample = `curl "${API_URL}${examples.relationships.path}"`;
const mcpExample = curlPost(examples.mcp.path, examples.mcp.headers, examples.mcp.body);

/** The template with each `{name}` replaced by its element. */
function withParts(template: string, parts: Record<string, ReactNode>): ReactNode[] {
  return template.split(/\{(\w+)\}/).map((piece, index) => <span key={index}>{index % 2 ? parts[piece] : piece}</span>);
}

/** Left-to-right text inside a sentence that may run right to left. */
function Literal({ children }: { children: string }) {
  return <code dir="ltr" translate="no" className="break-words">{children}</code>;
}

const headingClass = "text-2xl font-semibold";

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  const text = publicText[locale].api;
  // Not an indexable page: robots stays the layout's noindex.
  return { title: text.metaTitle, description: text.metaDescription };
}

export default async function ApiPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const text = publicText[locale].api;
  const { contact } = messages[locale];
  const copyText = { copy: text.copy, copyName: text.copyName, copied: text.copied, copyFailed: text.copyFailed };
  // Each revision stays left to right; the separators are the Locale's.
  const revisions = new Intl.ListFormat(locale).formatToParts(examples.mcp.revisions).map((part, index) =>
    part.type === "element" ? <bdi key={index} dir="ltr" className="whitespace-nowrap">{part.value}</bdi> : part.value);
  const tools = [
    ["calculate_inheritance", text.toolCalculate],
    ["list_relationships", text.toolRelationships],
    ["list_bases", text.toolBases],
  ];

  return (
    <main className={`${sectionClass} max-w-3xl`}>
      <h1 className="text-3xl font-semibold md:text-4xl">{text.heading}</h1>
      <p className="mt-4 leading-relaxed">{text.intro}</p>
      <RetryNotice locale={locale} retryAt={contact.retryAt} requestKey={contact.requestApiKey} />

      <div className="mt-8 flex flex-col gap-10 leading-relaxed">
        <section className="flex flex-col gap-4">
          <h2 className={headingClass}>{text.openapiHeading}</h2>
          <p>{text.openapiBody}</p>
          {/* A plain link: the page itself never requests the public API, which would count against the limit. */}
          <p>
            <a href={`${API_PATH}openapi.json`} className={`rounded underline underline-offset-4 ${focusRing}`}>{text.openapiLink}</a>
          </p>
        </section>

        <section className="flex flex-col gap-4">
          <h2 className={headingClass}>{text.mcpHeading}</h2>
          <p>{text.mcpBody}</p>
          <CodeBlock title={text.mcpUrlLabel} code={`${API_URL}${examples.mcp.path}`} text={copyText} />
          <p>{withParts(text.mcpProtocol, { revisions })}</p>
          <p>{text.mcpToolsIntro}</p>
          <ul className="list-disc space-y-2 ps-6">
            {tools.map(([name, what]) => (
              <li key={name}>
                <Literal>{name}</Literal> – {what}
              </li>
            ))}
          </ul>
          <p>{text.mcpKeyBody}</p>
          <CodeBlock title={text.keyHeaderLabel} code={KEY_HEADER} text={copyText} />
        </section>

        <section className="flex flex-col gap-4">
          <h2 className={headingClass}>{text.examplesHeading}</h2>
          <CodeBlock title={text.exampleCalculate} code={calculateExample} text={copyText} />
          <CodeBlock title={text.exampleRelationships} code={relationshipsExample} text={copyText} />
          <CodeBlock title={text.exampleMcp} code={mcpExample} text={copyText} />
        </section>

        <section className="flex flex-col gap-4">
          <h2 className={headingClass}>{text.limitHeading}</h2>
          <FreeLimit locale={locale} value={text.limitValue} unknown={text.limitUnknown} />
        </section>

        <section className="flex flex-col gap-4">
          <h2 className={headingClass}>{text.termsHeading}</h2>
          <ul className="list-disc space-y-2 ps-6">
            {text.terms.map((term) => <li key={term}>{term}</li>)}
          </ul>
        </section>

        <section className="flex flex-col items-start gap-4">
          <h2 className={headingClass}>{text.keyHeading}</h2>
          <p>{withParts(text.keyBody, { header: <Literal>{KEY_HEADER}</Literal>, status: <bdi dir="ltr">401</bdi> })}</p>
          <p>{text.keyHow}</p>
          <Link href={apiKeyRequestPath(locale)} prefetch={false} className={secondaryButton}>
            {contact.requestApiKey}
          </Link>
        </section>
      </div>
    </main>
  );
}
