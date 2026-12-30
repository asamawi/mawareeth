import type { Metadata } from "next";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { directionOf, isLocale, locales, messages } from "@/i18n/messages";
import { languageTag } from "@/i18n/locale";
import { terms } from "@/i18n/terms.generated";
import { NoticeProvider } from "@/interview/notice-context";
import { noticeTexts } from "@/interview/notices";

import { SITE_URL } from "@/seo/site";

import { SiteFooter } from "./site-footer";
import { SiteNav } from "./site-nav";

import "./globals.css";

export const dynamicParams = false;

export function generateStaticParams() {
  return locales.map((locale) => ({ locale }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  return {
    metadataBase: new URL(SITE_URL),
    title: isLocale(locale) ? messages[locale].title : undefined,
    icons: {
      icon: [
        { url: "/favicon.ico", sizes: "48x48" },
        { url: "/icon.svg", type: "image/svg+xml" },
      ],
      apple: "/apple-touch-icon.png",
    },
    manifest: "/manifest.webmanifest",
    // Private by default; the landing, about, terms and privacy pages opt in.
    robots: { index: false, follow: false },
  };
}

export default async function RootLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }

  const { auth, cases, nav, footer } = messages[locale];
  const signOut = { logout: auth.logout, pending: auth.pending, error: auth.error, throttled: auth.throttled, discardTitle: cases.discardTitle, discardBody: cases.discardBody, discardNo: cases.discardNo };

  return (
    <html lang={languageTag(locale)} dir={directionOf(locale)}>
      <body className="flex min-h-screen flex-col">
        <NoticeProvider texts={noticeTexts(terms[locale])}>
          <SiteNav locale={locale} nav={nav} signOut={signOut} />
          <div className="flex-1">{children}</div>
          <SiteFooter locale={locale} footer={footer} version={process.env.APP_VERSION} waNumber={process.env.WHATSAPP_NUMBER ?? ""} />
        </NoticeProvider>
      </body>
    </html>
  );
}
