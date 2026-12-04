import { notFound } from "next/navigation";
import { isLocale } from "@/i18n/messages";
import { AccountForm } from "./account-form";

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return <AccountForm locale={locale} />;
}
