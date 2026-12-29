"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

import type { Messages } from "@/i18n/messages";
import { API_TOPIC, apiPagePath, contactWhatsappHref } from "@/i18n/paths";
import { fetchContactMeta, submitTicket, type FieldErrors, type Topic } from "@/api/support";
import { buttonClass, FieldError, inputClass } from "../interview/form-bits";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Substitute `{key}` placeholders in a message template. */
function fmt(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_, key: string) => String(values[key] ?? `{${key}}`));
}

const SHOWN_FIELDS = ["topic", "message", "email", "case_link"] as const;

/** Map a server error code on a shown field to that field's localized message. */
export function fieldErrorMessage(
  messages: Messages["contact"],
  field: string,
  code: string,
  limit: number,
): string {
  if (code === "required") return messages.fieldRequired;
  if (code === "invalid") {
    if (field === "topic") return messages.topicInvalid;
    if (field === "email") return messages.emailInvalid;
    if (field === "case_link") return messages.caseLinkInvalid;
    return messages.fieldInvalid;
  }
  if (code === "too_long") {
    if (field === "message") return fmt(messages.messageTooLong, { limit });
    if (field === "case_link") return messages.caseLinkTooLong;
  }
  return messages.fieldInvalid;
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

type FormStatus = "loading" | "ready" | "submitting" | "done" | "load_error";

export function ContactForm({
  messages,
  locale,
  waNumber = "",
}: {
  messages: Messages["contact"];
  locale: string;
  waNumber?: string;
}) {
  const [status, setStatus] = useState<FormStatus>("loading");
  const [topics, setTopics] = useState<Topic[]>([]);
  const [formToken, setFormToken] = useState("");
  const [messageMax, setMessageMax] = useState(5000);

  // Form field values — preserved on error
  const [topic, setTopic] = useState("");
  const [message, setMessage] = useState("");
  const [email, setEmail] = useState("");
  const [caseLink, setCaseLink] = useState("");
  const websiteRef = useRef<HTMLInputElement>(null); // honeypot, read at submit

  // Error / result state
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [globalError, setGlobalError] = useState<string | null>(null);
  const [retryTime, setRetryTime] = useState<string | null>(null);
  const [showWhatsApp, setShowWhatsApp] = useState(false);
  const [ticketResult, setTicketResult] = useState<{ number: number; email: "sent" | "pending" } | null>(null);
  const submittingRef = useRef(false);

  // Stable ids for label associations
  const topicId = useId();
  const messageId = useId();
  const emailId = useId();
  const caseLinkId = useId();
  const topicErrorId = useId();
  const messageErrorId = useId();
  const emailErrorId = useId();
  const caseLinkErrorId = useId();
  const globalErrorId = useId();

  // Load topics on mount
  useEffect(() => {
    const own = new AbortController();
    void fetchContactMeta(own.signal, locale).then((meta) => {
      if (own.signal.aborted) return;
      if (!meta) {
        setStatus("load_error");
        setShowWhatsApp(true);
        return;
      }
      setTopics(meta.topics);
      setFormToken(meta.form_token);
      setMessageMax(meta.limits.message_max);
      // A link can name the topic (`?topic=api_access`); any other value leaves the first one.
      const wanted = new URLSearchParams(window.location.search).get("topic");
      setTopic((meta.topics.find((t) => t.code === wanted) ?? meta.topics[0])?.code ?? "");
      setStatus("ready");
    });
    return () => own.abort();
  }, [locale]);

  const isOverLimit = message.length > messageMax;
  const isDisabled = status === "loading" || status === "submitting";

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (submittingRef.current || isDisabled || isOverLimit) return;
    submittingRef.current = true;
    try {
      setStatus("submitting");
      setFieldErrors({});
      setGlobalError(null);
      setRetryTime(null);
      setShowWhatsApp(false);

      const idempotencyKey = crypto.randomUUID();
      const result = await submitTicket(
        new AbortController().signal,
        {},
        {
          form_token: formToken,
          topic,
          message,
          email,
          case_link: caseLink,
          website: websiteRef.current?.value ?? "",
          locale,
          idempotency_key: idempotencyKey,
        },
      );

      if (!result) {
        setStatus("ready");
        setGlobalError(messages.errorNetwork);
        setShowWhatsApp(true);
        return;
      }

      if (result.ok) {
        setTicketResult({ number: result.data.ticket.number, email: result.data.email });
        setStatus("done");
        return;
      }

      const { error } = result;
      setStatus("ready");

      if (error.kind === "invalid") {
        // Story 13.6 (UJ-5): invalid input keeps the typed text and still offers the second route.
        setShowWhatsApp(true);
        const shown: FieldErrors = {};
        for (const f of SHOWN_FIELDS) {
          if (error.fields[f]) shown[f] = error.fields[f];
        }
        if (Object.keys(shown).length === 0) {
          setGlobalError(messages.errorRejected);
        } else {
          setFieldErrors(shown);
        }
        return;
      }
      if (error.kind === "too_large") {
        setFieldErrors({ message: "too_long" });
        setShowWhatsApp(true);
        return;
      }
      if (error.kind === "rejected") {
        setGlobalError(messages.errorRejected);
        setShowWhatsApp(true);
        return;
      }
      if (error.kind === "rate_limited") {
        const retryDate = new Date(error.retry_at);
        const time = Number.isFinite(retryDate.getTime())
          ? retryDate.toLocaleTimeString(locale)
          : String(error.retry_after);
        setRetryTime(time);
        setShowWhatsApp(true);
        return;
      }
      // network / unknown
      setGlobalError(messages.errorUnknown);
      setShowWhatsApp(true);
    } finally {
      submittingRef.current = false;
    }
  }

  // -------------------------------------------------------------------------
  // Render: load error
  // -------------------------------------------------------------------------

  if (status === "load_error") {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-xl font-semibold">{messages.heading}</h1>
        <p role="alert">{messages.loadError}</p>
        {waNumber ? (
          <p>
            <a
              href={contactWhatsappHref(waNumber, messages.whatsappGreeting)}
              className="underline underline-offset-4"
              rel="noopener noreferrer"
              target="_blank"
            >
              {messages.whatsappLabel}
            </a>
          </p>
        ) : null}
      </div>
    );
  }

  // -------------------------------------------------------------------------
  // Render: success
  // -------------------------------------------------------------------------

  if (status === "done" && ticketResult) {
    const successText =
      ticketResult.email === "sent"
        ? fmt(messages.successSent, { number: ticketResult.number })
        : fmt(messages.successPending, { number: ticketResult.number });
    return (
      <div className="flex flex-col gap-4">
        <h1 className="text-xl font-semibold">{messages.heading}</h1>
        <p role="status">{successText}</p>
        {ticketResult.email === "pending" && waNumber ? (
          <p>
            <a
              href={contactWhatsappHref(waNumber, messages.whatsappGreeting)}
              className="underline underline-offset-4"
              rel="noopener noreferrer"
              target="_blank"
            >
              {messages.whatsappLabel}
            </a>
          </p>
        ) : null}
      </div>
    );
  }

  // -------------------------------------------------------------------------
  // Render: form (loading or ready or submitting)
  // -------------------------------------------------------------------------

  const offersApiKey = topics.some((t) => t.code === API_TOPIC);

  function requestApiKey() {
    setTopic(API_TOPIC);
    setFieldErrors((prev) => { const { topic: _, ...rest } = prev; return rest; });
    document.getElementById(topicId)?.focus();
  }

  const charCount = fmt(messages.characterCount, { count: message.length, limit: messageMax });

  return (
    <form onSubmit={(e) => void handleSubmit(e)} noValidate className="flex flex-col gap-5">
      <h1 className="text-xl font-semibold">{messages.heading}</h1>

      {/* Global error */}
      {globalError ? (
        <p id={globalErrorId} role="alert" className="text-sm font-medium">
          {globalError}
        </p>
      ) : null}

      {/* Rate limit: the region stays in the form, so that a screen reader hears the text arrive */}
      <p role="status" className="text-sm font-medium empty:sr-only">
        {retryTime === null ? null : fmt(messages.retryAt, { time: retryTime })}
      </p>
      {retryTime !== null && offersApiKey ? (
        <button type="button" className="self-start text-sm underline underline-offset-4" onClick={requestApiKey}>
          {messages.requestApiKey}
        </button>
      ) : null}
      {/* In a new tab, so that the typed message is not lost */}
      {retryTime !== null ? (
        <Link href={apiPagePath(locale)} prefetch={false} target="_blank" rel="noopener" className="self-start text-sm underline underline-offset-4">
          {messages.apiPageLink}
        </Link>
      ) : null}

      {/* Honeypot — hidden from humans */}
      <input
        type="text"
        name="website"
        aria-hidden="true"
        tabIndex={-1}
        className="sr-only"
        autoComplete="off"
        ref={websiteRef}
        defaultValue=""
      />

      {/* Topic */}
      <div className="flex flex-col gap-1">
        <label htmlFor={topicId} className="text-sm font-medium">
          {messages.topicLabel}
        </label>
        <select
          id={topicId}
          className={inputClass}
          value={topic}
          onChange={(e) => { setTopic(e.target.value); setFieldErrors((prev) => { const { topic: _, ...rest } = prev; return rest; }); }}
          aria-describedby={fieldErrors["topic"] ? topicErrorId : undefined}
          aria-invalid={fieldErrors["topic"] ? "true" : undefined}
          disabled={isDisabled}
        >
          {topics.map((t) => (
            <option key={t.code} value={t.code}>{t.label}</option>
          ))}
        </select>
        <FieldError id={topicErrorId} text={fieldErrors["topic"] ? fieldErrorMessage(messages, "topic", fieldErrors["topic"], messageMax) : null} />
      </div>

      {/* Message */}
      <div className="flex flex-col gap-1">
        <label htmlFor={messageId} className="text-sm font-medium">
          {messages.messageLab}
        </label>
        <p className="text-sm text-muted">{messages.messageHint}</p>
        <textarea
          id={messageId}
          className={`${inputClass} min-h-32 resize-y`}
          value={message}
          onChange={(e) => { setMessage(e.target.value); setFieldErrors((prev) => { const { message: _, ...rest } = prev; return rest; }); }}
          aria-describedby={`${messageErrorId} ${messageId}-count`}
          aria-invalid={fieldErrors["message"] || isOverLimit ? "true" : undefined}
          disabled={isDisabled}
        />
        <p id={`${messageId}-count`} className="text-xs text-muted" aria-live="polite">
          {charCount}
        </p>
        <FieldError id={messageErrorId} text={fieldErrors["message"] ? fieldErrorMessage(messages, "message", fieldErrors["message"], messageMax) : (isOverLimit ? fmt(messages.messageTooLong, { limit: messageMax }) : null)} />
      </div>

      {/* Email */}
      <div className="flex flex-col gap-1">
        <label htmlFor={emailId} className="text-sm font-medium">
          {messages.emailLabel}
        </label>
        <input
          id={emailId}
          type="email"
          autoComplete="email"
          className={inputClass}
          value={email}
          onChange={(e) => { setEmail(e.target.value); setFieldErrors((prev) => { const { email: _, ...rest } = prev; return rest; }); }}
          aria-describedby={fieldErrors["email"] ? emailErrorId : undefined}
          aria-invalid={fieldErrors["email"] ? "true" : undefined}
          disabled={isDisabled}
        />
        <FieldError id={emailErrorId} text={fieldErrors["email"] ? fieldErrorMessage(messages, "email", fieldErrors["email"], messageMax) : null} />
      </div>

      {/* Case link (optional) */}
      <div className="flex flex-col gap-1">
        <label htmlFor={caseLinkId} className="text-sm font-medium">
          {messages.caseLinkLabel}
        </label>
        <p className="text-sm text-muted">{messages.caseLinkHint}</p>
        <input
          id={caseLinkId}
          type="url"
          autoComplete="off"
          className={inputClass}
          value={caseLink}
          onChange={(e) => { setCaseLink(e.target.value); setFieldErrors((prev) => { const { case_link: _, ...rest } = prev; return rest; }); }}
          aria-describedby={fieldErrors["case_link"] ? caseLinkErrorId : undefined}
          aria-invalid={fieldErrors["case_link"] ? "true" : undefined}
          disabled={isDisabled}
        />
        <FieldError id={caseLinkErrorId} text={fieldErrors["case_link"] ? fieldErrorMessage(messages, "case_link", fieldErrors["case_link"], messageMax) : null} />
      </div>

      {/* WhatsApp fallback (shown on error/rate-limit states) */}
      {showWhatsApp && waNumber ? (
        <p>
          <a
            href={contactWhatsappHref(waNumber, messages.whatsappGreeting)}
            className="underline underline-offset-4"
            rel="noopener noreferrer"
            target="_blank"
          >
            {messages.whatsappLabel}
          </a>
        </p>
      ) : null}

      {/* Submit */}
      <div>
        <button
          type="submit"
          className={buttonClass}
          aria-disabled={isDisabled || isOverLimit || undefined}
          onClick={(e) => { if (isDisabled || isOverLimit) e.preventDefault(); }}
        >
          {status === "submitting" ? messages.submitting : messages.submit}
        </button>
      </div>
    </form>
  );
}
