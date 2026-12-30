import { localeConfig } from "@/i18n/catalog.generated";
import { isLocale } from "@/i18n/locale";
import type { PreviewRow } from "@/interview/preview";

/** A relationship as the server presented it: the translated segment and the Arabic original, each with its own language and direction. */
export function RelationshipText({ relationship, locale }: { relationship: PreviewRow["relationship"]; locale: string }) {
  const { translated, original } = relationship;
  const [open, close] = isLocale(locale) ? localeConfig[locale].termParentheses : ["(", ")"];
  // A Locale with its own pair writes it outside the Arabic isolate, so full-width brackets are never mirrored.
  const outside = open !== "(" || close !== ")";
  return (
    <>
      <bdi lang={translated.lang} dir={translated.dir}>{translated.text}</bdi>
      {original.text !== translated.text && (outside ? (
        <>
          {open}
          <bdi lang={original.lang} dir={original.dir}>{original.text}</bdi>
          {close}
        </>
      ) : (
        <>
          {" "}
          <bdi lang={original.lang} dir={original.dir}>({original.text})</bdi>
        </>
      ))}
    </>
  );
}
