import { notFound } from "next/navigation";

import { isLocale, messages } from "@/i18n/messages";

import { ContactForm } from "./contact-form";

export default async function ContactPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const waNumber = process.env.WHATSAPP_NUMBER ?? "";
  return (
    <main className="mx-auto w-full max-w-xl px-6 py-10">
      <ContactForm
        messages={messages[locale].contact}
        locale={locale}
        waNumber={waNumber}
      />
    </main>
  );
}
