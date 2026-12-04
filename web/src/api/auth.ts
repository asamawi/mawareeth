import { write } from "./case";
import type { Locale } from "../i18n/messages";

export type AuthResult = { redirect?: string; errors?: Record<string, string[]>; error?: string; complete?: boolean; sent?: boolean; status: number };
export type AuthAction = "password-change" | "login" | "signup" | "logout" | "password-reset" | "password-reset/confirm";
export async function submitAuth(action: AuthAction, locale: Locale, data: Record<string, string>): Promise<AuthResult | null> {
  return write(new AbortController().signal, {}, {
    method: "POST", url: `/api/v1/auth/${action}/`, body: JSON.stringify(data),
    headers: { "Accept-Language": locale },
  }, async (response) => ({ ...await response.json(), status: response.status }));
}
export async function authDestination(locale: Locale, next: string, signal: AbortSignal): Promise<string> {
  const response = await fetch(`/api/v1/auth/login/?${new URLSearchParams({ next })}`, {
    credentials: "same-origin", headers: { "Accept-Language": locale }, signal,
  });
  if (!response.ok) throw new Error("Destination unavailable");
  return (await response.json()).redirect;
}

export async function passwordChangeStatus(locale: Locale, signal: AbortSignal): Promise<{ status: number; has_password?: boolean }> {
  const response = await fetch("/api/v1/auth/password-change/", {
    credentials: "same-origin", headers: { "Accept-Language": locale }, signal,
  });
  return { ...(response.ok ? await response.json() : {}), status: response.status };
}

export type AccountData = { username?: string; email?: string; has_password?: boolean; errors?: Record<string, string[]>; error?: string; status: number };

export async function accountStatus(locale: Locale, signal: AbortSignal): Promise<AccountData> {
  const response = await fetch("/api/v1/account/", {
    credentials: "same-origin", headers: { "Accept-Language": locale }, signal,
  });
  return { ...(response.ok ? await response.json() : {}), status: response.status };
}

export async function saveAccount(locale: Locale, data: { username: string }): Promise<AccountData | null> {
  return write(new AbortController().signal, {}, {
    method: "POST", url: "/api/v1/account/", body: JSON.stringify(data),
    headers: { "Accept-Language": locale },
  }, async (response) => ({ ...await response.json().catch(() => ({})), status: response.status }));
}
