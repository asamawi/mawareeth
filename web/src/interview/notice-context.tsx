"use client";

import { createContext, useContext, type ReactNode } from "react";

import type { NoticeTexts } from "./notices";

const NoticeContext = createContext<NoticeTexts>({});

/** The page Locale's catalog notices, set once by the layout so no client script carries the catalog. */
export function NoticeProvider({ texts, children }: { texts: NoticeTexts; children: ReactNode }) {
  return <NoticeContext.Provider value={texts}>{children}</NoticeContext.Provider>;
}

export function useNoticeTexts(): NoticeTexts {
  return useContext(NoticeContext);
}
