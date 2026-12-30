import type { ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";

import type { Locale } from "@/i18n/catalog.generated";
import { terms } from "@/i18n/terms.generated";
import { NoticeProvider } from "@/interview/notice-context";
import { noticeTexts } from "@/interview/notices";

/** `node` as the layout renders it: with the Locale's catalog notices in context. */
export function withNotices(node: ReactNode, locale: string = "en") {
  return <NoticeProvider texts={noticeTexts(terms[locale as Locale])}>{node}</NoticeProvider>;
}

/** A React root whose every render has the Locale's catalog notices. */
export function createNoticeRoot(container: Parameters<typeof createRoot>[0], locale: string = "en"): Root {
  const root = createRoot(container);
  return { render: (node) => root.render(withNotices(node, locale)), unmount: () => root.unmount() };
}
