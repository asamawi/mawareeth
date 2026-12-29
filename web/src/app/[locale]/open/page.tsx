import { notFound } from "next/navigation";

import { directionOf, isLocale, messages } from "@/i18n/messages";

import { OpenView } from "./open-view";

export default async function OpenPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const text = messages[locale];
  return (
    <main className="mx-auto flex max-w-xl flex-col gap-4 px-6 py-10" dir={directionOf(locale)}>
      <h1 className="text-3xl font-semibold">{text.prefill.heading}</h1>
      <OpenView messages={text} locale={locale} />
    </main>
  );
}
