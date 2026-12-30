import { notFound } from "next/navigation";

import { directionOf, isLocale, messages } from "@/i18n/messages";

import { DeletionView } from "./deletion-view";

export default async function SupportDeletePage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const text = messages[locale];
  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-4 px-6 py-10" dir={directionOf(locale)}>
      <h1 className="mx-auto w-full max-w-xl text-3xl font-semibold">{text.supportDeletion.heading}</h1>
      <DeletionView text={text.supportDeletion} locale={locale} />
    </main>
  );
}
