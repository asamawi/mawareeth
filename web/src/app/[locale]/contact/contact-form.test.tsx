/**
 * Tests for the ContactForm client component (Story 13.2).
 *
 * Covers:
 *  - Happy path: email sent (201 email:"sent")
 *  - Happy path: email pending (201 email:"pending")
 *  - 400 field errors (per-field FieldError visible, text preserved)
 *  - 400 rejected (generic rejection message)
 *  - 429 rate limited (retry time shown + WhatsApp visible)
 *  - Network error (WhatsApp visible)
 *  - Load failure (WhatsApp visible)
 *  - No waNumber (WhatsApp absent)
 *  - Char counter at limit
 */
import { test, before, after, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { createRoot } from "react-dom/client";
import { act } from "react";
import { installDom, teardownDom } from "@/test/dom";
import type { Window } from "happy-dom";
import { messages } from "@/i18n/messages";

const en = messages["en"];
const contact = en.contact;

/** Topic list returned by the meta endpoint. */
const TOPICS = [
  { code: "question_about_result", label: "Question about my result" },
  { code: "api_access", label: "API access" },
  { code: "something_else", label: "Something else" },
];

/** Default successful meta response. */
function metaOk() {
  return JSON.stringify({ topics: TOPICS, form_token: "tok.valid", limits: { message_max: 5000 } });
}

function json(body: string, status = 200) {
  return new Response(body, { status, headers: { "Content-Type": "application/json" } });
}

let dom: Window;
let container: HTMLDivElement;
let root: ReturnType<typeof createRoot>;

before(() => {
  dom = installDom("http://localhost/en/contact/");
  document.cookie = "csrftoken=test-csrf-token";
});
after(() => teardownDom(dom));

beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); });
  container.remove();
});

async function settle() {
  await act(async () => {
    await new Promise<void>((resolve) => { setTimeout(resolve, 20); });
  });
}

const { ContactForm } = await import("./contact-form.tsx");

type WithValueTracker = { _valueTracker?: { setValue(value: string): void } };

/** Update a React-controlled input's value using React's internal tracker, then fire an input event. */
function reactSet(el: HTMLInputElement | HTMLTextAreaElement, value: string) {
  el.value = value;
  (el as unknown as WithValueTracker)._valueTracker?.setValue("\u0000");
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.focus();
  el.dispatchEvent(new Event("keyup", { bubbles: true }));
}

/** Fill and submit the form with minimal valid data. */
async function fillAndSubmit() {
  // Message textarea
  const textarea = container.querySelector<HTMLTextAreaElement>("textarea")!;
  await act(() => { reactSet(textarea, "Test message"); });
  // Email input
  const emailInput = container.querySelector<HTMLInputElement>("input[type=email]")!;
  await act(() => { reactSet(emailInput, "test@example.com"); });
  // Submit
  await act(() => { container.querySelector<HTMLButtonElement>("button[type=submit]")!.click(); });
  await settle();
}

// ---------------------------------------------------------------------------
// Happy path: email sent
// ---------------------------------------------------------------------------

test("happy path sent — shows ticket number and no WhatsApp", async () => {
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (!init?.method || init.method === "GET") return Promise.resolve(json(metaOk()));
    return Promise.resolve(json(JSON.stringify({ ticket: { number: 42 }, email: "sent" }), 201));
  };

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="1234567890" />); });
  await settle();

  await fillAndSubmit();

  const status = container.querySelector("[role=status]");
  assert.ok(status, "success notice should be shown");
  assert.ok(status!.textContent!.includes("42"), "ticket number should be in success notice");
  assert.ok(status!.textContent!.includes("confirmation"), "sent wording should appear");
  assert.equal(status!.textContent?.trim(), contact.successSent.replace("{number}", "42"), "full sent success text should match template");
  // No WhatsApp for email:"sent"
  const wa = container.querySelector("a[href*='wa.me']");
  assert.equal(wa, null, "WhatsApp link should not appear for email:sent");
});

// ---------------------------------------------------------------------------
// Happy path: email pending
// ---------------------------------------------------------------------------

test("happy path pending — shows ticket number and WhatsApp", async () => {
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (!init?.method || init.method === "GET") return Promise.resolve(json(metaOk()));
    return Promise.resolve(json(JSON.stringify({ ticket: { number: 99 }, email: "pending" }), 201));
  };

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="1234567890" />); });
  await settle();

  await fillAndSubmit();

  const status = container.querySelector("[role=status]");
  assert.ok(status, "success notice should be shown");
  assert.ok(status!.textContent!.includes("99"), "ticket number should be in success notice");
  assert.equal(status!.textContent?.trim(), contact.successPending.replace("{number}", "99"), "full pending success text should match template");
  // WhatsApp visible for pending
  const wa = container.querySelector("a[href*='wa.me']");
  assert.ok(wa, "WhatsApp link should appear for email:pending");
});

// ---------------------------------------------------------------------------
// 400 field errors — text preserved
// ---------------------------------------------------------------------------

test("400 field errors — per-field errors shown; text preserved", async () => {
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    if (!init?.method || init.method === "GET") return Promise.resolve(json(metaOk()));
    return Promise.resolve(json(
      JSON.stringify({ error: "invalid", fields: { email: "invalid", message: "required" } }),
      400,
    ));
  };

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="1234567890" />); });
  await settle();

  // Type into email
  const emailInput = container.querySelector<HTMLInputElement>("input[type=email]")!;
  await act(() => { reactSet(emailInput, "bademail"); });

  await act(() => { container.querySelector<HTMLButtonElement>("button[type=submit]")!.click(); });
  await settle();

  // Form should still be shown (not done state)
  assert.ok(container.querySelector("form"), "form should still be visible");
  // Email field should still contain the entered value (React preserved controlled state)
  assert.equal(emailInput.value, "bademail", "email text should be preserved");
  // Field error text should be visible
  assert.ok(container.textContent!.includes(contact.errorUnknown), "field error message should appear after validation failure");
  assert.equal(emailInput.getAttribute("aria-invalid"), "true", "email field should be marked aria-invalid");
  // The second route stays on offer with the typed text kept (UJ-5)
  const wa = container.querySelector("a[href*='wa.me']");
  assert.ok(wa, "WhatsApp should show for field validation errors");
});

// ---------------------------------------------------------------------------
// 400 rejected
// ---------------------------------------------------------------------------

test("400 rejected — shows generic rejection message", async () => {
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    if (!init?.method || init.method === "GET") return Promise.resolve(json(metaOk()));
    return Promise.resolve(json(JSON.stringify({ error: "rejected" }), 400));
  };

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="1234567890" />); });
  await settle();

  await fillAndSubmit();

  const alert = container.querySelector("[role=alert]");
  assert.ok(alert, "error alert should be shown");
  assert.ok(alert!.textContent!.length > 0, "rejection message should not be empty");
  // Form still present
  assert.ok(container.querySelector("form"), "form should still be visible");
  // The typed text is kept and the second route is offered
  assert.equal(container.querySelector<HTMLTextAreaElement>("textarea")!.value, "Test message");
  assert.equal(container.querySelector<HTMLInputElement>("input[type=email]")!.value, "test@example.com");
  assert.ok(container.querySelector("a[href*='wa.me']"), "WhatsApp link should render after a rejection");
});

// ---------------------------------------------------------------------------
// 429 rate limited
// ---------------------------------------------------------------------------

test("429 rate limited — retry time shown and WhatsApp visible", async () => {
  const retryAt = new Date(Date.now() + 60_000).toISOString();
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    if (!init?.method || init.method === "GET") return Promise.resolve(json(metaOk()));
    return Promise.resolve(json(
      JSON.stringify({ error: "rate_limited", retry_after: 60, retry_at: retryAt }),
      429,
    ));
  };

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="1234567890" />); });
  await settle();

  await fillAndSubmit();

  const alert = container.querySelector("[role=alert]");
  assert.ok(alert, "error alert should be shown for rate limit");
  assert.ok(alert!.textContent!.length > 0, "retry message should not be empty");
  const expectedTime = new Date(retryAt).toLocaleTimeString("en");
  assert.ok(alert!.textContent!.includes(expectedTime), "retry time should appear in rate-limit alert");
  // WhatsApp should be visible
  const wa = container.querySelector("a[href*='wa.me']");
  assert.ok(wa, "WhatsApp link should appear on rate limit");
});

// ---------------------------------------------------------------------------
// Network error
// ---------------------------------------------------------------------------

test("network error — WhatsApp visible", async () => {
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    if (!init?.method || init.method === "GET") return Promise.resolve(json(metaOk()));
    return Promise.resolve(json(JSON.stringify({ error: "server_error" }), 500));
  };

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="1234567890" />); });
  await settle();

  await fillAndSubmit();

  const wa = container.querySelector("a[href*='wa.me']");
  assert.ok(wa, "WhatsApp link should appear on network/server error");
});

// ---------------------------------------------------------------------------
// Load failure
// ---------------------------------------------------------------------------

test("load failure — load error shown and WhatsApp visible", async () => {
  (globalThis as Record<string, unknown>).fetch = () => Promise.resolve(json("{}", 503));

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="1234567890" />); });
  await settle();

  const alert = container.querySelector("[role=alert]");
  assert.ok(alert, "load error alert should be shown");
  assert.ok(alert!.textContent!.includes(contact.loadError), "load error message should appear");

  const wa = container.querySelector("a[href*='wa.me']");
  assert.ok(wa, "WhatsApp link should appear on load failure");
});

// ---------------------------------------------------------------------------
// No waNumber — WhatsApp absent
// ---------------------------------------------------------------------------

test("no waNumber — WhatsApp link never appears", async () => {
  (globalThis as Record<string, unknown>).fetch = () => Promise.resolve(json("{}", 503));

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="" />); });
  await settle();

  const wa = container.querySelector("a[href*='wa.me']");
  assert.equal(wa, null, "WhatsApp link must not appear when waNumber is empty");
});

// ---------------------------------------------------------------------------
// Char counter at limit
// ---------------------------------------------------------------------------

test("char counter at limit — counter visible and submit disabled", async () => {
  (globalThis as Record<string, unknown>).fetch = () => Promise.resolve(json(metaOk()));

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="" />); });
  await settle();

  // Type message at or over the limit (meta says 5000)
  const textarea = container.querySelector<HTMLTextAreaElement>("textarea")!;
  const longMsg = "x".repeat(5001);
  await act(() => { reactSet(textarea, longMsg); });

  // Counter should reflect character count
  const counter = container.querySelector("[aria-live=polite]");
  assert.ok(counter, "character counter element should exist");
  assert.ok(counter!.textContent!.includes("5001"), "counter should show current character count");

  // Submit button should be aria-disabled when over limit
  const submitBtn = container.querySelector<HTMLButtonElement>("button[type=submit]");
  assert.ok(submitBtn, "submit button should exist");
  assert.equal(submitBtn!.getAttribute("aria-disabled"), "true", "submit should be aria-disabled when over limit");
});

// ---------------------------------------------------------------------------
// Char counter follows server limit from meta response
// ---------------------------------------------------------------------------

test("char counter follows message limit returned by meta response", async () => {
  (globalThis as Record<string, unknown>).fetch = () => Promise.resolve(json(
    JSON.stringify({ topics: TOPICS, form_token: "tok.valid", limits: { message_max: 100 } })
  ));

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="" />); });
  await settle();

  const textarea = container.querySelector<HTMLTextAreaElement>("textarea")!;
  await act(() => { reactSet(textarea, "x".repeat(101)); });

  const submitBtn = container.querySelector<HTMLButtonElement>("button[type=submit]")!;
  assert.equal(submitBtn.getAttribute("aria-disabled"), "true", "submit should be disabled when over server-sourced limit of 100");

  await act(() => { reactSet(textarea, "x".repeat(100)); });
  assert.notEqual(submitBtn.getAttribute("aria-disabled"), "true", "submit should be enabled at exactly the server limit");
});

// ---------------------------------------------------------------------------
// Submit sends meta token and form values
// ---------------------------------------------------------------------------

test("submit sends the meta form_token and entered values to the ticket endpoint", async () => {
  const captured: { body: Record<string, unknown> | null } = { body: null };
  (globalThis as Record<string, unknown>).fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    if (!init?.method || init.method === "GET") return Promise.resolve(json(metaOk()));
    captured.body = JSON.parse(init.body as string) as Record<string, unknown>;
    return Promise.resolve(json(JSON.stringify({ ticket: { number: 1 }, email: "sent" }), 201));
  };

  await act(() => { root.render(<ContactForm messages={contact} locale="en" waNumber="" />); });
  await settle();

  await fillAndSubmit();

  const body = captured.body;
  assert.equal(body?.form_token, "tok.valid", "form_token from meta must be in POST body");
  assert.equal(typeof body?.idempotency_key, "string", "idempotency_key must be present in POST body");
  assert.equal(body?.message, "Test message", "entered message must be in POST body");
  assert.equal(body?.email, "test@example.com", "entered email must be in POST body");
});
