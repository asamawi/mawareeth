import type { FactQuestion, MadhabId, PreviewReason, RelationshipId } from "../api/case.ts";

import { localeConfig, locales, terms, type Locale, type TermKey } from "./catalog.generated.ts";

export { locales, type Locale };

export function isLocale(value: string): value is Locale {
  return (locales as readonly string[]).includes(value);
}

/** The reading direction of a Locale; a string that is no Locale reads left to right. */
export function directionOf(locale: string): "rtl" | "ltr" {
  return directionFrom({ locales: locales.map((code) => ({ code, direction: localeConfig[code].direction })) }, locale);
}

/** The direction a registry gives a code, so tests can prove it is derived from the registry and not a literal `ar`. */
export function directionFrom(registry: { locales: readonly { code: string; direction: "rtl" | "ltr" }[] }, code: string): "rtl" | "ltr" {
  return registry.locales.find((entry) => entry.code === code)?.direction ?? "ltr";
}

// The ids in the order the screens list them. The catalog owns the text of every one.
const RELATIONSHIPS = ["father", "mother", "husband", "wife", "son", "daughter", "son_of_son", "daughter_of_son", "grandfather", "paternal_grandmother", "maternal_grandmother", "brother", "sister", "paternal_brother", "paternal_sister", "maternal_brother", "maternal_sister", "son_of_brother", "son_of_paternal_brother", "uncle", "paternal_uncle", "son_of_uncle", "son_of_paternal_uncle", "maternal_grandfather", "son_of_daughter", "daughter_of_daughter", "son_of_son_of_son", "daughter_of_son_of_son", "paternal_aunt", "maternal_uncle", "maternal_aunt"] as const satisfies readonly RelationshipId[];
const MADHABS = ["hanafi", "maliki", "shafii", "hanbali", "jafari"] as const satisfies readonly MadhabId[];
const REASONS = ["manasikhat_unsupported", "school_not_supported", "malikiyya_disputed", "invalid_family", "distant_kin_unsupported", "facts_required", "sect_shia_unsupported", "sect_other_religion", "sect_unknown", "pregnancy_unsupported", "killing_unsupported", "mixed_religion_unsupported", "unknown_death_order_unsupported", "no_heirs_unsupported"] as const satisfies readonly PreviewReason[];

const term = (locale: Locale, key: string): string => terms[locale][key as TermKey];

function relationshipTerms(locale: Locale): Record<RelationshipId, string> {
  return Object.fromEntries(RELATIONSHIPS.map((id) => [id, term(locale, `relationship.${id}`)])) as Record<RelationshipId, string>;
}

function madhabTerms(locale: Locale): Record<MadhabId, { name: string; description: string }> {
  return Object.fromEntries(
    MADHABS.map((id) => [id, { name: term(locale, `school.${id}`), description: term(locale, `school.${id}.description`) }]),
  ) as Record<MadhabId, { name: string; description: string }>;
}

function refusalTerms(locale: Locale): Record<PreviewReason, string> {
  return Object.fromEntries(REASONS.map((id) => [id, term(locale, `refusal.${id}`)])) as Record<PreviewReason, string>;
}

export type Messages = {
  auth: { change: string; old_password: string; noPassword: string; passwordRequirements: string; login: string; signup: string; reset: string; confirm: string; username: string; email: string; password: string; password2: string; new_password1: string; new_password2: string; pending: string; throttled: string; error: string; invalid: string; sent: string; complete: string; facebook: string; linkedin: string; socialError: string; logout: string };
  supportDeletion: { heading: string; explanation: string; confirm: string; working: string; deleted: string; invalid: string; contactLink: string; error: string; retry: string };
  account: { heading: string; save: string; saved: string; passwordLink: string; emailNote: string; contactLink: string };
  invites: { heading: string; email: string; send: string; sent: string; error: string; list: string; pending: string; accepted: string; expired: string; expires: string; revoke: string; received: string; owner: string; empty: string; open: string; accept: string };
  title: string;
  cases: { heading: string; empty: string; error: string; signIn: string; open: string; updated: string; heirs: string; draft: string; discardTitle: string; discardBody: string; discardYes: string; discardNo: string; sortLabel: string; sortRecent: string; sortName: string; rename: string; renameSave: string; renameCancel: string; renameSaving: string; renameFailed: string; renameConflict: string; retry: string; loading: string; untitled: string; newCase: string; newCaseFailed: string; discardConfirmNew: string; delete: string; deleteTitle: string; deleteBody: string; deleteConfirm: string; deleteCancel: string; deleting: string; deleted: string; deleteFailed: string };
  share: { heading: string; preparing: string; created: string; urlLabel: string; copy: string; copied: string; copyFailed: string; createError: string; listHeading: string; none: string; privateBadge: string; publicBadge: string; expires: string; expired: string; makePublic: string; makePrivate: string; revoke: string; actionError: string; warningTitle: string; warningBody: string; warningConfirm: string; cancel: string; whatsappReady: string; whatsappOpen: string; whatsappUnavailable: string };
  shared: { heading: string; loading: string; signInTitle: string; signIn: string; createAccount: string; unavailable: string; error: string; retry: string; banner: string; readOnly: string; throttled: string; privateBadge: string; publicBadge: string };
  checking: string;
  connected: string;
  unavailable: string;
  nav: {
    label: string;
    home: string;
    interview: string;
    login: string;
    signup: string;
    cases: string;
    account: string;
    language: string;
    discardAndSignOut: string;
  };
  interview: {
    heading: string;
    noscript: string;
    loading: string;
    start: string;
    starting: string;
    started: string;
    resumed: string;
    deceasedHeading: string;
    genderLegend: string;
    genderMale: string;
    genderFemale: string;
    estateLabel: string;
    estateHint: string;
    currencyLabel: string;
    currencyHint: string;
    /** The first, automatic option of the currency chooser; {label} is the currency it stands for. */
    currencyAutomatic: string;
    deceasedSave: string;
    deceasedCancel: string;
    deceasedEdit: string;
    deceasedSummary: string;
    estateSummary: string;
    estateNone: string;
    heirsHeading: string;
    heirsEmpty: string;
    heirsListLabel: string;
    treeHeading: string;
    treeDeceased: string;
    treeDiedBefore: Record<"male" | "female", string>;
    treeDiedLater: Record<"male" | "female", string>;
    treeNoShare: string;
    treeAddParent: string;
    treeAddSpouse: string;
    treeFit: string;
    treeZoomIn: string;
    treeZoomOut: string;
    treeZoomStatus: string;
    treeHint: string;
    heirRelationshipLabel: string;
    heirRelationshipPlaceholder: string;
    /** An option the server says would inherit nothing with the family so far; {relationship} is its name. */
    heirRelationshipBlocked: string;
    /** Button under the common heirs that reveals the select of every other relationship. */
    heirMoreRelatives: string;
    /** Label of that select. */
    heirMoreRelativesLabel: string;
    addRelativesHeading: string;
    addGroupSpouse: string;
    addGroupParents: string;
    addGroupChildren: string;
    addGroupSiblings: string;
    addRelative: string;
    /** Story 9.7: the shared chooser, drop-target plates and refusals for positioned adds. */
    addRelativeHere: string;
    /** `{person}` is the card's label. */
    addHereGroup: string;
    addHereNone: string;
    dropHere: string;
    dropNotHere: string;
    /** `{reason}` is `positionNotAllowed`. */
    notAllowedHere: string;
    /** `{relationship}` is the localized term. */
    positionNotAllowed: string;
    conflictNotice: string;
    /** Under the add form's list, when an option is labelled. */
    heirNameLabel: string;
    /** The `{heir}` placeholder is the heir's name or relationship. */
    heirEdit: string;
    heirRemove: string;
    heirRemoveConfirm: string;
    heirRemoveYes: string;
    heirRemoveNo: string;
    /** `{heir}` is the relationship and `{n}` the number among unnamed heirs of that relationship. */
    heirNumbered: string;
    heirEditHeading: string;
    editClose: string;
    statusLegend: string;
    statusAlive: string;
    statusDiedBefore: string;
    /** Story 9.8: later-death estates. Arabic and French await native review. */
    statusDiedLater: string;
    laterDeathLimit: string;
    openOwnEstate: string;
    laterDeathAddedMale: string;
    laterDeathAddedFemale: string;
    estateLevel: string;
    removeImpactIntro: string;
    removeImpactEstate: string;
    heirAdded: string;
    heirsAdded: string;
    undoLastChange: string;
    undoAction: string;
    undoDone: string;
    undoFailed: string;
    stepperFewer: string;
    stepperMore: string;
    stepperCount: string;
    heirUpdated: string;
    heirLinked: string;
    heirUnlinked: string;
    linkSameAsLabel: string;
    linkNobody: string;
    heirRemoved: string;
    deathMarked: string;
    deathUnmarked: string;
    heirGone: string;
    /** Successive deaths (Story 1.7b). Arabic and French await native review. */
    deathsNavLabel: string;
    deathsFirst: string;
    deathSecond: string;
    deathThird: string;
    deathLayerLabel: string;
    heirsOfHeading: string;
    heirAlsoDied: string;
    heirOpenLayer: string;
    heirDidNotDie: string;
    heirDidNotDieConfirm: string;
    heirDidNotDieYes: string;
    heirRemoveConfirmDeceased: string;
    relativesQuestion: string;
    relativesMotherQuestion: string;
    sharedFatherQuestion: string;
    relativesNone: string;
    relativesYes: string;
    relativesNo: string;
    relativesSubmit: string;
    deathOrderQuestion: string;
    deathOrderSimultaneous: string;
    deathOrderUnknown: string;
    deathOrderCancel: string;
    previewOf: string;
    previewLayerPrompt: string;
    formSaving: string;
    startOverConfirm: string;
    startOverYes: string;
    startOverNo: string;
    relationships: Record<RelationshipId, string>;
    /** Field name, then the error code the form or the server reports. */
    fieldErrors: Record<string, Record<string, string>> & Record<
      "gender" | "estate" | "relationship" | "name" | "heirs" | "case" | "same_as" | "death" | "status" | "anchor" | "empty",
      Record<string, string>
    >;
    madhabLabel: string;
    madhabChange: string;
    madhabLegend: string;
    madhabDefaultNotice: string;
    madhabContinue: string;
    madhabCancel: string;
    madhabSaving: string;
    madhabs: Record<MadhabId, { name: string; description: string }>;
    existing: string;
    resume: string;
    startOver: string;
    expired: string;
    expiredTitle: string;
    expiredLifetime: string;
    openFailed: string;
    backToCases: string;
    throttled: string;
    failed: string;
    /** Added after a Basis refusal for the currency: correct the estate amount or the offsets first. */
    currencyFit: string;
    retry: string;
    recheck: string;
    previewHeading: string;
    /** Shown while the case has no heir yet. */
    previewPrompt: string;
    previewWaiting: string;
    /** `{count}` is the number of heirs in the active estate. Spoken once the shares settle. */
    previewReadyCount: string;
    /** Shown from ten seconds into a preview request. */
    previewStillWorking: string;
    /** Shown while the browser is offline and every edit is disabled. */
    offlineEditing: string;
    /** `{school}` is the school's name. */
    previewSchool: string;
    /** Shown instead of a school name while the case has no school and all four Sunni schools agree. */
    schoolsAgree: string;
    schoolsDiffer: string;
    schoolsDifferBecause: string;
    chooseSchool: string;
    /** The one polite announcement when numbers appear. */
    previewUpdated: string;
    previewShare: string;
    previewAmount: string;
    previewNoShare: string;
    previewUnallocated: string;
    previewRounding: string;
    previewUnavailable: string;
    previewReasons: Record<PreviewReason, string>;
    previewFailed: string;
    previewThrottled: string;
    previewGone: string;
    /** There is no live case any more: no retry, the page needs reloading. */
    previewExpired: string;
    previewRetry: string;
    /** The link from an available preview to the results page. */
    previewResultsLink: string;
    unsavedNotice: string;
    unsavedLink: string;
    startOverUnsaved: string;
    autosaveNeedsHeirs: string;
    autosaveUnavailable: string;
    /** Link shown in the refused preview state. */
    contactHelp: string;
    /** The quiet link that opens the Country list. */
    countryLawLink: string;
    /** Heading of the Country list. */
    countryLawHeading: string;
    /** Status while the live Country choices load. */
    countryLawLoading: string;
    /** No Country law is available (an empty registry). */
    countryLawNone: string;
    /** The Country choices could not be loaded; Retry follows. */
    countryLawLoadFailed: string;
    /** Secondary action that returns to comparing the four Schools. */
    countryLawBack: string;
    /** The Beta badge on a Country choice or result. */
    countryLawBeta: string;
    /** Non-dismissible explanation under any Beta Country choice. */
    countryLawBetaNote: string;
    /** A pinned or chosen Country version is no longer available. */
    countryLawGone: string;
    /** A Country version cannot cite a rule this family needs, so no shares are shown. */
    countryLawUncited: string;
    /** Accessible name of the Obligatory-bequest prompt, which shows after the shares. */
    bequestPromptLabel: string;
    /** Dismisses the prompt for this case until the laws it lists change. */
    bequestPromptNotNow: string;
    /** The dismissal was not saved; the prompt stays. */
    bequestPromptDismissFailed: string;
    bequest: { beneficiaryNote: string; beneficiaries: string; stepsHeading: string; stepsToggle: string; source: string };
    /** The questions a Country's law needs answered; shown with the refusal. `{name}` is a person's name in the estate heading. */
    countryFacts: {
      heading: string;
      estateHeading: string;
      legends: Record<FactQuestion, string>;
      yes: string;
      no: string;
      sect: { sunni: string; shia: string; other_religion: string; unknown: string };
      /** Gifts and voluntary bequests the Country's law sets against a bequest. `{name}` is a person's name. */
      offsets: {
        heading: string;
        /** What the estate amount means: no deduction of the bequests, which the calculation sets aside itself. */
        estateNote: string;
        legendGift: string;
        legendBequest: string;
        none: string;
        amount: string;
        amountLabel: string;
        /** The amount field's label for a case whose currency is not the legacy SAR; {currency} is its code. */
        amountLabelCurrency: string;
        save: string;
        /** Asked when a stored amount is more than zero and the deceased has no estate amount. */
        estateRequired: string;
        errors: { invalid: string; decimals: string; currency_precision: string; too_large: string; generic: string };
      };
    };
    /** The Saved case no longer follows autosave: the working Case moved to another Country version. */
    autosavePinChanged: string;
    /** The offer to recalculate under a newer version; {country}, {newer} and {pinned} are a name and two dates. */
    countryRecalcNotice: string;
    countryRecalculate: string;
    /** The Country line of a shared or received case whose result is unavailable; {country} and {date}. */
    countryPinnedLine: string;
    /** Information only for a recipient; {date} is the newer version's date. */
    countrySharedNewer: string;
  };
  results: {
    save: string;
    shareAction: string;
    whatsappAction: string;
    saving: string;
    saved: string;
    saveError: string;
    saveNeedsSchool: string;
    saveConflict: string;
    saveRetry: string;
    conflictOpenLatest: string;
    conflictSaveAsNew: string;
    conflictBusy: string;
    conflictOpenFailed: string;
    conflictCreateFailed: string;
    copyName: string;
    nameTitle: string;
    nameLabel: string;
    nameCounter: string;
    nameTooLong: string;
    nameInvalid: string;
    nameSubmit: string;
    nameCancel: string;
    authTitle: string;
    signIn: string;
    createAccount: string;
    close: string;

    pdfDownload: string;
    pdfBusy: string;
    pdfRetry: string;
    pdfFailed: string;
    pdfUnavailable: string;
    pdfThrottled: string;
    pdfTimeout: string;
    heading: string;
    loading: string;
    loadFailed: string;
    loadRetry: string;
    emptyCase: string;
    incompleteCase: string;
    startInterview: string;
    backToInterview: string;
    school: string;
    sharesHeading: string;
    share: string;
    percent: string;
    kirat: string;
    amount: string;
    noShare: string;
    /** Accessible name of a heir's disclosure button; `{heir}` is the heir's label. */
    proofToggleFor: string;
    proofToggle: string;
    proofRule: string;
    proofCondition: string;
    proofBlockedBy: string;
    proofSchoolRule: string;
    proofOption: string;
    proofFraction: string;
    proofVerse: string;
    /** The cited statute or default-School source of a Country heir. */
    proofSource: string;
    stepsHeading: string;
    schoolRulesHeading: string;
    layeredNote: string;
    familyHeading: string;
    /** The scholars' table of a single-death case. */
    table: {
      /** The accessible name of the scrollable table. */
      caption: string;
      death: string;
      deceasedShare: string;
      multiplier: string;
      jamia: string;
      noShare: string;
      unallocated: string;
      tamathul: string;
      tawafuq: string;
      tabayun: string;

      name: string;
      relation: string;
      prescribed: string;
      /** The word in the prescribed-share cell of a residuary heir, and of a blocked one. */
      residuary: string;
      blocked: string;
      /** The caption over the totals row, for screen readers. */
      total: string;
      percent: string;
      kirat: string;
      amount: string;
      /** Accessible name of a heir's side-note button; `{heir}` is the heir's label. */
      noteFor: string;
      /** The title of the side note; `{heir}` is the heir's label. */
      noteTitle: string;
      noteHint: string;
    };
    /** Link shown in the unavailable refusal state. */
    contactHelp: string;
  };
  contact: {
    heading: string;
    topicLabel: string;
    messageLab: string;
    messageHint: string;
    emailLabel: string;
    caseLinkLabel: string;
    caseLinkHint: string;
    submit: string;
    submitting: string;
    successSent: string;
    successPending: string;
    whatsappLabel: string;
    whatsappGreeting: string;
    retryAt: string;
    errorNetwork: string;
    errorRejected: string;
    errorUnknown: string;
    fieldRequired: string;
    fieldInvalid: string;
    topicInvalid: string;
    messageTooLong: string;
    emailInvalid: string;
    caseLinkInvalid: string;
    caseLinkTooLong: string;
    loadError: string;
    characterCount: string;
  };
  footer: { label: string; about: string; terms: string; privacy: string; note: string; contact: string; whatsapp: string; whatsappGreeting: string };
  cta: string;
  pageError: { title: string; body: string; reload: string; interview: string };
};

export const messages: Record<Locale, Messages> = {
  ar: {
    supportDeletion: { heading: "حذف تذكرة الدعم", explanation: "بالضغط على الزر أدناه سيتم حذف تذكرة الدعم الخاصة بك وجميع رسائلها نهائيًا. لا يمكن التراجع عن ذلك.", confirm: "احذف التذكرة نهائيًا", working: "جارٍ الحذف…", deleted: "تم حذف التذكرة وجميع رسائلها.", invalid: "هذا الرابط غير صالح أو انتهت صلاحيته أو سبق استخدامه.", contactLink: "تواصل معنا", error: "تعذر إتمام الحذف الآن. يرجى المحاولة مرة أخرى.", retry: "إعادة المحاولة" },
    account: { heading: "حسابي", save: "حفظ التغييرات", saved: "تم حفظ التغييرات.", passwordLink: "تغيير كلمة المرور", emailNote: "لا يمكن تغيير البريد الإلكتروني هنا.", contactLink: "تواصل معنا لتغييره" },
    auth: {"change": "تغيير كلمة المرور", "old_password": "كلمة المرور الحالية", "noPassword": "هذا الحساب يسجّل الدخول عبر فيسبوك أو لينكد إن وليست له كلمة مرور لتغييرها.", "passwordRequirements": "يجب أن تحتوي كلمة المرور على 8 أحرف على الأقل، وألا تكون مشابهة جدًا لاسم المستخدم، أو شائعة، أو مكونة بالكامل من أرقام.", "login": "تسجيل الدخول", "signup": "إنشاء حساب", "reset": "إعادة تعيين كلمة المرور", "confirm": "اختيار كلمة مرور جديدة", "username": "اسم المستخدم", "email": "البريد الإلكتروني", "password": "كلمة المرور", "password2": "تأكيد كلمة المرور", "new_password1": "كلمة المرور الجديدة", "new_password2": "تأكيد كلمة المرور الجديدة", "pending": "يرجى الانتظار…", "throttled": "يرجى المحاولة لاحقًا.", "error": "تعذر الاتصال. يرجى المحاولة مرة أخرى.", "invalid": "رابط إعادة التعيين غير صالح أو انتهت صلاحيته.", "sent": "إذا كان الحساب موجودًا، فقد أرسلنا تعليمات إعادة تعيين كلمة المرور.", "complete": "تم تغيير كلمة المرور.", "facebook": "فيسبوك", "linkedin": "لينكد إن", "socialError": "فشل تسجيل الدخول الاجتماعي. يرجى المحاولة مرة أخرى.", "logout": "تسجيل الخروج"},
    invites: {"heading": "دعوة لعرض مسودة", "email": "البريد الإلكتروني", "send": "إرسال الدعوة", "sent": "تم إرسال الدعوة.", "error": "تعذّر تنفيذ ذلك. يُرجى المحاولة مرة أخرى.", "list": "الدعوات", "pending": "قيد الانتظار", "accepted": "مقبولة", "expired": "منتهية الصلاحية", "expires": "تنتهي في", "revoke": "إلغاء الدعوة", "received": "حالات مُشاركة معي", "owner": "صاحب الحالة", "empty": "لا توجد حالات مُشاركة.", "open": "عرض المسودة", "accept": "قبول الدعوة"},
    title: "مواريث",
    checking: "جارٍ التحقق من الاتصال بالخدمة…",
    connected: "متصل بالخدمة.",
    unavailable: "الخدمة غير متاحة حاليًا. يرجى المحاولة لاحقًا.",
    cases: { heading: "حالاتي المحفوظة", empty: "لا توجد حالات محفوظة.", error: "تعذر تحميل أو فتح الحالة. حاول مرة أخرى.", signIn: "سجّل الدخول لعرض حالاتك المحفوظة.", open: "فتح", updated: "آخر تحديث", heirs: "عدد الورثة", draft: "مسودة", discardTitle: "تجاهل التغييرات غير المحفوظة؟", discardBody: "ستُفقد التغييرات التي لم تُحفظ في حالتك الحالية.", discardYes: "نعم، تجاهلها وافتح", discardNo: "لا، أبقِ حالتي الحالية", sortLabel: "ترتيب حسب", sortRecent: "آخر تغيير", sortName: "الاسم", rename: "إعادة تسمية {name}", renameSave: "حفظ", renameCancel: "إلغاء", renameSaving: "جارٍ الحفظ…", renameFailed: "تعذرت إعادة التسمية. حاول مرة أخرى.", renameConflict: "تغيّرت هذه الحالة في مكان آخر. الاسم المحفوظ معروض، ويبقى ما كتبته، واضغط حفظ لإعادة المحاولة.", retry: "إعادة المحاولة", loading: "جارٍ تحميل حالاتك المحفوظة…", untitled: "حالة بلا اسم", newCase: "بدء حالة جديدة", newCaseFailed: "تعذّر بدء حالة جديدة. حاول مرة أخرى.", discardConfirmNew: "نعم، تجاهلها وابدأ حالة جديدة", delete: "حذف {name}", deleteTitle: "حذف «{name}»؟", deleteBody: "الحذف نهائي ولا يمكن التراجع عنه. سيفقد كل من شاركتَ الحالة معه إمكانية الوصول إليها، وتتوقف روابط المشاركة والدعوات عن العمل فورًا.", deleteConfirm: "نعم، احذف الحالة", deleteCancel: "لا، أبقِ الحالة", deleting: "جارٍ الحذف…", deleted: "تم حذف الحالة.", deleteFailed: "تعذّر حذف الحالة. حاول مرة أخرى." },
    share: {"heading": "روابط المشاركة", "preparing": "جارٍ إنشاء الرابط…", "created": "تم إنشاء رابط خاص. انسخه الآن، فلن يظهر مرة أخرى.", "urlLabel": "رابط المشاركة", "copy": "نسخ الرابط", "copied": "تم النسخ.", "copyFailed": "تعذر النسخ. حدد الرابط وانسخه يدويًا.", "createError": "تعذر إنشاء الرابط. حاول مرة أخرى.", "listHeading": "الروابط الحالية", "none": "لا توجد روابط نشطة.", "privateBadge": "خاص", "publicBadge": "عام", "expires": "ينتهي في", "expired": "منتهي الصلاحية", "makePublic": "جعله عامًا", "makePrivate": "جعله خاصًا", "revoke": "إلغاء الرابط", "actionError": "تعذر تنفيذ الإجراء. حاول مرة أخرى.", "warningTitle": "تحذير: رابط عام", "warningBody": "أي شخص لديه هذا الرابط يمكنه الاطلاع على معلومات عائلية خاصة دون تسجيل الدخول. لا تجعله عامًا إلا إذا كنت تقبل ذلك.", "warningConfirm": "أفهم، اجعله عامًا", "cancel": "إلغاء", "whatsappReady": "الرابط الخاص جاهز للإرسال عبر واتساب.", "whatsappOpen": "فتح واتساب", "whatsappUnavailable": "تعذر فتح واتساب هنا. انسخ الرابط أعلاه وأرسله بطريقة أخرى."},
    shared: {"heading": "حالة مشاركة", "loading": "جارٍ تحميل الحالة المشاركة…", "signInTitle": "سجّل الدخول لعرض هذه الحالة المشاركة.", "signIn": "تسجيل الدخول", "createAccount": "إنشاء حساب", "unavailable": "هذا الرابط غير متاح.", "error": "تعذر تحميل الحالة المشاركة.", "retry": "إعادة المحاولة", "banner": "مسودة أولية غير معتمدة، للعرض فقط وليست فتوى ولا حكمًا.", "readOnly": "عرض للقراءة فقط لآخر نسخة محفوظة من حالة المالك. لا يمكنك تعديلها أو إعادة تسميتها هنا.", "throttled": "طلبات كثيرة. حاول لاحقًا.", "privateBadge": "خاص", "publicBadge": "عام"},
    nav: {
      cases: "حالاتي المحفوظة",
      account: "حسابي",
      label: "التنقل الرئيسي",
      home: "مواريث",
      interview: "ابدأ حالة",
      login: "تسجيل الدخول",
      signup: "إنشاء حساب",
      language: "اللغة",
      discardAndSignOut: "نعم، تجاهلها وسجّل الخروج",
    },
    interview: {
      heading: "ابدأ حالة ميراث",
      noscript: "تتطلب هذه الصفحة تفعيل جافاسكربت. يرجى تفعيله في المتصفح ثم إعادة تحميل الصفحة.",
      loading: "جارٍ التحميل…",
      start: "ابدأ الآن",
      starting: "جارٍ البدء…",
      started: "بدأت حالتك.",
      resumed: "أهلًا بعودتك. تمت متابعة حالتك.",
      deceasedHeading: "بيانات المتوفى",
      genderLegend: "جنس المتوفى",
      genderMale: "ذكر",
      genderFemale: "أنثى",
      estateLabel: "التركة القابلة للقسمة",
      estateHint: "اختياري، ويمكنك إضافته لاحقًا. أدخل المبلغ المتبقي بعد سداد الديون ونفقات التجهيز والدفن والوصايا. قد لا تكون الأموال المملوكة بالاشتراك أو التي حُدِّد لها مستفيد جزءًا من التركة.",
      currencyLabel: "عملة التركة",
      currencyHint: "اختر العملة التي أدخلت بها المبلغ. لا يُحوَّل المبلغ بين العملات أبدًا.",
      currencyAutomatic: "تلقائي: {label}",
      deceasedSave: "حفظ ومتابعة",
      deceasedCancel: "إلغاء",
      deceasedEdit: "تعديل بيانات المتوفى",
      deceasedSummary: "المتوفى",
      estateSummary: "التركة",
      estateNone: "لم تُدخل بعد",
      heirsHeading: "الورثة",
      heirsEmpty: "لا يوجد ورثة بعد. اضغط على صلة قرابة لإضافة وارث.",
      heirsListLabel: "الورثة المضافون",
      treeHeading: "شجرة العائلة",
      treeDeceased: "المتوفى",
      treeDiedBefore: {"male": "توفي قبله", "female": "توفيت قبله"},
      treeDiedLater: {"male": "توفي لاحقاً · تركة مستقلة", "female": "توفيت لاحقاً · تركة مستقلة"},
      treeNoShare: "لا نصيب في هذه الحالة",
      treeAddParent: "+ إضافة أحد الوالدين",
      treeAddSpouse: "+ إضافة الزوج أو الزوجة",
      treeFit: "ملاءمة الشجرة",
      treeZoomIn: "تكبير",
      treeZoomOut: "تصغير",
      treeZoomStatus: "التكبير {percent}",
      treeHint: "اسحب للتنقل في الشجرة. استخدم الأزرار للتكبير والتصغير.",
      heirRelationshipLabel: "صلة القرابة بالمتوفى",
      heirRelationshipPlaceholder: "اختر صلة القرابة",
      heirRelationshipBlocked: "{relationship} (لا نصيب في الإرث مع الأسرة المسجّلة حتى الآن)",
      heirMoreRelatives: "أقارب آخرون",
      heirMoreRelativesLabel: "صلة قرابة أخرى",
      addRelativesHeading: "إضافة أقارب",
      addGroupSpouse: "الزوجية",
      addGroupParents: "الوالدان",
      addGroupChildren: "الأبناء",
      addGroupSiblings: "الإخوة والأخوات",
      addRelative: "إضافة {relationship}",
      addRelativeHere: "أضف قريبًا هنا",
      addHereGroup: "الأقارب الذين يمكن إضافتهم إلى {person}",
      addHereNone: "لا يمكن إضافة أقارب هنا.",
      dropHere: "أفلت هنا",
      dropNotHere: "غير مسموح",
      notAllowedHere: "غير مسموح هنا: {reason}",
      positionNotAllowed: "لا يمكن إضافة {relationship} عند هذا الشخص.",
      conflictNotice: "تغيّرت هذه الحالة في نافذة أخرى. تُعرض الآن أحدث نسخة، ولم يُحفظ تغييرك الأخير.",
      heirNameLabel: "الاسم (اختياري)",
      heirEdit: "تعديل {heir}",
      heirRemove: "حذف {heir}",
      heirRemoveConfirm: "هل تريد حذف {heir}؟",
      heirRemoveYes: "نعم، احذف",
      heirRemoveNo: "إبقاء",
      heirNumbered: "{heir} رقم {n}",
      editClose: "إغلاق",
      statusLegend: "الحالة عند الوفاة",
      statusAlive: "على قيد الحياة عند الوفاة",
      statusDiedBefore: "توفي قبل المتوفى أو في الوقت نفسه معه",
      statusDiedLater: "توفي بعد المتوفى وقبل القسمة",
      laterDeathLimit: "يمكن أن تتضمن الحالة وفاتين لاحقتين على الأكثر.",
      openOwnEstate: "افتح التركة المستقلة: {heir}",
      laterDeathAddedMale: "توفي {heir} لاحقًا. افتح تركته المستقلة لإضافة ورثته.",
      laterDeathAddedFemale: "توفيت {heir} لاحقًا. افتحي تركتها المستقلة لإضافة ورثتها.",
      estateLevel: "مستوى التركة",
      removeImpactIntro: "سيُحذف معه أيضًا:",
      removeImpactEstate: "تركة {heir}",
      heirEditHeading: "تعديل بيانات الوارث",
      heirAdded: "تمت إضافة {heir}.",
      heirsAdded: "تمت إضافة {count} × {relationship}.",
      undoLastChange: "تراجع عن آخر تغيير",
      undoAction: "تراجع",
      undoDone: "تم التراجع عن آخر تغيير.",
      undoFailed: "تعذّر التراجع عن هذا التغيير. حاول مرة أخرى.",
      stepperFewer: "إنقاص عدد {relationship}",
      stepperMore: "زيادة عدد {relationship}",
      stepperCount: "عدد من سيُضاف ({relationship})",
      heirUpdated: "تم تعديل {heir}.",
      heirLinked: "تم ربط {heir} بشخص موجود في الحالة.",
      heirUnlinked: "أصبح {heir} شخصًا جديدًا.",
      linkSameAsLabel: "الشخص نفسه مثل…",
      linkNobody: "لا أحد آخر (شخص جديد)",
      heirRemoved: "تم حذف {heir}.",
      heirGone: "هذا الوارث لم يعد موجودًا. تم تحديث القائمة.",
      // Native-language review pending.
      deathMarked: "تم تسجيل وفاة {heir}؛ أضف ورثته.",
      deathUnmarked: "أُلغي تسجيل وفاة {heir}؛ وحُذف ورثته.",
      deathsNavLabel: "الوفيات في هذه الحالة",
      deathsFirst: "المتوفى الأول",
      deathSecond: "الوفاة الثانية",
      deathThird: "الوفاة الثالثة",
      deathLayerLabel: "{label} – {order}",
      heirsOfHeading: "ورثة {heir}",
      heirAlsoDied: "توفي أيضًا: {heir}",
      heirOpenLayer: "فتح ورثته: {heir}",
      heirDidNotDie: "لم يتوفَّ: {heir}",
      heirDidNotDieConfirm: "هل {heir} لم يتوفَّ؟ سيُحذف ورثته أيضًا.",
      heirDidNotDieYes: "نعم، لم يتوفَّ",
      heirRemoveConfirmDeceased: "هل تريد حذف {heir}؟ ستُحذف وفاته وورثته أيضًا.",
      relativesQuestion: "ما صلة هذا الشخص بالمتوفى اللاحق؟",
      relativesMotherQuestion: "من هي والدته؟",
      sharedFatherQuestion: "هل الزوج والد جميع الأبناء؟",
      relativesNone: "لا شيء مما سبق",
      relativesYes: "نعم",
      relativesNo: "لا",
      relativesSubmit: "متابعة",
      deathOrderQuestion: "من توفي أولًا؟",
      deathOrderSimultaneous: "في الوقت نفسه",
      deathOrderUnknown: "غير معروف",
      deathOrderCancel: "إلغاء",
      previewOf: "{heir} لدى {deceased}",
      previewLayerPrompt: "أضف ورثة لكل شخص متوفى لتظهر الأنصبة هنا.",
      formSaving: "جارٍ الحفظ…",
      startOverConfirm: "سيؤدي البدء من جديد إلى حذف المتوفى والورثة المدخلين في هذه الحالة. هل تريد المتابعة؟",
      startOverYes: "نعم، ابدأ من جديد",
      startOverNo: "لا، أبقِ حالتي",
      relationships: relationshipTerms("ar"),
      fieldErrors: {
        anchor: {
          not_allowed: "لم يعد من الممكن إضافة هذا القريب هناك.",
          schema_unsupported: "لا يمكن لهذه الحالة تسجيل من ينتمي إليه القريب بعد.",
        },
        status: {
          invalid: "اختر حالة صحيحة.",
          schema_unsupported: "لا يمكن لهذه الحالة تسجيل وفاة قبل المتوفى بعد.",
          first_estate_only: "لا يمكن تسجيل الوفاة قبل المتوفى إلا في التركة الأولى.",
          status_locked: "لا يمكن تغيير حالة هذا الشخص ما دام مرتبطًا أو له تركة خاصة.",
        },
        gender: {
          required: "اختر جنس المتوفى.",
          invalid: "اختر ذكرًا أو أنثى.",
          has_husband: "هناك زوج مسجّل في هذه الأسرة، فلا يمكن أن يكون المتوفى ذكرًا. احذف الزوج أو اختر أنثى.",
          has_wife: "هناك زوجة مسجّلة في هذه الأسرة، فلا يمكن أن يكون المتوفى أنثى. احذف الزوجة أو اختر ذكرًا.",
          has_both_spouses: "سُجّل زوج وزوجة معًا، وهذا لا يصح مع أي جنس للمتوفى. احذف أحدهما ثم احفظ.",
        },
        estate: {
          invalid: "أدخل مبلغًا صحيحًا بالأرقام وفاصلة عشرية واحدة على الأكثر، بدون فاصل للآلاف.",
          not_positive: "يجب أن يكون المبلغ أكبر من صفر.",
          too_large: "المبلغ كبير جدًا. الحد الأقصى 15 رقمًا قبل الفاصلة.",
          decimals: "يُسمح بخانتين عشريتين على الأكثر.",
          currency_precision: "لا تسمح هذه العملة بهذا العدد من الخانات العشرية. عدّل المبلغ أو اختر عملة أخرى.",
        },
        currency: {
          invalid_currency: "اختر عملة من القائمة.",
          offsets_precision: "في هدية أو وصية مسجّلة خانات عشرية أكثر مما تسمح به هذه العملة. عدّل تلك المبالغ أولًا.",
        },
        relationship: {
          // Native-language review pending.
          gender_locked: "هذا الشخص مرتبط بسجل آخر أو مسجل ضمن الوفيات، لذا لا يمكن تغيير جنسه. يرجى اختيار صلة قرابة من الجنس نفسه.",
          lineage_locked: "هناك قريب آخر مسجّل من خلال هذا الشخص، لذا لا يمكن اختيار هذه الصلة. أزل ذلك القريب أولًا.",
          required: "اختر صلة القرابة.",
          invalid: "اختر صلة قرابة من القائمة.",
          second_father: "يمكن تسجيل أب واحد فقط. عدّل الأب المسجّل، أو اختر صلة قرابة أخرى لهذا القريب.",
          second_mother: "يمكن تسجيل أم واحدة فقط. عدّل الأم المسجّلة، أو اختر صلة قرابة أخرى لهذا القريب.",
          second_husband: "يمكن تسجيل زوج واحد فقط. عدّل الزوج المسجّل، أو اختر صلة قرابة أخرى لهذا القريب.",
          second_grandfather: "يمكن تسجيل جد واحد فقط. عدّل الجد المسجّل، أو اختر صلة قرابة أخرى لهذا القريب.",
          second_paternal_grandmother: "يمكن تسجيل جدة لأب واحدة فقط. عدّل الجدة لأب المسجّلة، أو اختر صلة قرابة أخرى لهذا القريب.",
          second_maternal_grandmother: "يمكن تسجيل جدة لأم واحدة فقط. عدّل الجدة لأم المسجّلة، أو اختر صلة قرابة أخرى لهذا القريب.",
          second_maternal_grandfather: "يمكن تسجيل جد لأم واحد فقط. عدّل الجد لأم المسجّل، أو اختر صلة قرابة أخرى لهذا القريب.",
          fifth_wife: "لا يزيد عدد الزوجات على أربع. عدّل إحدى الزوجات المسجّلات أو احذفها، أو اختر صلة قرابة أخرى لهذا القريب.",
          husband_of_male: "المتوفى مسجّل ذكرًا، ولا يكون للذكر زوج. اختر «زوجة» إن كنت تقصد القرينة، أو صحّح جنس المتوفى.",
          wife_of_female: "المتوفى مسجّل أنثى، ولا تكون للأنثى زوجة. اختر «زوج» إن كنت تقصد القرين، أو صحّح جنس المتوفى.",
        },
        // Native-language review pending.
        relatives: { required: "يرجى الإجابة عن أسئلة القرابة.", invalid: "اختر إجابة من الخيارات المعروضة." },
        empty: { invalid: "تعذرت قراءة هذا الطلب." },
        same_as: {
          gender_mismatch: "جنس الشخص المختار مختلف. يرجى اختيار شخص من الجنس نفسه أو تصحيح صلة القرابة.",
          not_alive: "لم يكن الشخص المختار على قيد الحياة عند هذه الوفاة. يرجى اختيار شخص كان حيًا آنذاك.",
          already_linked: "هذا الشخص موجود بالفعل ضمن هؤلاء الورثة. يرجى تعديل السجل الموجود أو اختيار شخص آخر.",
          not_allowed: "لا يمكن ربط هذا القريب بشخص آخر هنا.",
        },
        death: {
          order_required: "يلزم تحديد ترتيب هاتين الوفاتين. يرجى تحديد الشخص الذي توفي أولًا.",
          simultaneous: "الوفيات المتزامنة غير مدعومة. يرجى التحقق من ترتيب الوفاة والمتابعة فقط إذا كان معلومًا.",
          unknown: "ترتيب الوفاة المجهول غير مدعوم. يرجى التحقق من الشخص الذي توفي أولًا قبل المتابعة.",
          order_conflict: "ترتيب الوفاة المختار يتعارض مع الورثة المسجلين. يرجى مراجعة الترتيب وورثة كل شخص توفي.",
          limit: "تتضمن الحالة وفاتين لاحقتين بالفعل، وهو الحد المدعوم. يرجى إزالة وفاة مسجلة قبل إضافة أخرى.",
          already_deceased: "هذا الشخص مسجل ضمن الوفيات بالفعل. يرجى تعديل الوفاة المسجلة.",
        },
        name: { invalid: "الاسم يحتوي على رموز غير مسموحة.", too_long: "الاسم أطول من 100 حرف." },
        heirs: { limit: "بلغت الحد الأقصى وهو 50 وارثًا." },
        case: { deceased_required: "أدخل بيانات المتوفى أولًا." },
      },
      madhabLabel: "المذهب",
      madhabChange: "تغيير المذهب",
      madhabLegend: "اختر المذهب لهذه الحالة",
      madhabDefaultNotice: "تم اختيار المذهب الحنبلي افتراضيًا. اختر مذهبًا آخر إذا كان ينطبق على هذه الحالة.",
      madhabContinue: "متابعة",
      madhabCancel: "إبقاء الاختيار الحالي",
      madhabSaving: "جارٍ الحفظ…",
      madhabs: madhabTerms("ar"),
      existing: "لديك حالة قائمة. هل تريد المتابعة أم البدء من جديد؟",
      resume: "متابعة حالتي",
      startOver: "البدء من جديد",
      expired: "انتهت صلاحية حالتك السابقة. يمكنك بدء حالة جديدة.",
      expiredTitle: "انتهت صلاحية هذه الحالة",
      expiredLifetime: "تُحفظ الحالات غير المحفوظة في «حالاتي المحفوظة» لمدة 24 ساعة بعد آخر تغيير.",
      openFailed: "تعذّر فتح الحالة المحددة.",
      backToCases: "العودة إلى حالاتي المحفوظة",
      throttled: "عدد المحاولات كبير جدًا. يرجى المحاولة لاحقًا.",
      failed: "تعذر الاتصال بالخدمة. يرجى المحاولة مرة أخرى.",
      currencyFit: "لم يتغير شيء. صحّح مبلغ التركة أو مبالغ الهدايا والوصايا أولًا، ثم أعد المحاولة.",
      retry: "إعادة المحاولة",
      recheck: "التحقق مرة أخرى",
      previewHeading: "معاينة الأنصبة",
      previewPrompt: "أضف وارثًا لتظهر الأنصبة هنا.",
      previewWaiting: "جارٍ تحديث المعاينة…",
      previewReadyCount: "عدد الورثة: {count}. الأنصبة جاهزة.",
      previewStillWorking: "ما زال تحديث المعاينة جاريًا…",
      offlineEditing: "أنت غير متصل بالإنترنت. أعد الاتصال لمتابعة التعديل.",
      previewSchool: "محسوبة وفق المذهب {school}. هذه معاينة وليست حكمًا نهائيًا.",
      schoolsAgree: "النتيجة نفسها في المذاهب السنية الأربعة",
      schoolsDiffer: "تختلف المذاهب في هذه الحالة",
      schoolsDifferBecause: "بسبب:",
      chooseSchool: "أي مذهب فقهي تتبع؟",
      previewUpdated: "تم تحديث معاينة الأنصبة.",
      previewShare: "النصيب",
      previewAmount: "المبلغ",
      previewNoShare: "لا نصيب له في هذه الحالة.",
      previewUnallocated: "الباقي غير الموزع على أي وارث",
      previewRounding: "فرق التقريب",
      previewUnavailable: "المعاينة غير متاحة لهذه الحالة. يمكنك متابعة إضافة الورثة.",
      previewReasons: refusalTerms("ar"),
      previewFailed: "تعذّر تحميل المعاينة. بيانات الأسرة محفوظة، ويمكنك المتابعة.",
      previewThrottled: "طلبات المعاينة كثيرة الآن. ستُجرَّب المعاينة مجددًا عند الحفظ التالي، ويمكنك المتابعة.",
      previewGone: "لا معاينة لهذه الحالة لأنها تغيّرت في نافذة أخرى.",
      previewExpired: "هذه الحالة لم تعد متاحة. أعد تحميل الصفحة للمتابعة.",
      previewRetry: "إعادة تحميل المعاينة",
      previewResultsLink: "عرض النتائج الكاملة",
      unsavedNotice: "التغييرات لم تُحفظ في حالاتي بعد.",
      unsavedLink: "عرض النتائج الكاملة للحفظ",
      startOverUnsaved: "وسيُفقد ما لم يُحفظ من تغييرات في حالتك المحفوظة.",
      autosaveNeedsHeirs: "أضف وارثًا واحدًا على الأقل ليتم الحفظ في حالاتي.",
      autosaveUnavailable: "لم تعد هذه الحالة المحفوظة متاحة، فلن تُحفظ التغييرات تلقائيًا.",
      contactHelp: "هل تحتاج مساعدة؟ تواصل مع الدعم",
      countryLawLink: "احسب وفق قانون بلد",
      countryLawHeading: "اختر قانون بلد",
      countryLawLoading: "جارٍ تحميل قوانين البلدان…",
      countryLawNone: "لا يتوافر قانون بلد حتى الآن.",
      countryLawLoadFailed: "تعذّر تحميل قوانين البلدان.",
      countryLawBack: "العودة إلى المذاهب الأربعة",
      countryLawBeta: "تجريبي",
      countryLawBetaNote: "تجريبي: لم يراجع عالم مؤهل هذه القواعد بعد.",
      countryLawGone: "قانون هذا البلد لم يعد متاحًا.",
      countryLawUncited: "لا يستطيع قانون هذا البلد الاستشهاد بقاعدة تحتاجها هذه الأسرة، لذلك لا تُعرض أي أنصبة.",
      bequestPromptLabel: "الوصية الواجبة وفق قانون بلد",
      bequestPromptNotNow: "ليس الآن",
      bequestPromptDismissFailed: "تعذّر حفظ هذا الاختيار، وما زال الاقتراح ظاهرًا. حاول مرة أخرى.",
      bequest: {
        beneficiaryNote: term("ar", "bequest.beneficiary_note"),
        beneficiaries: term("ar", "bequest.beneficiaries"),
        stepsHeading: term("ar", "bequest.steps_heading"),
        stepsToggle: term("ar", "bequest.steps_toggle"),
        source: term("ar", "bequest.source"),
      },
      countryFacts: {
        heading: "أسئلة يحتاج إليها قانون هذا البلد",
        estateHeading: "لتركة {name}",
        legends: { sect: "هل كان المتوفى سنيًا؟", pregnancy: "هل هناك جنين لم يولد بعد قد يرث؟", killing: "هل قتل أحد الورثة المتوفى؟", mixed_religion: "هل يختلف دين المتوفى عن دين أحد ورثته؟", unknown_death_order: "هل يُجهل من مات أولًا؟" },
        yes: "نعم",
        no: "لا",
        sect: { sunni: "سني", shia: "شيعي", other_religion: "دين آخر", unknown: "غير معروف" },
        offsets: {
          heading: "الهبات والوصايا السابقة",
          estateNote: "أدخل مبلغ التركة بعد خصم الديون وتكاليف الدفن، ولا تخصم الوصية الواجبة ولا الوصايا الاختيارية المذكورة هنا، لأن الحساب يستبعدها بنفسه.",
          legendGift: "هبة لـ{name} في حياة المتوفى",
          legendBequest: "وصية اختيارية لـ{name}",
          none: "لا شيء",
          amount: "مبلغ",
          amountLabel: "المبلغ بالريال السعودي",
          amountLabelCurrency: "المبلغ بعملة {currency}",
          save: "حفظ",
          estateRequired: "المبلغ أكبر من صفر، لذلك يحتاج الحساب إلى مبلغ التركة. أضفه في بيانات المتوفى.",
          errors: { invalid: "أدخل رقمًا مثل 1250 أو 1250.50.", decimals: "استخدم منزلتين عشريتين على الأكثر.", currency_precision: "هذا المبلغ فيه خانات عشرية أكثر مما تسمح به العملة المختارة.", too_large: "هذا المبلغ كبير جدًا.", generic: "تعذر الحفظ. حاول مرة أخرى." },
        },
      },
      autosavePinChanged: "احفظ للاحتفاظ بنسخة قانون البلد الجديدة في حالاتي.",
      countryRecalcNotice: "توجد نسخة أحدث من قانون {country} ({newer}). تستخدم هذه الحالة نسخة {pinned}. هل تريد إعادة الحساب؟",
      countryRecalculate: "إعادة الحساب",
      countryPinnedLine: "قانون البلد: {country}، نسخة {date}",
      countrySharedNewer: "توجد نسخة أحدث من قانون هذا البلد ({date}). لا يستطيع إعادة الحساب إلا مالك الحالة.",
    },
    results: {
      save: "حفظ",
      shareAction: "مشاركة",
      whatsappAction: "واتساب",
      saving: "جارٍ الحفظ",
      saved: "تم الحفظ في حالاتي",
      saveError: "تعذر الحفظ. عائلتك ما زالت هنا. حاول مرة أخرى.",
      saveNeedsSchool: "اختر المذهب قبل الحفظ.",
      saveConflict: "تغيّرت هذه الحالة في مكان آخر. عائلتك ما زالت هنا.",
      saveRetry: "إعادة المحاولة",
      conflictOpenLatest: "فتح أحدث نسخة",
      conflictSaveAsNew: "حفظ كحالة جديدة",
      conflictBusy: "جارٍ التنفيذ…",
      conflictOpenFailed: "تعذر فتح أحدث نسخة. عائلتك ما زالت هنا. حاول مرة أخرى.",
      conflictCreateFailed: "تعذر الحفظ كحالة جديدة. عائلتك ما زالت هنا. حاول مرة أخرى.",
      copyName: "{name} (نسخة)",
      nameTitle: "سمِّ هذه الحالة",
      nameLabel: "اسم الحالة",
      nameCounter: "{count} / 100",
      nameTooLong: "الاسم أطول من 100 حرف.",
      nameInvalid: "هذا الاسم غير مقبول. غيّره وحاول مرة أخرى.",
      nameSubmit: "حفظ",
      nameCancel: "إلغاء",
      authTitle: "سجّل الدخول أو أنشئ حسابًا للمتابعة",
      signIn: "تسجيل الدخول",
      createAccount: "إنشاء حساب",
      close: "إغلاق",
      pdfDownload: "تنزيل PDF (مسودة)",
      pdfBusy: "جارٍ إنشاء المسودة…",
      pdfRetry: "إعادة محاولة التنزيل",
      pdfFailed: "تعذر تنزيل المسودة. حاول مجددًا.",
      pdfUnavailable: "ارجع إلى المقابلة وتحقق من الحالة قبل التنزيل.",
      pdfThrottled: "طلبات كثيرة. انتظر ثم حاول مجددًا.",
      pdfTimeout: "انتهت مهلة التنزيل. حاول مجددًا.",
      heading: "النتائج",
      loading: "جارٍ تحميل النتائج…",
      loadFailed: "تعذّر تحميل الحالة. حاول مرة أخرى.",
      loadRetry: "إعادة المحاولة",
      emptyCase: "لا توجد حالة لعرض نتائجها.",
      incompleteCase: "الحالة غير مكتملة: أضف المذهب والمتوفى والورثة في المقابلة لتظهر النتائج.",
      startInterview: "ابدأ المقابلة",
      backToInterview: "العودة إلى المقابلة",
      school: "محسوبة وفق المذهب {school}.",
      sharesHeading: "الأنصبة",
      share: "النصيب",
      percent: "النسبة",
      kirat: "القراريط (من 24)",
      amount: "المبلغ",
      noShare: "لا نصيب له في هذه الحالة.",
      proofToggleFor: "كيف حُسب نصيب {heir}",
      proofToggle: "كيف حُسب هذا النصيب",
      proofRule: "القاعدة",
      proofCondition: "الشرط",
      proofBlockedBy: "الحجب",
      proofSchoolRule: "قاعدة المذهب",
      proofOption: "الخيار",
      proofFraction: "الفرض المقدّر",
      proofVerse: "الآية",
      proofSource: "المصدر",
      stepsHeading: "خطوات الحساب",
      schoolRulesHeading: "قواعد المذهب المطبّقة",
      layeredNote: "شرح الأنصبة في حالات الوفيات المتعاقبة غير متاح بعد.",
      familyHeading: "الأسرة",
      table: {
        caption: "جدول المسألة",
        death: "الوفاة {n}",
        deceasedShare: "سهام المتوفى",
        multiplier: "المضاعف",
        jamia: "الجامعة",
        noShare: "لا نصيب",
        unallocated: "غير موزع",
        tamathul: "تماثل",
        tawafuq: "توافق",
        tabayun: "تباين",
        name: "الاسم",
        relation: "القرابة",
        prescribed: "الفرض",
        residuary: "عصبة",
        blocked: "محجوب",
        total: "المجموع",
        percent: "النسبة",
        kirat: "القراريط (من 24)",
        amount: "المبلغ",
        noteFor: "كيف حُسب نصيب {heir}",
        noteTitle: "تفسير نصيب {heir}",
        noteHint: "مرّر المؤشر أو ركّز أو انقر على وريث لعرض تفسير نصيبه. اضغط Esc للإغلاق.",
      },
      contactHelp: "هل تحتاج مساعدة؟ تواصل مع الدعم",
    },
    cta: "ابدأ حالة الآن",
    pageError: { title: "لم يتم تحميل هذه الصفحة بشكل صحيح", body: "أعد تحميل الصفحة للمتابعة. إجاباتك المحفوظة باقية.", reload: "إعادة تحميل الصفحة", interview: "العودة إلى المقابلة" },
    footer: {
      "label": "معلومات الموقع",
      "about": "من نحن",
      "terms": "الأحكام و الشروط",
      "privacy": "سياسة الخصوصية",
      "note": "مواريث أداة مساعدة على الحساب وليست فتوى ولا استشارة قانونية.",
      "contact": "تواصل معنا",
      "whatsapp": "واتساب",
      "whatsappGreeting": "مرحبًا، أحتاج مساعدة في مواريث.",
    },
    contact: {
      heading: "تواصل مع الدعم",
      topicLabel: "موضوع الاستفسار",
      messageLab: "رسالتك",
      messageHint: "صِف استفسارك أو مشكلتك",
      emailLabel: "البريد الإلكتروني",
      caseLinkLabel: "رابط الحالة (اختياري)",
      caseLinkHint: "إذا كان استفسارك يتعلق بحالة محددة، الصق رابطها هنا",
      submit: "إرسال",
      submitting: "جارٍ الإرسال…",
      successSent: "تم استلام طلبك. رقم التذكرة: #{number}. تم إرسال تأكيد إلى بريدك الإلكتروني.",
      successPending: "تم استلام طلبك. رقم التذكرة: #{number}. ستصلك رسالة التأكيد قريبًا.",
      whatsappLabel: "تواصل عبر واتساب",
      whatsappGreeting: "مرحبًا، أحتاج مساعدة في مواريث.",
      retryAt: "طلبات كثيرة. حاول مرة أخرى بعد {time}.",
      errorNetwork: "تعذّر الاتصال بالخادم. لم يُرسَل طلبك.",
      errorRejected: "لم نتمكن من معالجة طلبك. تأكد من التفاصيل وحاول مرة أخرى.",
      errorUnknown: "حدث خطأ غير متوقع. يرجى المحاولة مرة أخرى.",
      fieldRequired: "هذا الحقل مطلوب.",
      fieldInvalid: "لا يمكن قبول هذه القيمة. تحقّق منها وحاول مرة أخرى.",
      topicInvalid: "اختر موضوعًا من القائمة.",
      messageTooLong: "رسالتك طويلة جدًا. اختصرها إلى {limit} حرف أو أقل.",
      emailInvalid: "أدخل بريدًا إلكترونيًا صالحًا، مثل name@example.com.",
      caseLinkInvalid: "أدخل رابطًا كاملًا يبدأ بـ https://.",
      caseLinkTooLong: "هذا الرابط طويل جدًا.",
      loadError: "تعذّر تحميل النموذج.",
      characterCount: "{count} / {limit}",
    },
  },
  en: {
    supportDeletion: { heading: "Delete your support Ticket", explanation: "Pressing the button below permanently deletes your support Ticket and all its messages. This cannot be undone.", confirm: "Delete the Ticket permanently", working: "Deleting...", deleted: "The Ticket and all its messages have been deleted.", invalid: "This link is invalid, has expired or was already used.", contactLink: "Contact us", error: "We could not delete the Ticket right now. Please try again.", retry: "Try again" },
    account: { heading: "Account", save: "Save changes", saved: "Your changes have been saved.", passwordLink: "Change password", emailNote: "Your email address cannot be changed here.", contactLink: "Contact us to change it" },
    auth: {"change": "Change password", "old_password": "Current password", "noPassword": "This account signs in with Facebook or LinkedIn and has no password to change.", "passwordRequirements": "Use at least 8 characters, avoid similarity to your username and common passwords, and do not use only numbers.", "login": "Sign in", "signup": "Create account", "reset": "Reset password", "confirm": "Choose a new password", "username": "Username", "email": "Email address", "password": "Password", "password2": "Confirm password", "new_password1": "New password", "new_password2": "Confirm new password", "pending": "Please wait...", "throttled": "Please try again later.", "error": "Unable to connect. Please try again.", "invalid": "This reset link is invalid or has expired.", "sent": "If an account exists, we have sent password reset instructions.", "complete": "Your password has been changed.", "facebook": "Facebook", "linkedin": "LinkedIn", "socialError": "Social sign in failed. Please try again.", "logout": "Sign out"},
    invites: {"heading": "Invitation to view a draft", "email": "Email address", "send": "Send invitation", "sent": "Invitation sent.", "error": "That did not work. Please try again.", "list": "Invitations", "pending": "Pending", "accepted": "Accepted", "expired": "Expired", "expires": "Expires", "revoke": "Revoke invitation", "received": "Shared with me", "owner": "Case owner", "empty": "No shared cases.", "open": "View draft", "accept": "Accept invitation"},
    title: "Mawareeth",
    checking: "Checking the connection to the service…",
    connected: "Connected to the service.",
    unavailable: "The service is unavailable right now. Please try again later.",
    cases: {"heading": "My saved cases", "empty": "No saved cases yet.", "error": "Could not load or open the case. Please try again.", "signIn": "Sign in to see your saved cases.", "open": "Open", "updated": "Updated", "heirs": "Heirs", "draft": "Draft", "discardTitle": "Discard unsaved changes?", "discardBody": "Changes to your current case that are not saved to My cases will be lost.", "discardYes": "Yes, discard and open", "discardNo": "No, keep my current case", "sortLabel": "Sort by", "sortRecent": "Last changed", "sortName": "Name", "rename": "Rename {name}", "renameSave": "Save", "renameCancel": "Cancel", "renameSaving": "Saving…", "renameFailed": "Could not rename the case. Please try again.", "renameConflict": "This case was changed elsewhere. The stored name is shown and your text is kept; press Save to try again.", "retry": "Retry", "loading": "Loading your saved cases…", "untitled": "Untitled case", "newCase": "Start a new case", "newCaseFailed": "Could not start a new case. Please try again.", "discardConfirmNew": "Yes, discard and start a new case", "delete": "Delete {name}", "deleteTitle": "Delete “{name}”?", "deleteBody": "This cannot be undone. Anyone this case was shared with loses access, and its share links and invitations stop working at once.", "deleteConfirm": "Yes, delete the case", "deleteCancel": "No, keep the case", "deleting": "Deleting…", "deleted": "The case was deleted.", "deleteFailed": "Could not delete the case. Please try again."},
    share: {"heading": "Share links", "preparing": "Creating the link…", "created": "Private link created. Copy it now; it is shown only once.", "urlLabel": "Share link", "copy": "Copy link", "copied": "Copied.", "copyFailed": "Could not copy. Select the link and copy it by hand.", "createError": "Could not create the link. Please try again.", "listHeading": "Current links", "none": "No active links.", "privateBadge": "Private", "publicBadge": "Public", "expires": "Expires", "expired": "Expired", "makePublic": "Make public", "makePrivate": "Make private", "revoke": "Revoke", "actionError": "That did not work. Please try again.", "warningTitle": "Warning: public link", "warningBody": "Anyone with this link can see private family information without signing in. Make it public only if you accept that.", "warningConfirm": "I understand, make it public", "cancel": "Cancel", "whatsappReady": "Your private link is ready to send on WhatsApp.", "whatsappOpen": "Open WhatsApp", "whatsappUnavailable": "WhatsApp could not be opened here. Copy the link above and send it another way."},
    shared: {"heading": "Shared case", "loading": "Loading the shared case…", "signInTitle": "Sign in to view this shared case.", "signIn": "Sign in", "createAccount": "Create account", "unavailable": "This link is unavailable.", "error": "Could not load the shared case.", "retry": "Try again", "banner": "Draft, not certified. Preliminary results for information only; not a fatwa or legal ruling.", "readOnly": "Read-only view of the owner's latest saved case. You cannot edit or rename it here.", "throttled": "Too many requests. Try again later.", "privateBadge": "Private", "publicBadge": "Public"},
    nav: {
      cases: "My saved cases",
      account: "Account",
      label: "Main navigation",
      home: "Mawareeth",
      interview: "Start a case",
      login: "Log in",
      signup: "Sign up",
      language: "Language",
      discardAndSignOut: "Yes, discard and sign out",
    },
    interview: {
      heading: "Start an inheritance case",
      noscript: "This page needs JavaScript. Please turn it on in your browser and reload the page.",
      loading: "Loading…",
      start: "Start now",
      starting: "Starting…",
      started: "Your case has started.",
      resumed: "Welcome back. Your case has been resumed.",
      deceasedHeading: "About the deceased",
      genderLegend: "Gender of the deceased",
      genderMale: "Male",
      genderFemale: "Female",
      estateLabel: "Estate to divide",
      estateHint: "Optional; you can add it later. Enter the amount left after debts, funeral costs and bequests. Jointly owned assets and assets with a named beneficiary may not form part of the estate.",
      currencyLabel: "Estate currency",
      currencyHint: "The amount you enter is in this currency. It is never converted.",
      currencyAutomatic: "Automatic: {label}",
      deceasedSave: "Save and continue",
      deceasedCancel: "Cancel",
      deceasedEdit: "Edit the deceased",
      deceasedSummary: "The deceased",
      estateSummary: "Estate to divide",
      estateNone: "Not entered yet",
      heirsHeading: "Heirs",
      heirsEmpty: "No heirs yet. Press a relationship to add one.",
      heirsListLabel: "Heirs added",
      treeHeading: "Family tree",
      treeDeceased: "The deceased",
      treeDiedBefore: {"male": "Died before", "female": "Died before"},
      treeDiedLater: {"male": "Died later · own estate", "female": "Died later · own estate"},
      treeNoShare: "No share in this case",
      treeAddParent: "+ Add parent",
      treeAddSpouse: "+ Add spouse",
      treeFit: "Fit tree",
      treeZoomIn: "Zoom in",
      treeZoomOut: "Zoom out",
      treeZoomStatus: "Zoom {percent}",
      treeHint: "Drag to move around the tree. Use the buttons to zoom.",
      heirRelationshipLabel: "Relationship to the deceased",
      heirRelationshipPlaceholder: "Choose a relationship",
      heirRelationshipBlocked: "{relationship} (does not inherit with the family so far)",
      heirMoreRelatives: "More relatives",
      heirMoreRelativesLabel: "Other relationship",
      addRelativesHeading: "Add relatives",
      addGroupSpouse: "Spouse",
      addGroupParents: "Parents",
      addGroupChildren: "Children",
      addGroupSiblings: "Siblings",
      addRelative: "Add {relationship}",
      addRelativeHere: "Add relative here",
      addHereGroup: "Relatives to add to {person}",
      addHereNone: "No relatives can be added here.",
      dropHere: "Drop here",
      dropNotHere: "Not allowed",
      notAllowedHere: "Not allowed here: {reason}",
      positionNotAllowed: "{relationship} cannot be added at this person.",
      conflictNotice: "This case changed in another tab. The latest version is shown, and your last change was not saved.",
      heirNameLabel: "Name (optional)",
      heirEdit: "Edit {heir}",
      heirRemove: "Remove {heir}",
      heirRemoveConfirm: "Remove {heir}?",
      heirRemoveYes: "Yes, remove",
      heirRemoveNo: "Keep",
      heirNumbered: "{heir} {n}",
      editClose: "Close",
      statusLegend: "Status at the death",
      statusAlive: "Alive at death",
      statusDiedBefore: "Died before or at the same time as the deceased",
      statusDiedLater: "Died after the deceased, before division",
      laterDeathLimit: "A case can hold up to two later deaths.",
      openOwnEstate: "Open own estate: {heir}",
      laterDeathAddedMale: "{heir} died later. Open own estate to add his heirs.",
      laterDeathAddedFemale: "{heir} died later. Open own estate to add her heirs.",
      estateLevel: "Estate level",
      removeImpactIntro: "This also removes:",
      removeImpactEstate: "The estate of {heir}",
      heirEditHeading: "Edit heir",
      heirAdded: "{heir} added.",
      heirsAdded: "{count} × {relationship} added.",
      undoLastChange: "Undo last change",
      undoAction: "Undo",
      undoDone: "Last change undone.",
      undoFailed: "That change could not be undone. Try again.",
      stepperFewer: "One fewer {relationship}",
      stepperMore: "One more {relationship}",
      stepperCount: "Number of {relationship} to add",
      heirUpdated: "{heir} updated.",
      heirLinked: "{heir} linked to a person already in the case.",
      heirUnlinked: "{heir} is now a new person.",
      linkSameAsLabel: "Same person as…",
      linkNobody: "Nobody else (a new person)",
      heirRemoved: "{heir} removed.",
      heirGone: "That heir no longer exists. The list has been refreshed.",
      // Successive deaths (Story 1.7b).
      deathsNavLabel: "The deaths in this case",
      deathsFirst: "First deceased",
      deathSecond: "2nd death",
      deathThird: "3rd death",
      deathLayerLabel: "{label} ({order})",
      deathMarked: "{heir} is marked as having died; add their heirs.",
      deathUnmarked: "{heir} is no longer marked as having died; their heirs were removed.",
      heirsOfHeading: "Heirs of {heir}",
      heirAlsoDied: "Also died: {heir}",
      heirOpenLayer: "Open their heirs: {heir}",
      heirDidNotDie: "Did not die: {heir}",
      heirDidNotDieConfirm: "{heir} did not die? Their heirs will be removed too.",
      heirDidNotDieYes: "Yes, did not die",
      heirRemoveConfirmDeceased: "Remove {heir}? Their death and their heirs will be removed too.",
      relativesQuestion: "How is this person related to the later deceased?",
      relativesMotherQuestion: "Who is their mother?",
      sharedFatherQuestion: "Is the husband the father of all the children?",
      relativesNone: "None of these",
      relativesYes: "Yes",
      relativesNo: "No",
      relativesSubmit: "Continue",
      deathOrderQuestion: "Who died first?",
      deathOrderSimultaneous: "At the same time",
      deathOrderUnknown: "Not known",
      deathOrderCancel: "Cancel",
      previewOf: "{heir} of {deceased}",
      previewLayerPrompt: "Add heirs for each person who died to see the shares here.",
      formSaving: "Saving…",
      startOverConfirm: "Starting over deletes the deceased and the heirs entered in this case. Do you want to continue?",
      startOverYes: "Yes, start over",
      startOverNo: "No, keep my case",
      relationships: relationshipTerms("en"),
      fieldErrors: {
        anchor: {
          not_allowed: "That relative can no longer be added there.",
          schema_unsupported: "This case cannot record who a relative belongs to yet.",
        },
        status: {
          invalid: "Choose a valid status.",
          schema_unsupported: "This case cannot record a death before the deceased yet.",
          first_estate_only: "A death before the deceased can be set only in the first estate.",
          status_locked: "This person's status cannot change while they are linked or have their own estate.",
        },
        gender: {
          required: "Choose the gender of the deceased.",
          invalid: "Choose male or female.",
          has_husband: "A husband is saved in this family, so the deceased cannot be male. Remove the husband, or choose female.",
          has_wife: "A wife is saved in this family, so the deceased cannot be female. Remove the wife, or choose male.",
          has_both_spouses: "A husband and a wife are both saved, which fits neither gender. Remove one of them, then save.",
        },
        estate: {
          invalid: "Enter a valid amount using digits and at most one decimal separator. Do not use thousands separators.",
          not_positive: "The amount must be greater than zero.",
          too_large: "The amount is too large. Use at most 15 digits before the decimal point.",
          decimals: "Use at most 2 decimal places.",
          currency_precision: "This currency does not allow that many decimal places. Change the amount or choose another currency.",
        },
        currency: {
          invalid_currency: "Choose a currency from the list.",
          offsets_precision: "A saved gift or bequest has more decimal places than this currency allows. Change those amounts first.",
        },
        relationship: {
          gender_locked: "This person is linked or recorded as deceased, so their gender cannot change. Choose a relationship with the same gender.",
          lineage_locked: "Another relative is recorded through this person, so this relationship cannot be chosen. Remove that relative first.",
          required: "Choose a relationship.",
          invalid: "Choose a relationship from the list.",
          second_father: "Only one father can be recorded. Edit the saved father, or choose another relationship for this relative.",
          second_mother: "Only one mother can be recorded. Edit the saved mother, or choose another relationship for this relative.",
          second_husband: "Only one husband can be recorded. Edit the saved husband, or choose another relationship for this relative.",
          second_grandfather: "Only one grandfather can be recorded. Edit the saved grandfather, or choose another relationship for this relative.",
          second_paternal_grandmother: "Only one paternal grandmother can be recorded. Edit the saved paternal grandmother, or choose another relationship for this relative.",
          second_maternal_grandmother: "Only one maternal grandmother can be recorded. Edit the saved maternal grandmother, or choose another relationship for this relative.",
          second_maternal_grandfather: "Only one maternal grandfather can be recorded. Edit the saved maternal grandfather, or choose another relationship for this relative.",
          fifth_wife: "At most four wives can be recorded. Edit or remove one of the saved wives, or choose another relationship for this relative.",
          husband_of_male: "The deceased is recorded as male, and a male has no husband. Choose wife if you meant the spouse, or correct the gender of the deceased.",
          wife_of_female: "The deceased is recorded as female, and a female has no wife. Choose husband if you meant the spouse, or correct the gender of the deceased.",
        },
        relatives: { required: "Please answer the relationship questions.", invalid: "Choose one of the offered answers." },
        empty: { invalid: "That request could not be read." },
        same_as: {
          gender_mismatch: "The selected person has a different gender. Choose a person with the same gender, or correct the relationship.",
          not_alive: "The selected person was not alive at this death. Choose someone who was alive then.",
          already_linked: "This person is already included among these heirs. Edit the existing entry, or choose another person.",
          not_allowed: "This relative cannot be linked to another person here.",
        },
        death: {
          order_required: "The order of these deaths is needed. Choose which person died first.",
          simultaneous: "Simultaneous deaths are not supported. Check the death order; continue only if it is known.",
          unknown: "An unknown death order is not supported. Check which person died first before continuing.",
          order_conflict: "The chosen death order conflicts with the recorded heirs. Check the order and the heirs of each person who died.",
          limit: "This case already has two later deaths, the supported limit. Remove a recorded death before adding another.",
          already_deceased: "This person is already recorded as deceased. Edit the existing death instead.",
        },
        name: {
          invalid: "The name contains characters that are not allowed.",
          too_long: "The name is longer than 100 characters.",
        },
        heirs: { limit: "You have reached the limit of 50 heirs." },
        case: { deceased_required: "Enter the deceased first." },
      },
      madhabLabel: "School of law",
      madhabChange: "Change Madhab",
      madhabLegend: "Choose the school of law (Madhab) for this case",
      madhabDefaultNotice: "Hanbali is selected by default. Choose another school if it applies to this case.",
      madhabContinue: "Continue",
      madhabCancel: "Keep current choice",
      madhabSaving: "Saving…",
      madhabs: madhabTerms("en"),
      existing: "You already have a case in progress. Would you like to resume it or start over?",
      resume: "Resume my case",
      startOver: "Start over",
      expired: "Your previous case has expired. You can start a new one.",
      expiredTitle: "This case has expired",
      expiredLifetime: "Cases that are not saved to My cases are kept for 24 hours after the last change.",
      openFailed: "The selected case could not be opened.",
      backToCases: "Back to My cases",
      throttled: "Too many attempts. Please try again later.",
      failed: "We could not reach the service. Please try again.",
      currencyFit: "Nothing was changed. Correct the estate amount or the gift and bequest amounts first, then try again.",
      retry: "Try again",
      recheck: "Check again",
      previewHeading: "Share preview",
      previewPrompt: "Add an heir to see the shares here.",
      previewWaiting: "Updating the preview…",
      previewReadyCount: "Heirs: {count}. Shares ready.",
      previewStillWorking: "Still working on the preview…",
      offlineEditing: "You're offline. Reconnect to keep editing.",
      previewSchool: "Calculated under the {school} school. This is a preview, not a final ruling.",
      schoolsAgree: "Same result in all four Sunni schools",
      schoolsDiffer: "The schools of law differ for this family",
      schoolsDifferBecause: "Because of:",
      chooseSchool: "Which school of law do you follow?",
      previewUpdated: "The share preview was updated.",
      previewShare: "Share",
      previewAmount: "Amount",
      previewNoShare: "Receives no share in this case.",
      previewUnallocated: "Remainder not allocated to any heir",
      previewRounding: "Rounding adjustment",
      previewUnavailable: "A preview is not available for this case. You can keep adding heirs.",
      previewReasons: refusalTerms("en"),
      previewFailed: "The preview could not be loaded. Your family details are saved, and you can continue.",
      previewThrottled: "There are too many preview requests right now. The preview will try again at your next save, and you can continue.",
      previewGone: "There is no preview for this case because it changed in another tab.",
      previewExpired: "This case is no longer available. Reload the page to continue.",
      previewRetry: "Reload the preview",
      previewResultsLink: "See full results",
      unsavedNotice: "Changes not saved to My cases yet",
      unsavedLink: "Full results",
      startOverUnsaved: "Changes not saved to My cases will be lost.",
      autosaveNeedsHeirs: "Add at least one heir to save to My cases.",
      autosaveUnavailable: "This saved case is no longer available, so changes are not saved automatically.",
      contactHelp: "Need help? Contact support",
      countryLawLink: "Calculate under a country's law",
      countryLawHeading: "Choose a country's law",
      countryLawLoading: "Loading country laws…",
      countryLawNone: "No country law is available yet.",
      countryLawLoadFailed: "The country laws could not be loaded.",
      countryLawBack: "Back to all four Schools",
      countryLawBeta: "Beta",
      countryLawBetaNote: "Beta: this country preset has not yet been reviewed by a qualified scholar.",
      countryLawGone: "This country law is no longer available.",
      countryLawUncited: "This country law cannot cite a rule this family needs, so no shares are shown.",
      bequestPromptLabel: "Obligatory bequest under a country's law",
      bequestPromptNotNow: "Not now",
      bequestPromptDismissFailed: "We could not save that choice, so the suggestion stays. Try again.",
      bequest: {
        beneficiaryNote: term("en", "bequest.beneficiary_note"),
        beneficiaries: term("en", "bequest.beneficiaries"),
        stepsHeading: term("en", "bequest.steps_heading"),
        stepsToggle: term("en", "bequest.steps_toggle"),
        source: term("en", "bequest.source"),
      },
      countryFacts: {
        heading: "Questions this country's law needs answered",
        estateHeading: "For {name}'s estate",
        legends: { sect: "Was the deceased Sunni?", pregnancy: "Is there an unborn child who could inherit?", killing: "Did an heir kill the deceased?", mixed_religion: "Do the deceased and any heir follow different religions?", unknown_death_order: "Is it unknown who died first?" },
        yes: "Yes",
        no: "No",
        sect: { sunni: "Sunni", shia: "Shia", other_religion: "Another religion", unknown: "Not known" },
        offsets: {
          heading: "Gifts and bequests already made",
          estateNote: "Enter the estate amount as what is left after debts and funeral costs. Do not deduct the Obligatory bequest or the voluntary bequests listed here, because the calculation sets them aside itself.",
          legendGift: "Gift to {name} during the deceased's life",
          legendBequest: "Voluntary bequest to {name}",
          none: "None",
          amount: "An amount",
          amountLabel: "Amount in SAR",
          amountLabelCurrency: "Amount in {currency}",
          save: "Save",
          estateRequired: "A gift or bequest is more than zero, so the calculation needs the estate amount. Add it in the deceased's details.",
          errors: { invalid: "Enter a number such as 1250 or 1250.50.", decimals: "Use at most two decimals.", currency_precision: "That amount has more decimal places than the chosen currency allows.", too_large: "That amount is too large.", generic: "That could not be saved. Try again." },
        },
      },
      autosavePinChanged: "Save to keep the new country law version in My cases.",
      countryRecalcNotice: "A newer version of {country} law exists ({newer}). This case uses the version of {pinned}. Recalculate?",
      countryRecalculate: "Recalculate",
      countryPinnedLine: "Country law: {country}, version of {date}",
      countrySharedNewer: "A newer version of this country law exists ({date}). Only the case owner can recalculate.",
    },
    results: {
      save: "Save",
      shareAction: "Share",
      whatsappAction: "WhatsApp",
      saving: "Saving",
      saved: "Saved to My cases",
      saveError: "Could not save. Your family is still here. Try again.",
      saveNeedsSchool: "Choose a school of law before saving.",
      saveConflict: "This case changed elsewhere. Your family is still here.",
      saveRetry: "Retry",
      conflictOpenLatest: "Open latest version",
      conflictSaveAsNew: "Save as a new case",
      conflictBusy: "Working…",
      conflictOpenFailed: "Could not open the latest version. Your family is still here. Try again.",
      conflictCreateFailed: "Could not save as a new case. Your family is still here. Try again.",
      copyName: "{name} (copy)",
      nameTitle: "Name this case",
      nameLabel: "Case name",
      nameCounter: "{count} / 100",
      nameTooLong: "The name is longer than 100 characters.",
      nameInvalid: "This name is not accepted. Change it and try again.",
      nameSubmit: "Save",
      nameCancel: "Cancel",
      authTitle: "Sign in or create an account to continue",
      signIn: "Sign in",
      createAccount: "Create account",
      close: "Close",
      pdfDownload: "Download PDF (draft)",
      pdfBusy: "Generating draft…",
      pdfRetry: "Retry download",
      pdfFailed: "The draft could not be downloaded. Try again.",
      pdfUnavailable: "Return to the interview and check the case before downloading.",
      pdfThrottled: "Too many requests. Wait and try again.",
      pdfTimeout: "The download timed out. Try again.",
      heading: "Results",
      loading: "Loading the results…",
      loadFailed: "The case could not be loaded. Please try again.",
      loadRetry: "Try again",
      emptyCase: "There is no case to show results for.",
      incompleteCase: "The case is incomplete: add the school, the deceased and the heirs in the interview to see results.",
      startInterview: "Start the interview",
      backToInterview: "Back to the interview",
      school: "Calculated under the {school} school.",
      sharesHeading: "Shares",
      share: "Share",
      percent: "Percentage",
      kirat: "Kirat (of 24)",
      amount: "Amount",
      noShare: "Receives no share in this case.",
      proofToggleFor: "How the share of {heir} was derived",
      proofToggle: "How this share was derived",
      proofRule: "Rule",
      proofCondition: "Condition",
      proofBlockedBy: "Blocked by",
      proofSchoolRule: "School rule",
      proofOption: "Option",
      proofFraction: "Prescribed fraction",
      proofVerse: "Verse",
      proofSource: "Source",
      stepsHeading: "Calculation steps",
      schoolRulesHeading: "School rules applied",
      layeredNote: "The explanation of shares for successive deaths is not available yet.",
      familyHeading: "The family",
      table: {
        caption: "Inheritance table",
        death: "Death {n}",
        deceasedShare: "Deceased’s parts",
        multiplier: "Multiplier",
        jamia: "Jami’a",
        noShare: "No share",
        unallocated: "Unallocated",
        tamathul: "Tamathul",
        tawafuq: "Tawafuq",
        tabayun: "Tabayun",
        name: "Name",
        relation: "Relation",
        prescribed: "Prescribed share",
        residuary: "Residuary",
        blocked: "Blocked",
        total: "Total",
        percent: "Percentage",
        kirat: "Kirat (of 24)",
        amount: "Amount",
        noteFor: "How the share of {heir} was reached",
        noteTitle: "Explanation of the share of {heir}",
        noteHint: "Hover, focus or click a heir to see how their share was reached. Press Escape to close.",
      },
      contactHelp: "Need help? Contact support",
    },
    cta: "Start a case now",
    pageError: { title: "This page did not load correctly", body: "Reload the page to continue. Your saved answers are kept.", reload: "Reload page", interview: "Back to the interview" },
    footer: {
      "label": "Site information",
      "about": "About",
      "terms": "Terms and Conditions",
      "privacy": "Privacy Policy",
      "note": "Mawareeth is a calculation aid, not a fatwa or legal advice.",
      "contact": "Contact",
      "whatsapp": "WhatsApp",
      "whatsappGreeting": "Hello, I need help with Mawareeth.",
    },
    contact: {
      heading: "Contact support",
      topicLabel: "Topic",
      messageLab: "Message",
      messageHint: "Describe your question or issue",
      emailLabel: "Email address",
      caseLinkLabel: "Case link (optional)",
      caseLinkHint: "If your question relates to a specific case, paste its link here",
      submit: "Send",
      submitting: "Sending…",
      successSent: "Request received. Ticket #{number}, a confirmation was sent to your email.",
      successPending: "Request received. Ticket #{number}. You will receive a confirmation email shortly.",
      whatsappLabel: "Contact us on WhatsApp",
      whatsappGreeting: "Hello, I need help with Mawareeth.",
      retryAt: "Too many requests. Try again after {time}.",
      errorNetwork: "Could not reach the server. Your message was not sent.",
      errorRejected: "Your request could not be processed. Check your details and try again.",
      errorUnknown: "An unexpected error occurred. Please try again.",
      fieldRequired: "This field is required.",
      fieldInvalid: "This value cannot be accepted. Check it and try again.",
      topicInvalid: "Choose a topic from the list.",
      messageTooLong: "Your message is too long. Shorten it to {limit} characters or fewer.",
      emailInvalid: "Enter a valid email address, for example name@example.com.",
      caseLinkInvalid: "Enter a full link that starts with https://.",
      caseLinkTooLong: "This link is too long.",
      loadError: "Could not load the form.",
      characterCount: "{count} / {limit}",
    },
  },
  fr: {
    supportDeletion: { heading: "Supprimer votre ticket d’assistance", explanation: "En appuyant sur le bouton ci-dessous, vous supprimez définitivement votre ticket d’assistance et tous ses messages. Cette action est irréversible.", confirm: "Supprimer définitivement le ticket", working: "Suppression…", deleted: "Le ticket et tous ses messages ont été supprimés.", invalid: "Ce lien est invalide, a expiré ou a déjà été utilisé.", contactLink: "Contactez-nous", error: "Impossible de supprimer le ticket pour le moment. Veuillez réessayer.", retry: "Réessayer" },
    account: { heading: "Compte", save: "Enregistrer les modifications", saved: "Vos modifications ont été enregistrées.", passwordLink: "Modifier le mot de passe", emailNote: "Votre adresse e-mail ne peut pas être modifiée ici.", contactLink: "Contactez-nous pour la modifier" },
    auth: {"change": "Modifier le mot de passe", "old_password": "Mot de passe actuel", "noPassword": "Ce compte se connecte avec Facebook ou LinkedIn et n’a pas de mot de passe à modifier.", "passwordRequirements": "Utilisez au moins 8 caractères, un mot de passe peu similaire au nom d’utilisateur, non courant et pas entièrement numérique.", "login": "Se connecter", "signup": "Créer un compte", "reset": "Réinitialiser le mot de passe", "confirm": "Choisir un nouveau mot de passe", "username": "Nom d’utilisateur", "email": "Adresse e-mail", "password": "Mot de passe", "password2": "Confirmer le mot de passe", "new_password1": "Nouveau mot de passe", "new_password2": "Confirmer le nouveau mot de passe", "pending": "Veuillez patienter…", "throttled": "Veuillez réessayer plus tard.", "error": "Connexion impossible. Veuillez réessayer.", "invalid": "Ce lien est invalide ou a expiré.", "sent": "Si un compte existe, les instructions de réinitialisation ont été envoyées.", "complete": "Votre mot de passe a été modifié.", "facebook": "Facebook", "linkedin": "LinkedIn", "socialError": "La connexion sociale a échoué. Veuillez réessayer.", "logout": "Se déconnecter"},
    invites: {"heading": "Invitation à consulter un brouillon", "email": "Adresse e-mail", "send": "Envoyer l'invitation", "sent": "Invitation envoyée.", "error": "L'action a échoué. Réessayez.", "list": "Invitations", "pending": "En attente", "accepted": "Acceptée", "expired": "Expirée", "expires": "Expire le", "revoke": "Révoquer l'invitation", "received": "Partagés avec moi", "owner": "Propriétaire du cas", "empty": "Aucun cas partagé.", "open": "Voir le brouillon", "accept": "Accepter l'invitation"},
    title: "Mawareeth",
    checking: "Vérification de la connexion au service…",
    connected: "Connecté au service.",
    unavailable: "Le service est indisponible pour le moment. Veuillez réessayer plus tard.",
    cases: { heading: "Mes cas enregistrés", empty: "Aucun cas enregistré.", error: "Impossible de charger ou ouvrir le cas. Réessayez.", signIn: "Connectez-vous pour voir vos cas enregistrés.", open: "Ouvrir", updated: "Mis à jour", heirs: "Héritiers", draft: "Brouillon", discardTitle: "Abandonner les modifications non enregistrées ?", discardBody: "Les modifications de votre cas actuel non enregistrées dans Mes cas seront perdues.", discardYes: "Oui, abandonner et ouvrir", discardNo: "Non, garder mon cas actuel", sortLabel: "Trier par", sortRecent: "Dernière modification", sortName: "Nom", rename: "Renommer {name}", renameSave: "Enregistrer", renameCancel: "Annuler", renameSaving: "Enregistrement…", renameFailed: "Impossible de renommer le cas. Réessayez.", renameConflict: "Ce cas a été modifié ailleurs. Le nom enregistré est affiché et votre texte est conservé ; appuyez sur Enregistrer pour réessayer.", retry: "Réessayer", loading: "Chargement de vos cas enregistrés…", untitled: "Cas sans nom", newCase: "Commencer un nouveau cas", newCaseFailed: "Impossible de commencer un nouveau cas. Réessayez.", discardConfirmNew: "Oui, abandonner et commencer un nouveau cas", delete: "Supprimer {name}", deleteTitle: "Supprimer « {name} » ?", deleteBody: "Cette action est irréversible. Les personnes avec qui ce cas a été partagé perdent l'accès, et ses liens de partage et invitations cessent de fonctionner immédiatement.", deleteConfirm: "Oui, supprimer le cas", deleteCancel: "Non, garder le cas", deleting: "Suppression…", deleted: "Le cas a été supprimé.", deleteFailed: "Impossible de supprimer le cas. Réessayez." },
    share: {"heading": "Liens de partage", "preparing": "Création du lien…", "created": "Lien privé créé. Copiez-le maintenant : il ne s’affiche qu’une fois.", "urlLabel": "Lien de partage", "copy": "Copier le lien", "copied": "Copié.", "copyFailed": "Copie impossible. Sélectionnez le lien et copiez-le à la main.", "createError": "Impossible de créer le lien. Réessayez.", "listHeading": "Liens actuels", "none": "Aucun lien actif.", "privateBadge": "Privé", "publicBadge": "Public", "expires": "Expire le", "expired": "Expiré", "makePublic": "Rendre public", "makePrivate": "Rendre privé", "revoke": "Révoquer", "actionError": "L’action a échoué. Réessayez.", "warningTitle": "Attention : lien public", "warningBody": "Toute personne disposant de ce lien peut voir des informations familiales privées sans se connecter. Ne le rendez public que si vous l’acceptez.", "warningConfirm": "Je comprends, rendre public", "cancel": "Annuler", "whatsappReady": "Votre lien privé est prêt à être envoyé sur WhatsApp.", "whatsappOpen": "Ouvrir WhatsApp", "whatsappUnavailable": "Impossible d’ouvrir WhatsApp ici. Copiez le lien ci-dessus et envoyez-le autrement."},
    shared: {"heading": "Cas partagé", "loading": "Chargement du cas partagé…", "signInTitle": "Connectez-vous pour voir ce cas partagé.", "signIn": "Se connecter", "createAccount": "Créer un compte", "unavailable": "Ce lien est indisponible.", "error": "Impossible de charger le cas partagé.", "retry": "Réessayer", "banner": "Brouillon non certifié. Résultats préliminaires, à titre informatif uniquement ; ne constitue ni une fatwa ni une décision juridique.", "readOnly": "Vue en lecture seule de la dernière version enregistrée du dossier du propriétaire. Vous ne pouvez pas le modifier ni le renommer ici.", "throttled": "Trop de requêtes. Réessayez plus tard.", "privateBadge": "Privé", "publicBadge": "Public"},
    nav: {
      cases: "Mes cas enregistrés",
      account: "Compte",
      label: "Navigation principale",
      home: "Mawareeth",
      interview: "Commencer un dossier",
      login: "Connexion",
      signup: "Créer un compte",
      language: "Langue",
      discardAndSignOut: "Oui, abandonner et se déconnecter",
    },
    interview: {
      heading: "Commencer un dossier de succession",
      noscript: "Cette page nécessite JavaScript. Veuillez l'activer dans votre navigateur puis recharger la page.",
      loading: "Chargement…",
      start: "Commencer",
      starting: "Démarrage…",
      started: "Votre dossier a commencé.",
      resumed: "Bon retour. Votre dossier a été repris.",
      deceasedHeading: "Informations sur le défunt",
      genderLegend: "Sexe du défunt",
      genderMale: "Homme",
      genderFemale: "Femme",
      estateLabel: "Succession à partager",
      estateHint: "Facultatif ; vous pourrez l'ajouter plus tard. Indiquez le montant restant après les dettes, les frais funéraires et les legs. Les biens détenus en commun et les biens attribués à un bénéficiaire désigné peuvent ne pas faire partie de la succession.",
      currencyLabel: "Devise de la succession",
      currencyHint: "Le montant saisi est dans cette devise. Il n'est jamais converti.",
      currencyAutomatic: "Automatique : {label}",
      deceasedSave: "Enregistrer et continuer",
      deceasedCancel: "Annuler",
      deceasedEdit: "Modifier le défunt",
      deceasedSummary: "Le défunt",
      estateSummary: "Succession",
      estateNone: "Pas encore renseigné",
      heirsHeading: "Héritiers",
      heirsEmpty: "Aucun héritier pour l'instant. Appuyez sur une relation pour en ajouter un.",
      heirsListLabel: "Héritiers ajoutés",
      treeHeading: "Arbre généalogique",
      treeDeceased: "La personne décédée",
      treeDiedBefore: {"male": "Décédé avant", "female": "Décédée avant"},
      treeDiedLater: {"male": "Décédé plus tard · succession propre", "female": "Décédée plus tard · succession propre"},
      treeNoShare: "Aucune part dans ce cas",
      treeAddParent: "+ Ajouter un parent",
      treeAddSpouse: "+ Ajouter un conjoint",
      treeFit: "Ajuster l'arbre",
      treeZoomIn: "Zoom avant",
      treeZoomOut: "Zoom arrière",
      treeZoomStatus: "Zoom {percent}",
      treeHint: "Faites glisser pour parcourir l'arbre. Utilisez les boutons pour zoomer.",
      heirRelationshipLabel: "Lien avec le défunt",
      heirRelationshipPlaceholder: "Choisissez un lien de parenté",
      heirRelationshipBlocked: "{relationship} (n'hérite pas avec la famille saisie jusqu'ici)",
      heirMoreRelatives: "Autres proches",
      heirMoreRelativesLabel: "Autre lien de parenté",
      addRelativesHeading: "Ajouter des proches",
      addGroupSpouse: "Conjoint",
      addGroupParents: "Parents",
      addGroupChildren: "Enfants",
      addGroupSiblings: "Frères et sœurs",
      addRelative: "Ajouter {relationship}",
      addRelativeHere: "Ajouter un proche ici",
      addHereGroup: "Proches à ajouter à {person}",
      addHereNone: "Aucun proche ne peut être ajouté ici.",
      dropHere: "Déposer ici",
      dropNotHere: "Non autorisé",
      notAllowedHere: "Non autorisé ici : {reason}",
      positionNotAllowed: "Impossible d’ajouter {relationship} à cette personne.",
      conflictNotice: "Ce dossier a été modifié dans un autre onglet. La dernière version est affichée et votre dernière modification n'a pas été enregistrée.",
      heirNameLabel: "Nom (facultatif)",
      heirEdit: "Modifier {heir}",
      heirRemove: "Supprimer {heir}",
      heirRemoveConfirm: "Supprimer l'héritier {heir} ?",
      heirRemoveYes: "Oui, supprimer",
      heirRemoveNo: "Garder",
      heirNumbered: "{heir} n° {n}",
      editClose: "Fermer",
      statusLegend: "Situation au décès",
      statusAlive: "En vie au décès",
      statusDiedBefore: "Décédé avant le défunt ou en même temps que lui",
      statusDiedLater: "Décédé après le défunt, avant le partage",
      laterDeathLimit: "Un dossier peut comporter au plus deux décès ultérieurs.",
      openOwnEstate: "Ouvrir la succession propre : {heir}",
      laterDeathAddedMale: "{heir} est décédé plus tard. Ouvrez sa succession propre pour ajouter ses héritiers.",
      laterDeathAddedFemale: "{heir} est décédée plus tard. Ouvrez sa succession propre pour ajouter ses héritiers.",
      estateLevel: "Niveau de succession",
      removeImpactIntro: "Cela supprime aussi :",
      removeImpactEstate: "La succession de {heir}",
      heirEditHeading: "Modifier l'héritier",
      heirAdded: "Héritier ajouté : {heir}",
      heirsAdded: "{count} × {relationship} ajoutés.",
      undoLastChange: "Annuler la dernière modification",
      undoAction: "Annuler",
      undoDone: "Dernière modification annulée.",
      undoFailed: "Impossible d’annuler cette modification. Réessayez.",
      stepperFewer: "Diminuer le nombre ({relationship})",
      stepperMore: "Augmenter le nombre ({relationship})",
      stepperCount: "Nombre à ajouter ({relationship})",
      heirUpdated: "Héritier modifié : {heir}",
      heirLinked: "{heir} lié à une personne déjà présente dans le dossier.",
      heirUnlinked: "{heir} est maintenant une nouvelle personne.",
      linkSameAsLabel: "Même personne que…",
      linkNobody: "Personne d'autre (une nouvelle personne)",
      heirRemoved: "Héritier supprimé : {heir}",
      heirGone: "Cet héritier n'existe plus. La liste a été actualisée.",
      // Native-language review pending.
      deathsNavLabel: "Les décès de ce dossier",
      deathsFirst: "Premier défunt",
      deathSecond: "2e décès",
      deathThird: "3e décès",
      deathLayerLabel: "{label} ({order})",
      deathMarked: "Le décès de {heir} est enregistré ; ajoutez ses héritiers.",
      deathUnmarked: "Le décès de {heir} n’est plus enregistré ; ses héritiers ont été supprimés.",
      heirsOfHeading: "Héritiers de {heir}",
      heirAlsoDied: "Également décédé : {heir}",
      heirOpenLayer: "Ouvrir ses héritiers : {heir}",
      heirDidNotDie: "N'est pas décédé : {heir}",
      heirDidNotDieConfirm: "{heir} n'est pas décédé ? Ses héritiers seront supprimés aussi.",
      heirDidNotDieYes: "Oui, n'est pas décédé",
      heirRemoveConfirmDeceased: "Supprimer {heir} ? Son décès et ses héritiers seront supprimés aussi.",
      relativesQuestion: "Quel est le lien avec le défunt suivant ?",
      relativesMotherQuestion: "Qui est sa mère ?",
      sharedFatherQuestion: "Le mari est-il le père de tous les enfants ?",
      relativesNone: "Aucun de ces liens",
      relativesYes: "Oui",
      relativesNo: "Non",
      relativesSubmit: "Continuer",
      deathOrderQuestion: "Qui est décédé en premier ?",
      deathOrderSimultaneous: "En même temps",
      deathOrderUnknown: "On ne sait pas",
      deathOrderCancel: "Annuler",
      previewOf: "{heir} de {deceased}",
      previewLayerPrompt: "Ajoutez des héritiers pour chaque personne décédée afin de voir les parts ici.",
      formSaving: "Enregistrement…",
      startOverConfirm: "Recommencer supprime le défunt et les héritiers saisis dans ce dossier. Voulez-vous continuer ?",
      startOverYes: "Oui, recommencer",
      startOverNo: "Non, garder mon dossier",
      relationships: relationshipTerms("fr"),
      fieldErrors: {
        anchor: {
          not_allowed: "Ce proche ne peut plus être ajouté à cet endroit.",
          schema_unsupported: "Ce dossier ne peut pas encore enregistrer à qui un proche est rattaché.",
        },
        status: {
          invalid: "Choisissez une situation valide.",
          schema_unsupported: "Ce dossier ne peut pas encore enregistrer un décès antérieur au défunt.",
          first_estate_only: "Un décès antérieur au défunt ne peut être indiqué que dans la première succession.",
          status_locked: "La situation de cette personne ne peut pas changer tant qu'elle est liée ou a sa propre succession.",
        },
        gender: {
          required: "Choisissez le sexe du défunt.",
          invalid: "Choisissez homme ou femme.",
          has_husband: "Un mari est enregistré dans cette famille, le défunt ne peut donc pas être un homme. Retirez le mari, ou choisissez femme.",
          has_wife: "Une épouse est enregistrée dans cette famille, le défunt ne peut donc pas être une femme. Retirez l'épouse, ou choisissez homme.",
          has_both_spouses: "Un mari et une épouse sont tous deux enregistrés, ce qui ne convient à aucun sexe. Retirez l'un des deux, puis enregistrez.",
        },
        estate: {
          invalid: "Saisissez un montant valide : des chiffres et au plus un séparateur décimal, sans séparateur de milliers.",
          not_positive: "Le montant doit être supérieur à zéro.",
          too_large: "Le montant est trop grand. Utilisez au plus 15 chiffres avant la virgule.",
          decimals: "Utilisez au plus 2 décimales.",
          currency_precision: "Cette devise n'admet pas autant de décimales. Modifiez le montant ou choisissez une autre devise.",
        },
        currency: {
          invalid_currency: "Choisissez une devise dans la liste.",
          offsets_precision: "Un don ou un legs enregistré a plus de décimales que cette devise n'en admet. Modifiez d'abord ces montants.",
        },
        relationship: {
          // Native-language review pending.
          gender_locked: "Cette personne est liée à une autre entrée ou son décès est enregistré ; son sexe ne peut pas changer. Choisissez un lien de parenté du même sexe.",
          lineage_locked: "Un autre proche est enregistré par l'intermédiaire de cette personne ; ce lien de parenté ne peut donc pas être choisi. Retirez d'abord ce proche.",
          required: "Choisissez un lien de parenté.",
          invalid: "Choisissez un lien dans la liste.",
          second_father: "Un seul père peut être enregistré. Modifiez le père enregistré, ou choisissez un autre lien pour ce parent.",
          second_mother: "Une seule mère peut être enregistrée. Modifiez la mère enregistrée, ou choisissez un autre lien pour ce parent.",
          second_husband: "Un seul mari peut être enregistré. Modifiez le mari enregistré, ou choisissez un autre lien pour ce parent.",
          second_grandfather: "Un seul grand-père peut être enregistré. Modifiez le grand-père enregistré, ou choisissez un autre lien pour ce parent.",
          second_paternal_grandmother: "Une seule grand-mère paternelle peut être enregistrée. Modifiez la grand-mère paternelle enregistrée, ou choisissez un autre lien pour ce parent.",
          second_maternal_grandmother: "Une seule grand-mère maternelle peut être enregistrée. Modifiez la grand-mère maternelle enregistrée, ou choisissez un autre lien pour ce parent.",
          second_maternal_grandfather: "Un seul grand-père maternel peut être enregistré. Modifiez le grand-père maternel enregistré, ou choisissez un autre lien pour ce parent.",
          fifth_wife: "Au plus quatre épouses peuvent être enregistrées. Modifiez ou retirez l'une des épouses enregistrées, ou choisissez un autre lien pour ce parent.",
          husband_of_male: "Le défunt est enregistré comme un homme, et un homme n'a pas de mari. Choisissez épouse si vous parliez du conjoint, ou corrigez le sexe du défunt.",
          wife_of_female: "Le défunt est enregistré comme une femme, et une femme n'a pas d'épouse. Choisissez mari si vous parliez du conjoint, ou corrigez le sexe du défunt.",
        },
        // Native-language review pending.
        relatives: { required: "Veuillez répondre aux questions de parenté.", invalid: "Choisissez une des réponses proposées." },
        empty: { invalid: "Cette demande n'a pas pu être lue." },
        same_as: {
          gender_mismatch: "Le sexe de la personne choisie est différent. Choisissez une personne du même sexe ou corrigez le lien de parenté.",
          not_alive: "La personne choisie ne vivait plus lors de ce décès. Choisissez une personne encore en vie à ce moment-là.",
          already_linked: "Cette personne figure déjà parmi ces héritiers. Modifiez l'entrée existante ou choisissez une autre personne.",
          not_allowed: "Ce proche ne peut pas être lié à une autre personne ici.",
        },
        death: {
          order_required: "L'ordre de ces décès est nécessaire. Indiquez quelle personne est décédée en premier.",
          simultaneous: "Les décès simultanés ne sont pas pris en charge. Vérifiez leur ordre et continuez uniquement si cet ordre est connu.",
          unknown: "Un ordre de décès inconnu n'est pas pris en charge. Vérifiez quelle personne est décédée en premier avant de continuer.",
          order_conflict: "L'ordre choisi contredit les héritiers enregistrés. Vérifiez cet ordre et les héritiers de chaque personne décédée.",
          limit: "Ce dossier comporte déjà deux décès ultérieurs, la limite prise en charge. Retirez un décès enregistré avant d'en ajouter un autre.",
          already_deceased: "Le décès de cette personne est déjà enregistré. Modifiez le décès existant.",
        },
        name: {
          invalid: "Le nom contient des caractères non autorisés.",
          too_long: "Le nom dépasse 100 caractères.",
        },
        heirs: { limit: "Vous avez atteint la limite de 50 héritiers." },
        case: { deceased_required: "Saisissez d'abord le défunt." },
      },
      madhabLabel: "École juridique",
      madhabChange: "Changer d'école",
      madhabLegend: "Choisissez l'école juridique (madhab) pour ce dossier",
      madhabDefaultNotice: "L'école hanbalite est sélectionnée par défaut. Choisissez une autre école si elle s'applique à ce dossier.",
      madhabContinue: "Continuer",
      madhabCancel: "Garder le choix actuel",
      madhabSaving: "Enregistrement…",
      madhabs: madhabTerms("fr"),
      existing: "Vous avez déjà un dossier en cours. Souhaitez-vous le reprendre ou recommencer ?",
      resume: "Reprendre mon dossier",
      startOver: "Recommencer",
      expired: "Votre dossier précédent a expiré. Vous pouvez en commencer un nouveau.",
      expiredTitle: "Ce cas a expiré",
      expiredLifetime: "Les cas non enregistrés dans Mes cas sont conservés 24 heures après la dernière modification.",
      openFailed: "Le cas sélectionné n'a pas pu être ouvert.",
      backToCases: "Retour à Mes cas",
      throttled: "Trop de tentatives. Veuillez réessayer plus tard.",
      failed: "Impossible de joindre le service. Veuillez réessayer.",
      currencyFit: "Rien n'a été modifié. Corrigez d'abord le montant de la succession ou les montants des dons et legs, puis réessayez.",
      retry: "Réessayer",
      recheck: "Vérifier à nouveau",
      previewHeading: "Aperçu des parts",
      previewPrompt: "Ajoutez un héritier pour voir les parts ici.",
      previewWaiting: "Mise à jour de l'aperçu…",
      previewReadyCount: "Héritiers : {count}. Parts prêtes.",
      previewStillWorking: "Mise à jour de l'aperçu toujours en cours…",
      offlineEditing: "Vous êtes hors ligne. Reconnectez-vous pour continuer à modifier.",
      previewSchool: "Calculé selon l'école {school}. Il s'agit d'un aperçu, pas d'une décision définitive.",
      schoolsAgree: "Même résultat dans les quatre écoles sunnites",
      schoolsDiffer: "Les écoles juridiques divergent pour cette famille",
      schoolsDifferBecause: "En raison de :",
      chooseSchool: "Quelle école juridique suivez-vous ?",
      previewUpdated: "L'aperçu des parts a été mis à jour.",
      previewShare: "Part",
      previewAmount: "Montant",
      previewNoShare: "Ne reçoit aucune part dans ce cas.",
      previewUnallocated: "Reste non attribué à un héritier",
      previewRounding: "Ajustement d'arrondi",
      previewUnavailable: "Aucun aperçu n'est disponible pour ce cas. Vous pouvez continuer à ajouter des héritiers.",
      previewReasons: refusalTerms("fr"),
      previewFailed: "L'aperçu n'a pas pu être chargé. Les informations de la famille sont enregistrées et vous pouvez continuer.",
      previewThrottled: "Il y a trop de demandes d'aperçu en ce moment. L'aperçu sera réessayé à votre prochain enregistrement, et vous pouvez continuer.",
      previewGone: "Il n'y a pas d'aperçu pour ce cas, car il a changé dans un autre onglet.",
      previewExpired: "Ce cas n'est plus disponible. Rechargez la page pour continuer.",
      previewRetry: "Recharger l'aperçu",
      previewResultsLink: "Voir les résultats complets",
      unsavedNotice: "Modifications pas encore enregistrées dans Mes cas",
      unsavedLink: "Résultats complets",
      startOverUnsaved: "Les modifications non enregistrées dans Mes cas seront perdues.",
      autosaveNeedsHeirs: "Ajoutez au moins un héritier pour enregistrer dans Mes cas.",
      autosaveUnavailable: "Ce cas enregistré n’est plus disponible ; les modifications ne sont donc pas enregistrées automatiquement.",
      contactHelp: "Besoin d’aide ? Contacter le support",
      countryLawLink: "Calculer selon le droit d'un pays",
      countryLawHeading: "Choisir le droit d'un pays",
      countryLawLoading: "Chargement des droits nationaux…",
      countryLawNone: "Aucun droit national n'est encore disponible.",
      countryLawLoadFailed: "Impossible de charger les droits nationaux.",
      countryLawBack: "Retour aux quatre écoles",
      countryLawBeta: "Bêta",
      countryLawBetaNote: "Bêta : ce paramétrage national n'a pas encore été relu par un savant qualifié.",
      countryLawGone: "Ce droit national n'est plus disponible.",
      countryLawUncited: "Ce droit national ne peut pas citer une règle dont cette famille a besoin, donc aucune part n'est affichée.",
      bequestPromptLabel: "Legs obligatoire selon la loi d'un pays",
      bequestPromptNotNow: "Pas maintenant",
      bequestPromptDismissFailed: "Nous n'avons pas pu enregistrer ce choix, la suggestion reste affichée. Réessayez.",
      bequest: {
        beneficiaryNote: term("fr", "bequest.beneficiary_note"),
        beneficiaries: term("fr", "bequest.beneficiaries"),
        stepsHeading: term("fr", "bequest.steps_heading"),
        stepsToggle: term("fr", "bequest.steps_toggle"),
        source: term("fr", "bequest.source"),
      },
      countryFacts: {
        heading: "Questions dont le droit de ce pays a besoin",
        estateHeading: "Pour la succession de {name}",
        legends: { sect: "Le défunt était-il sunnite ?", pregnancy: "Y a-t-il un enfant à naître qui pourrait hériter ?", killing: "Un héritier a-t-il tué le défunt ?", mixed_religion: "Le défunt et un héritier ont-ils des religions différentes ?", unknown_death_order: "Ignore-t-on qui est décédé en premier ?" },
        yes: "Oui",
        no: "Non",
        sect: { sunni: "Sunnite", shia: "Chiite", other_religion: "Autre religion", unknown: "Inconnu" },
        offsets: {
          heading: "Dons et legs déjà consentis",
          estateNote: "Saisissez le montant de la succession après déduction des dettes et des frais d'obsèques. Ne déduisez pas le legs obligatoire ni les legs volontaires indiqués ici, car le calcul les met de côté lui-même.",
          legendGift: "Don fait à {name} du vivant du défunt",
          legendBequest: "Legs volontaire à {name}",
          none: "Aucun",
          amount: "Un montant",
          amountLabel: "Montant en SAR",
          amountLabelCurrency: "Montant en {currency}",
          save: "Enregistrer",
          estateRequired: "Un don ou un legs dépasse zéro : le calcul a besoin du montant de la succession. Ajoutez-le dans les informations du défunt.",
          errors: { invalid: "Saisissez un nombre comme 1250 ou 1250.50.", decimals: "Utilisez au plus deux décimales.", currency_precision: "Ce montant a plus de décimales que la devise choisie n'en admet.", too_large: "Ce montant est trop grand.", generic: "L'enregistrement a échoué. Réessayez." },
        },
      },
      autosavePinChanged: "Enregistrez pour conserver la nouvelle version du droit national dans Mes cas.",
      countryRecalcNotice: "Une version plus récente du droit {country} existe ({newer}). Ce cas utilise la version du {pinned}. Recalculer ?",
      countryRecalculate: "Recalculer",
      countryPinnedLine: "Droit national : {country}, version du {date}",
      countrySharedNewer: "Une version plus récente de ce droit national existe ({date}). Seul le propriétaire du cas peut recalculer.",
    },
    results: {
      save: "Enregistrer",
      shareAction: "Partager",
      whatsappAction: "WhatsApp",
      saving: "Enregistrement",
      saved: "Enregistré dans Mes cas",
      saveError: "Échec de l’enregistrement. Votre famille est toujours là. Réessayez.",
      saveNeedsSchool: "Choisissez une école juridique avant d'enregistrer.",
      saveConflict: "Ce cas a changé ailleurs. Votre famille est toujours là.",
      saveRetry: "Réessayer",
      conflictOpenLatest: "Ouvrir la dernière version",
      conflictSaveAsNew: "Enregistrer comme nouveau cas",
      conflictBusy: "En cours…",
      conflictOpenFailed: "Impossible d’ouvrir la dernière version. Votre famille est toujours là. Réessayez.",
      conflictCreateFailed: "Impossible d’enregistrer comme nouveau cas. Votre famille est toujours là. Réessayez.",
      copyName: "{name} (copie)",
      nameTitle: "Nommer ce cas",
      nameLabel: "Nom du cas",
      nameCounter: "{count} / 100",
      nameTooLong: "Le nom dépasse 100 caractères.",
      nameInvalid: "Ce nom n’est pas accepté. Modifiez-le et réessayez.",
      nameSubmit: "Enregistrer",
      nameCancel: "Annuler",
      authTitle: "Connectez-vous ou créez un compte pour continuer",
      signIn: "Se connecter",
      createAccount: "Créer un compte",
      close: "Fermer",
      pdfDownload: "Télécharger le PDF (brouillon)",
      pdfBusy: "Génération du brouillon…",
      pdfRetry: "Réessayer le téléchargement",
      pdfFailed: "Le téléchargement a échoué. Réessayez.",
      pdfUnavailable: "Revenez à l’entretien et vérifiez le dossier avant de télécharger.",
      pdfThrottled: "Trop de demandes. Patientez puis réessayez.",
      pdfTimeout: "Le délai de téléchargement a expiré. Réessayez.",
      heading: "Résultats",
      loading: "Chargement des résultats…",
      loadFailed: "Le dossier n'a pas pu être chargé. Veuillez réessayer.",
      loadRetry: "Réessayer",
      emptyCase: "Il n'y a aucun dossier dont afficher les résultats.",
      incompleteCase: "Le dossier est incomplet : ajoutez l'école, le défunt et les héritiers dans l'entretien pour voir les résultats.",
      startInterview: "Commencer l'entretien",
      backToInterview: "Retour à l'entretien",
      school: "Calculé selon l'école {school}.",
      sharesHeading: "Parts",
      share: "Part",
      percent: "Pourcentage",
      kirat: "Kirat (sur 24)",
      amount: "Montant",
      noShare: "Ne reçoit aucune part dans ce cas.",
      proofToggleFor: "Comment la part de {heir} a été établie",
      proofToggle: "Comment cette part a été établie",
      proofRule: "Règle",
      proofCondition: "Condition",
      proofBlockedBy: "Exclusion",
      proofSchoolRule: "Règle de l'école",
      proofOption: "Option",
      proofFraction: "Fraction prescrite",
      proofVerse: "Verset",
      proofSource: "Source",
      stepsHeading: "Étapes du calcul",
      schoolRulesHeading: "Règles de l'école appliquées",
      layeredNote: "L'explication des parts pour les décès successifs n'est pas encore disponible.",
      familyHeading: "La famille",
      table: {
        caption: "Tableau de la succession",
        death: "Décès {n}",
        deceasedShare: "Parts du défunt",
        multiplier: "Multiplicateur",
        jamia: "Jamia",
        noShare: "Aucune part",
        unallocated: "Non attribué",
        tamathul: "Tamathul",
        tawafuq: "Tawafuq",
        tabayun: "Tabayun",
        name: "Nom",
        relation: "Relation",
        prescribed: "Part prescrite",
        residuary: "Résiduaire",
        blocked: "Exclu",
        total: "Total",
        percent: "Pourcentage",
        kirat: "Kirat (sur 24)",
        amount: "Montant",
        noteFor: "Comment la part de {heir} a été établie",
        noteTitle: "Explication de la part de {heir}",
        noteHint: "Survolez, mettez le focus ou cliquez sur un héritier pour voir comment sa part a été établie. Échap pour fermer.",
      },
      contactHelp: "Besoin d'aide ? Contacter le support",
    },
    cta: "Commencer un dossier maintenant",
    pageError: { title: "Cette page ne s'est pas chargée correctement", body: "Rechargez la page pour continuer. Vos réponses enregistrées sont conservées.", reload: "Recharger la page", interview: "Retour à l'entretien" },
    footer: {
      "label": "Informations sur le site",
      "about": "À propos",
      "terms": "Termes et conditions",
      "privacy": "Politique de confidentialité",
      "note": "Mawareeth est une aide au calcul, pas une fatwa ni un conseil juridique.",
      "contact": "Contact",
      "whatsapp": "WhatsApp",
      "whatsappGreeting": "Bonjour, j'ai besoin d'aide avec Mawareeth.",
    },
    contact: {
      heading: "Contacter le support",
      topicLabel: "Sujet",
      messageLab: "Message",
      messageHint: "Décrivez votre question ou problème",
      emailLabel: "Adresse e-mail",
      caseLinkLabel: "Lien du dossier (facultatif)",
      caseLinkHint: "Si votre question concerne un dossier particulier, collez son lien ici",
      submit: "Envoyer",
      submitting: "Envoi en cours…",
      successSent: "Demande reçue. Ticket n° {number}, une confirmation a été envoyée à votre adresse e-mail.",
      successPending: "Demande reçue. Ticket n° {number}. Vous recevrez un e-mail de confirmation bientôt.",
      whatsappLabel: "Nous contacter sur WhatsApp",
      whatsappGreeting: "Bonjour, j'ai besoin d'aide avec Mawareeth.",
      retryAt: "Trop de demandes. Réessayez après {time}.",
      errorNetwork: "Impossible de joindre le serveur. Votre message n'a pas été envoyé.",
      errorRejected: "Votre demande n'a pas pu être traitée. Vérifiez vos informations et réessayez.",
      errorUnknown: "Une erreur inattendue s'est produite. Veuillez réessayer.",
      fieldRequired: "Ce champ est obligatoire.",
      fieldInvalid: "Cette valeur ne peut pas être acceptée. Vérifiez-la et réessayez.",
      topicInvalid: "Choisissez un sujet dans la liste.",
      messageTooLong: "Votre message est trop long. Réduisez-le à {limit} caractères maximum.",
      emailInvalid: "Saisissez une adresse e-mail valide, par exemple nom@example.com.",
      caseLinkInvalid: "Saisissez un lien complet commençant par https://.",
      caseLinkTooLong: "Ce lien est trop long.",
      loadError: "Impossible de charger le formulaire.",
      characterCount: "{count} / {limit}",
    },
  },
  ur: {
    supportDeletion: { heading: "اپنا سپورٹ ٹکٹ حذف کریں", explanation: "نیچے دیا گیا بٹن دبانے سے آپ کا سپورٹ ٹکٹ اور اس کے تمام پیغامات مستقل طور پر حذف ہو جائیں گے۔ اسے واپس نہیں کیا جا سکتا۔", confirm: "ٹکٹ مستقل طور پر حذف کریں", working: "حذف کیا جا رہا ہے…", deleted: "ٹکٹ اور اس کے تمام پیغامات حذف کر دیے گئے ہیں۔", invalid: "یہ لنک غلط ہے، اس کی میعاد ختم ہو چکی ہے یا یہ پہلے ہی استعمال ہو چکا ہے۔", contactLink: "ہم سے رابطہ کریں", error: "ابھی ٹکٹ حذف نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔", retry: "دوبارہ کوشش کریں" },
    account: { heading: "اکاؤنٹ", save: "تبدیلیاں محفوظ کریں", saved: "آپ کی تبدیلیاں محفوظ ہو گئیں۔", passwordLink: "پاس ورڈ تبدیل کریں", emailNote: "آپ کا ای میل پتہ یہاں تبدیل نہیں کیا جا سکتا۔", contactLink: "اسے تبدیل کرنے کے لیے ہم سے رابطہ کریں" },
    auth: {"change": "پاس ورڈ تبدیل کریں", "old_password": "موجودہ پاس ورڈ", "noPassword": "یہ اکاؤنٹ فیس بک یا لنکڈ اِن سے سائن اِن کرتا ہے اور اس کا کوئی پاس ورڈ نہیں جسے تبدیل کیا جائے۔", "passwordRequirements": "کم از کم 8 حروف استعمال کریں، ایسا پاس ورڈ نہ رکھیں جو صارف نام سے ملتا جلتا ہو یا عام ہو، اور صرف اعداد پر مشتمل نہ ہو۔", "login": "سائن اِن کریں", "signup": "اکاؤنٹ بنائیں", "reset": "پاس ورڈ دوبارہ ترتیب دیں", "confirm": "نیا پاس ورڈ منتخب کریں", "username": "صارف نام", "email": "ای میل پتہ", "password": "پاس ورڈ", "password2": "پاس ورڈ کی تصدیق کریں", "new_password1": "نیا پاس ورڈ", "new_password2": "نئے پاس ورڈ کی تصدیق کریں", "pending": "براہ کرم انتظار کریں…", "throttled": "براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔", "error": "رابطہ نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔", "invalid": "یہ ری سیٹ لنک غلط ہے یا اس کی میعاد ختم ہو چکی ہے۔", "sent": "اگر اکاؤنٹ موجود ہے تو ہم نے پاس ورڈ دوبارہ ترتیب دینے کی ہدایات بھیج دی ہیں۔", "complete": "آپ کا پاس ورڈ تبدیل ہو گیا ہے۔", "facebook": "فیس بک", "linkedin": "لنکڈ اِن", "socialError": "سوشل سائن اِن ناکام رہا۔ براہ کرم دوبارہ کوشش کریں۔", "logout": "سائن آؤٹ کریں"},
    invites: {"heading": "مسودہ دیکھنے کی دعوت", "email": "ای میل پتہ", "send": "دعوت بھیجیں", "sent": "دعوت بھیج دی گئی۔", "error": "یہ کام نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔", "list": "دعوتیں", "pending": "زیر انتظار", "accepted": "قبول شدہ", "expired": "میعاد ختم", "expires": "میعاد ختم ہوتی ہے", "revoke": "دعوت منسوخ کریں", "received": "مجھ سے شیئر کیے گئے", "owner": "کیس کا مالک", "empty": "کوئی شیئر کیا ہوا کیس نہیں۔", "open": "مسودہ دیکھیں", "accept": "دعوت قبول کریں"},
    title: "مواریث",
    checking: "سروس سے رابطہ جانچا جا رہا ہے…",
    connected: "سروس سے رابطہ قائم ہے۔",
    unavailable: "سروس ابھی دستیاب نہیں۔ براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔",
    cases: {"heading": "میرے محفوظ کیسز", "empty": "ابھی کوئی محفوظ کیس نہیں۔", "error": "کیس لوڈ یا کھولا نہیں جا سکا۔ براہ کرم دوبارہ کوشش کریں۔", "signIn": "اپنے محفوظ کیسز دیکھنے کے لیے سائن اِن کریں۔", "open": "کھولیں", "updated": "آخری تبدیلی", "heirs": "وارث", "draft": "مسودہ", "discardTitle": "غیر محفوظ تبدیلیاں ترک کریں؟", "discardBody": "آپ کے موجودہ کیس کی وہ تبدیلیاں جو میرے کیسز میں محفوظ نہیں ہوئیں ضائع ہو جائیں گی۔", "discardYes": "ہاں، ترک کریں اور کھولیں", "discardNo": "نہیں، میرا موجودہ کیس رکھیں", "sortLabel": "ترتیب بلحاظ", "sortRecent": "آخری تبدیلی", "sortName": "نام", "rename": "{name} کا نام تبدیل کریں", "renameSave": "محفوظ کریں", "renameCancel": "منسوخ کریں", "renameSaving": "محفوظ کیا جا رہا ہے…", "renameFailed": "کیس کا نام تبدیل نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔", "renameConflict": "یہ کیس کہیں اور تبدیل ہو چکا ہے۔ محفوظ شدہ نام دکھایا گیا ہے اور آپ کا متن برقرار ہے؛ دوبارہ کوشش کے لیے محفوظ کریں دبائیں۔", "retry": "دوبارہ کوشش کریں", "loading": "آپ کے محفوظ کیسز لوڈ ہو رہے ہیں…", "untitled": "بے نام کیس", "newCase": "نیا کیس شروع کریں", "newCaseFailed": "نیا کیس شروع نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔", "discardConfirmNew": "ہاں، ترک کریں اور نیا کیس شروع کریں", "delete": "{name} حذف کریں", "deleteTitle": "“{name}” حذف کریں؟", "deleteBody": "اسے واپس نہیں کیا جا سکتا۔ جن کے ساتھ یہ کیس شیئر کیا گیا تھا ان کی رسائی ختم ہو جائے گی، اور اس کے شیئر لنکس اور دعوتیں فوراً کام کرنا بند کر دیں گی۔", "deleteConfirm": "ہاں، کیس حذف کریں", "deleteCancel": "نہیں، کیس رکھیں", "deleting": "حذف کیا جا رہا ہے…", "deleted": "کیس حذف کر دیا گیا۔", "deleteFailed": "کیس حذف نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔"},
    share: {"heading": "شیئر لنکس", "preparing": "لنک بنایا جا رہا ہے…", "created": "نجی لنک بن گیا۔ اسے ابھی کاپی کر لیں؛ یہ صرف ایک بار دکھایا جاتا ہے۔", "urlLabel": "شیئر لنک", "copy": "لنک کاپی کریں", "copied": "کاپی ہو گیا۔", "copyFailed": "کاپی نہیں ہو سکا۔ لنک منتخب کر کے خود کاپی کریں۔", "createError": "لنک نہیں بن سکا۔ براہ کرم دوبارہ کوشش کریں۔", "listHeading": "موجودہ لنکس", "none": "کوئی فعال لنک نہیں۔", "privateBadge": "نجی", "publicBadge": "عوامی", "expires": "میعاد ختم ہوتی ہے", "expired": "میعاد ختم", "makePublic": "عوامی بنائیں", "makePrivate": "نجی بنائیں", "revoke": "منسوخ کریں", "actionError": "یہ کام نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔", "warningTitle": "تنبیہ: عوامی لنک", "warningBody": "اس لنک والا ہر شخص سائن اِن کیے بغیر خاندان کی نجی معلومات دیکھ سکتا ہے۔ اسے صرف تب عوامی بنائیں جب آپ اس پر راضی ہوں۔", "warningConfirm": "میں سمجھتا ہوں، اسے عوامی بنائیں", "cancel": "منسوخ کریں", "whatsappReady": "آپ کا نجی لنک واٹس ایپ پر بھیجنے کے لیے تیار ہے۔", "whatsappOpen": "واٹس ایپ کھولیں", "whatsappUnavailable": "یہاں واٹس ایپ نہیں کھل سکا۔ اوپر دیا گیا لنک کاپی کر کے کسی اور طریقے سے بھیجیں۔"},
    shared: {"heading": "شیئر کیا گیا کیس", "loading": "شیئر کیا گیا کیس لوڈ ہو رہا ہے…", "signInTitle": "یہ شیئر کیا گیا کیس دیکھنے کے لیے سائن اِن کریں۔", "signIn": "سائن اِن کریں", "createAccount": "اکاؤنٹ بنائیں", "unavailable": "یہ لنک دستیاب نہیں۔", "error": "شیئر کیا گیا کیس لوڈ نہیں ہو سکا۔", "retry": "دوبارہ کوشش کریں", "banner": "مسودہ، غیر مصدقہ۔ ابتدائی نتائج صرف معلومات کے لیے ہیں؛ یہ فتویٰ یا قانونی حکم نہیں۔", "readOnly": "مالک کے تازہ ترین محفوظ کیس کا صرف مطالعے کے لیے منظر۔ آپ اسے یہاں تبدیل یا اس کا نام تبدیل نہیں کر سکتے۔", "throttled": "بہت زیادہ درخواستیں۔ کچھ دیر بعد دوبارہ کوشش کریں۔", "privateBadge": "نجی", "publicBadge": "عوامی"},
    nav: {
      cases: "میرے محفوظ کیسز",
      account: "اکاؤنٹ",
      label: "مرکزی نیویگیشن",
      home: "مواریث",
      interview: "کیس شروع کریں",
      login: "لاگ اِن",
      signup: "سائن اپ",
      language: "زبان",
      discardAndSignOut: "ہاں، ترک کریں اور سائن آؤٹ کریں",
    },
    interview: {
      heading: "وراثت کا کیس شروع کریں",
      noscript: "اس صفحے کو جاوا اسکرپٹ درکار ہے۔ براہ کرم اپنے براؤزر میں اسے فعال کریں اور صفحہ دوبارہ لوڈ کریں۔",
      loading: "لوڈ ہو رہا ہے…",
      start: "ابھی شروع کریں",
      starting: "شروع ہو رہا ہے…",
      started: "آپ کا کیس شروع ہو گیا ہے۔",
      resumed: "خوش آمدید۔ آپ کا کیس دوبارہ شروع ہو گیا ہے۔",
      deceasedHeading: "متوفی کے بارے میں",
      genderLegend: "متوفی کی جنس",
      genderMale: "مرد",
      genderFemale: "عورت",
      estateLabel: "تقسیم کیا جانے والا ترکہ",
      estateHint: "اختیاری؛ آپ اسے بعد میں بھی شامل کر سکتے ہیں۔ قرض، تجہیز و تکفین کے اخراجات اور وصیتوں کے بعد بچنے والی رقم درج کریں۔ مشترکہ ملکیت کے اثاثے اور وہ اثاثے جن کا نامزد مستفید موجود ہو، ترکے کا حصہ نہیں ہو سکتے۔",
      currencyLabel: "ترکے کی کرنسی",
      currencyHint: "آپ جو رقم درج کرتے ہیں وہ اسی کرنسی میں ہے۔ اسے کبھی تبدیل نہیں کیا جاتا۔",
      currencyAutomatic: "خودکار: {label}",
      deceasedSave: "محفوظ کریں اور آگے بڑھیں",
      deceasedCancel: "منسوخ کریں",
      deceasedEdit: "متوفی کی معلومات تبدیل کریں",
      deceasedSummary: "متوفی",
      estateSummary: "تقسیم کیا جانے والا ترکہ",
      estateNone: "ابھی درج نہیں کیا گیا",
      heirsHeading: "وارث",
      heirsEmpty: "ابھی کوئی وارث نہیں۔ وارث شامل کرنے کے لیے کوئی رشتہ دبائیں۔",
      heirsListLabel: "شامل کیے گئے وارث",
      treeHeading: "خاندانی شجرہ",
      treeDeceased: "متوفی",
      treeDiedBefore: {"male": "پہلے فوت ہوا", "female": "پہلے فوت ہوئی"},
      treeDiedLater: {"male": "بعد میں فوت ہوا · اپنا ترکہ", "female": "بعد میں فوت ہوئی · اپنا ترکہ"},
      treeNoShare: "اس کیس میں کوئی حصہ نہیں",
      treeAddParent: "+ والدین شامل کریں",
      treeAddSpouse: "+ شریک حیات شامل کریں",
      treeFit: "شجرہ سمیٹیں",
      treeZoomIn: "بڑا کریں",
      treeZoomOut: "چھوٹا کریں",
      treeZoomStatus: "زوم {percent}",
      treeHint: "شجرے میں گھومنے کے لیے گھسیٹیں۔ زوم کے لیے بٹن استعمال کریں۔",
      heirRelationshipLabel: "متوفی سے رشتہ",
      heirRelationshipPlaceholder: "رشتہ منتخب کریں",
      heirRelationshipBlocked: "{relationship} (اب تک کے خاندان کے ساتھ وارث نہیں بنتا)",
      heirMoreRelatives: "مزید رشتہ دار",
      heirMoreRelativesLabel: "دوسرا رشتہ",
      addRelativesHeading: "رشتہ دار شامل کریں",
      addGroupSpouse: "شریک حیات",
      addGroupParents: "والدین",
      addGroupChildren: "اولاد",
      addGroupSiblings: "بہن بھائی",
      addRelative: "{relationship} شامل کریں",
      addRelativeHere: "یہاں رشتہ دار شامل کریں",
      addHereGroup: "{person} کے لیے شامل کیے جانے والے رشتہ دار",
      addHereNone: "یہاں کوئی رشتہ دار شامل نہیں کیا جا سکتا۔",
      dropHere: "یہاں چھوڑیں",
      dropNotHere: "اجازت نہیں",
      notAllowedHere: "یہاں اجازت نہیں: {reason}",
      positionNotAllowed: "{relationship} کو اس شخص کے ساتھ شامل نہیں کیا جا سکتا۔",
      conflictNotice: "یہ کیس دوسرے ٹیب میں تبدیل ہو گیا ہے۔ تازہ ترین ورژن دکھایا گیا ہے، اور آپ کی آخری تبدیلی محفوظ نہیں ہوئی۔",
      heirNameLabel: "نام (اختیاری)",
      heirEdit: "{heir} میں ترمیم کریں",
      heirRemove: "{heir} کو ہٹائیں",
      heirRemoveConfirm: "{heir} کو ہٹائیں؟",
      heirRemoveYes: "ہاں، ہٹائیں",
      heirRemoveNo: "رکھیں",
      heirNumbered: "{heir} نمبر {n}",
      editClose: "بند کریں",
      statusLegend: "وفات کے وقت کی حالت",
      statusAlive: "وفات کے وقت زندہ",
      statusDiedBefore: "متوفی سے پہلے یا اسی وقت فوت ہوا",
      statusDiedLater: "متوفی کے بعد، تقسیم سے پہلے فوت ہوا",
      laterDeathLimit: "ایک کیس میں زیادہ سے زیادہ دو بعد کی وفات شامل ہو سکتی ہیں۔",
      openOwnEstate: "اس کا اپنا ترکہ کھولیں: {heir}",
      laterDeathAddedMale: "{heir} بعد میں فوت ہوا۔ اس کے وارث شامل کرنے کے لیے اس کا اپنا ترکہ کھولیں۔",
      laterDeathAddedFemale: "{heir} بعد میں فوت ہوئی۔ اس کے وارث شامل کرنے کے لیے اس کا اپنا ترکہ کھولیں۔",
      estateLevel: "ترکے کی سطح",
      removeImpactIntro: "اس سے یہ بھی ہٹ جائے گا:",
      removeImpactEstate: "{heir} کا ترکہ",
      heirEditHeading: "وارث میں ترمیم",
      heirAdded: "{heir} شامل کر دیا گیا۔",
      heirsAdded: "{count} × {relationship} شامل کر دیے گئے۔",
      undoLastChange: "آخری تبدیلی واپس لیں",
      undoAction: "واپس لیں",
      undoDone: "آخری تبدیلی واپس لے لی گئی۔",
      undoFailed: "وہ تبدیلی واپس نہیں لی جا سکی۔ دوبارہ کوشش کریں۔",
      stepperFewer: "ایک {relationship} کم",
      stepperMore: "ایک {relationship} زیادہ",
      stepperCount: "شامل کیے جانے والے {relationship} کی تعداد",
      heirUpdated: "{heir} اپ ڈیٹ ہو گیا۔",
      heirLinked: "{heir} کو کیس میں پہلے سے موجود شخص سے جوڑ دیا گیا۔",
      heirUnlinked: "{heir} اب ایک نیا شخص ہے۔",
      linkSameAsLabel: "وہی شخص…",
      linkNobody: "کوئی اور نہیں (نیا شخص)",
      heirRemoved: "{heir} کو ہٹا دیا گیا۔",
      heirGone: "وہ وارث اب موجود نہیں۔ فہرست تازہ کر دی گئی ہے۔",
      // Successive deaths (Story 1.7b).
      deathsNavLabel: "اس کیس کی وفاتیں",
      deathsFirst: "پہلا متوفی",
      deathSecond: "دوسری وفات",
      deathThird: "تیسری وفات",
      deathLayerLabel: "{label} ({order})",
      deathMarked: "{heir} کو فوت شدہ نشان زد کیا گیا ہے؛ ان کے وارث شامل کریں۔",
      deathUnmarked: "{heir} اب فوت شدہ نشان زد نہیں ہیں؛ ان کے وارث ہٹا دیے گئے۔",
      heirsOfHeading: "{heir} کے وارث",
      heirAlsoDied: "یہ بھی فوت ہوئے: {heir}",
      heirOpenLayer: "ان کے وارث کھولیں: {heir}",
      heirDidNotDie: "فوت نہیں ہوئے: {heir}",
      heirDidNotDieConfirm: "{heir} فوت نہیں ہوئے؟ ان کے وارث بھی ہٹا دیے جائیں گے۔",
      heirDidNotDieYes: "ہاں، فوت نہیں ہوئے",
      heirRemoveConfirmDeceased: "{heir} کو ہٹائیں؟ ان کی وفات اور ان کے وارث بھی ہٹا دیے جائیں گے۔",
      relativesQuestion: "یہ شخص بعد میں فوت ہونے والے سے کس رشتے سے متعلق ہے؟",
      relativesMotherQuestion: "ان کی والدہ کون ہیں؟",
      sharedFatherQuestion: "کیا شوہر تمام بچوں کا والد ہے؟",
      relativesNone: "ان میں سے کوئی نہیں",
      relativesYes: "ہاں",
      relativesNo: "نہیں",
      relativesSubmit: "آگے بڑھیں",
      deathOrderQuestion: "پہلے کون فوت ہوا؟",
      deathOrderSimultaneous: "ایک ہی وقت میں",
      deathOrderUnknown: "معلوم نہیں",
      deathOrderCancel: "منسوخ کریں",
      previewOf: "{deceased} کا {heir}",
      previewLayerPrompt: "حصے یہاں دیکھنے کے لیے ہر فوت شدہ شخص کے وارث شامل کریں۔",
      formSaving: "محفوظ کیا جا رہا ہے…",
      startOverConfirm: "دوبارہ شروع کرنے سے اس کیس میں درج متوفی اور وارث حذف ہو جائیں گے۔ کیا آپ جاری رکھنا چاہتے ہیں؟",
      startOverYes: "ہاں، دوبارہ شروع کریں",
      startOverNo: "نہیں، میرا کیس رکھیں",
      relationships: relationshipTerms("ur"),
      fieldErrors: {
        anchor: {
          not_allowed: "وہ رشتہ دار اب وہاں شامل نہیں کیا جا سکتا۔",
          schema_unsupported: "یہ کیس ابھی یہ درج نہیں کر سکتا کہ کوئی رشتہ دار کس سے منسلک ہے۔",
        },
        status: {
          invalid: "درست حالت منتخب کریں۔",
          schema_unsupported: "یہ کیس ابھی متوفی سے پہلے کی وفات درج نہیں کر سکتا۔",
          first_estate_only: "متوفی سے پہلے کی وفات صرف پہلے ترکے میں درج کی جا سکتی ہے۔",
          status_locked: "جب تک یہ شخص کسی سے جڑا ہو یا اس کا اپنا ترکہ ہو، اس کی حالت تبدیل نہیں ہو سکتی۔",
        },
        gender: {
          required: "متوفی کی جنس منتخب کریں۔",
          invalid: "مرد یا عورت منتخب کریں۔",
          has_husband: "اس خاندان میں شوہر محفوظ ہے، اس لیے متوفی مرد نہیں ہو سکتا۔ شوہر کو ہٹائیں، یا عورت منتخب کریں۔",
          has_wife: "اس خاندان میں بیوی محفوظ ہے، اس لیے متوفی عورت نہیں ہو سکتی۔ بیوی کو ہٹائیں، یا مرد منتخب کریں۔",
          has_both_spouses: "شوہر اور بیوی دونوں محفوظ ہیں، جو کسی بھی جنس کے ساتھ نہیں ملتا۔ ان میں سے ایک کو ہٹائیں، پھر محفوظ کریں۔",
        },
        estate: {
          invalid: "اعداد اور زیادہ سے زیادہ ایک اعشاری علامت کے ساتھ درست رقم درج کریں۔ ہزاروں کی علامت استعمال نہ کریں۔",
          not_positive: "رقم صفر سے زیادہ ہونی چاہیے۔",
          too_large: "رقم بہت بڑی ہے۔ اعشاریہ سے پہلے زیادہ سے زیادہ 15 ہندسے استعمال کریں۔",
          decimals: "زیادہ سے زیادہ 2 اعشاری مقامات استعمال کریں۔",
          currency_precision: "یہ کرنسی اتنے اعشاری مقامات کی اجازت نہیں دیتی۔ رقم تبدیل کریں یا دوسری کرنسی منتخب کریں۔",
        },
        currency: {
          invalid_currency: "فہرست میں سے کرنسی منتخب کریں۔",
          offsets_precision: "ایک محفوظ شدہ ہبہ یا وصیت میں اس کرنسی کی اجازت سے زیادہ اعشاری مقامات ہیں۔ پہلے وہ رقوم تبدیل کریں۔",
        },
        relationship: {
          gender_locked: "یہ شخص کسی سے جڑا ہے یا فوت شدہ درج ہے، اس لیے اس کی جنس تبدیل نہیں ہو سکتی۔ اسی جنس والا رشتہ منتخب کریں۔",
          lineage_locked: "ایک اور رشتہ دار اسی شخص کے واسطے سے درج ہے، اس لیے یہ رشتہ منتخب نہیں کیا جا سکتا۔ پہلے اس رشتہ دار کو ہٹائیں۔",
          required: "رشتہ منتخب کریں۔",
          invalid: "فہرست میں سے رشتہ منتخب کریں۔",
          second_father: "صرف ایک والد درج کیا جا سکتا ہے۔ محفوظ شدہ والد میں ترمیم کریں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          second_mother: "صرف ایک والدہ درج کی جا سکتی ہے۔ محفوظ شدہ والدہ میں ترمیم کریں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          second_husband: "صرف ایک شوہر درج کیا جا سکتا ہے۔ محفوظ شدہ شوہر میں ترمیم کریں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          second_grandfather: "صرف ایک دادا درج کیا جا سکتا ہے۔ محفوظ شدہ دادا میں ترمیم کریں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          second_paternal_grandmother: "صرف ایک دادی درج کی جا سکتی ہے۔ محفوظ شدہ دادی میں ترمیم کریں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          second_maternal_grandmother: "صرف ایک نانی درج کی جا سکتی ہے۔ محفوظ شدہ نانی میں ترمیم کریں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          second_maternal_grandfather: "صرف ایک نانا درج کیا جا سکتا ہے۔ محفوظ شدہ نانا میں ترمیم کریں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          fifth_wife: "زیادہ سے زیادہ چار بیویاں درج کی جا سکتی ہیں۔ محفوظ شدہ بیویوں میں سے کسی ایک میں ترمیم کریں یا اسے ہٹائیں، یا اس رشتہ دار کے لیے کوئی اور رشتہ منتخب کریں۔",
          husband_of_male: "متوفی مرد درج ہے، اور مرد کا کوئی شوہر نہیں ہوتا۔ اگر آپ کی مراد شریک حیات ہے تو بیوی منتخب کریں، یا متوفی کی جنس درست کریں۔",
          wife_of_female: "متوفی عورت درج ہے، اور عورت کی کوئی بیوی نہیں ہوتی۔ اگر آپ کی مراد شریک حیات ہے تو شوہر منتخب کریں، یا متوفی کی جنس درست کریں۔",
        },
        relatives: { required: "براہ کرم رشتوں سے متعلق سوالات کے جواب دیں۔", invalid: "پیش کیے گئے جوابات میں سے ایک منتخب کریں۔" },
        empty: { invalid: "وہ درخواست پڑھی نہیں جا سکی۔" },
        same_as: {
          gender_mismatch: "منتخب شخص کی جنس مختلف ہے۔ اسی جنس والا شخص منتخب کریں، یا رشتہ درست کریں۔",
          not_alive: "منتخب شخص اس وفات کے وقت زندہ نہیں تھا۔ ایسا شخص منتخب کریں جو اس وقت زندہ تھا۔",
          already_linked: "یہ شخص پہلے ہی ان وارثوں میں شامل ہے۔ موجودہ اندراج میں ترمیم کریں، یا کوئی اور شخص منتخب کریں۔",
          not_allowed: "اس رشتہ دار کو یہاں کسی اور شخص سے نہیں جوڑا جا سکتا۔",
        },
        death: {
          order_required: "ان وفاتوں کی ترتیب درکار ہے۔ منتخب کریں کہ پہلے کون فوت ہوا۔",
          simultaneous: "ایک ہی وقت کی وفاتیں معاون نہیں ہیں۔ وفات کی ترتیب جانچیں؛ صرف تب آگے بڑھیں جب وہ معلوم ہو۔",
          unknown: "نامعلوم ترتیبِ وفات معاون نہیں۔ آگے بڑھنے سے پہلے جانچیں کہ پہلے کون فوت ہوا۔",
          order_conflict: "منتخب ترتیبِ وفات درج شدہ وارثوں سے متصادم ہے۔ ترتیب اور ہر فوت شدہ شخص کے وارث جانچیں۔",
          limit: "اس کیس میں پہلے ہی دو بعد کی وفاتیں ہیں، جو معاون حد ہے۔ نئی وفات شامل کرنے سے پہلے کوئی درج شدہ وفات ہٹائیں۔",
          already_deceased: "یہ شخص پہلے ہی فوت شدہ درج ہے۔ اس کے بجائے موجودہ وفات میں ترمیم کریں۔",
        },
        name: {
          invalid: "نام میں ایسے حروف ہیں جن کی اجازت نہیں۔",
          too_long: "نام 100 حروف سے لمبا ہے۔",
        },
        heirs: { limit: "آپ 50 وارثوں کی حد تک پہنچ چکے ہیں۔" },
        case: { deceased_required: "پہلے متوفی کی معلومات درج کریں۔" },
      },
      madhabLabel: "مسلک",
      madhabChange: "مسلک تبدیل کریں",
      madhabLegend: "اس کیس کے لیے فقہی مسلک منتخب کریں",
      madhabDefaultNotice: "ڈیفالٹ طور پر حنبلی منتخب ہے۔ اگر کوئی اور مسلک اس کیس پر لاگو ہوتا ہے تو اسے منتخب کریں۔",
      madhabContinue: "آگے بڑھیں",
      madhabCancel: "موجودہ انتخاب رکھیں",
      madhabSaving: "محفوظ کیا جا رہا ہے…",
      madhabs: madhabTerms("ur"),
      existing: "آپ کا ایک کیس پہلے سے جاری ہے۔ کیا آپ اسے دوبارہ شروع کرنا چاہتے ہیں یا نئے سرے سے آغاز کرنا چاہتے ہیں؟",
      resume: "میرا کیس جاری رکھیں",
      startOver: "نئے سرے سے شروع کریں",
      expired: "آپ کے پچھلے کیس کی میعاد ختم ہو چکی ہے۔ آپ نیا کیس شروع کر سکتے ہیں۔",
      expiredTitle: "اس کیس کی میعاد ختم ہو چکی ہے",
      expiredLifetime: "جو کیسز میرے کیسز میں محفوظ نہیں کیے جاتے وہ آخری تبدیلی کے بعد 24 گھنٹے تک رکھے جاتے ہیں۔",
      openFailed: "منتخب کیس نہیں کھل سکا۔",
      backToCases: "میرے کیسز پر واپس جائیں",
      throttled: "بہت زیادہ کوششیں۔ براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔",
      failed: "ہم سروس تک نہیں پہنچ سکے۔ براہ کرم دوبارہ کوشش کریں۔",
      currencyFit: "کچھ تبدیل نہیں ہوا۔ پہلے ترکے کی رقم یا ہبہ اور وصیت کی رقوم درست کریں، پھر دوبارہ کوشش کریں۔",
      retry: "دوبارہ کوشش کریں",
      recheck: "دوبارہ جانچیں",
      previewHeading: "حصوں کا پیشگی جائزہ",
      previewPrompt: "حصے یہاں دیکھنے کے لیے کوئی وارث شامل کریں۔",
      previewWaiting: "جائزہ اپ ڈیٹ ہو رہا ہے…",
      previewReadyCount: "وارث: {count}۔ حصے تیار ہیں۔",
      previewStillWorking: "جائزے پر ابھی کام جاری ہے…",
      offlineEditing: "آپ آف لائن ہیں۔ ترمیم جاری رکھنے کے لیے دوبارہ جڑیں۔",
      previewSchool: "{school} مسلک کے تحت حساب کیا گیا۔ یہ پیشگی جائزہ ہے، حتمی حکم نہیں۔",
      schoolsAgree: "چاروں سنی مسالک میں ایک ہی نتیجہ",
      schoolsDiffer: "اس خاندان کے لیے مسالک میں اختلاف ہے",
      schoolsDifferBecause: "وجہ:",
      chooseSchool: "آپ کس فقہی مسلک کی پیروی کرتے ہیں؟",
      previewUpdated: "حصوں کا جائزہ اپ ڈیٹ ہو گیا۔",
      previewShare: "حصہ",
      previewAmount: "رقم",
      previewNoShare: "اس کیس میں کوئی حصہ نہیں ملتا۔",
      previewUnallocated: "باقی رقم جو کسی وارث کو الاٹ نہیں ہوئی",
      previewRounding: "گول کرنے کی تصحیح",
      previewUnavailable: "اس کیس کے لیے جائزہ دستیاب نہیں۔ آپ وارث شامل کرتے رہ سکتے ہیں۔",
      previewReasons: refusalTerms("ur"),
      previewFailed: "جائزہ لوڈ نہیں ہو سکا۔ آپ کے خاندان کی معلومات محفوظ ہیں، اور آپ جاری رکھ سکتے ہیں۔",
      previewThrottled: "اس وقت جائزے کی بہت زیادہ درخواستیں ہیں۔ آپ کے اگلے محفوظ کرنے پر جائزہ دوبارہ کوشش کرے گا، اور آپ جاری رکھ سکتے ہیں۔",
      previewGone: "اس کیس کا کوئی جائزہ نہیں کیونکہ یہ دوسرے ٹیب میں تبدیل ہو گیا۔",
      previewExpired: "یہ کیس اب دستیاب نہیں۔ جاری رکھنے کے لیے صفحہ دوبارہ لوڈ کریں۔",
      previewRetry: "جائزہ دوبارہ لوڈ کریں",
      previewResultsLink: "مکمل نتائج دیکھیں",
      unsavedNotice: "تبدیلیاں ابھی میرے کیسز میں محفوظ نہیں ہوئیں",
      unsavedLink: "مکمل نتائج",
      startOverUnsaved: "جو تبدیلیاں میرے کیسز میں محفوظ نہیں ہوئیں وہ ضائع ہو جائیں گی۔",
      autosaveNeedsHeirs: "میرے کیسز میں محفوظ کرنے کے لیے کم از کم ایک وارث شامل کریں۔",
      autosaveUnavailable: "یہ محفوظ شدہ کیس اب دستیاب نہیں، اس لیے تبدیلیاں خودکار طور پر محفوظ نہیں ہوں گی۔",
      contactHelp: "مدد چاہیے؟ سپورٹ سے رابطہ کریں",
      countryLawLink: "کسی ملک کے قانون کے تحت حساب کریں",
      countryLawHeading: "کسی ملک کا قانون منتخب کریں",
      countryLawLoading: "ملکی قوانین لوڈ ہو رہے ہیں…",
      countryLawNone: "ابھی کوئی ملکی قانون دستیاب نہیں۔",
      countryLawLoadFailed: "ملکی قوانین لوڈ نہیں ہو سکے۔",
      countryLawBack: "چاروں مسالک پر واپس جائیں",
      countryLawBeta: "تجرباتی",
      countryLawBetaNote: "تجرباتی: اس ملکی پری سیٹ کا ابھی کسی اہل عالم نے جائزہ نہیں لیا۔",
      countryLawGone: "یہ ملکی قانون اب دستیاب نہیں۔",
      countryLawUncited: "یہ ملکی قانون اس خاندان کے لیے درکار کسی اصول کا حوالہ نہیں دے سکتا، اس لیے کوئی حصہ نہیں دکھایا گیا۔",
      bequestPromptLabel: "کسی ملک کے قانون کے تحت وصیتِ واجبہ",
      bequestPromptNotNow: "ابھی نہیں",
      bequestPromptDismissFailed: "ہم وہ انتخاب محفوظ نہیں کر سکے، اس لیے تجویز برقرار ہے۔ دوبارہ کوشش کریں۔",
      bequest: {
        beneficiaryNote: term("ur", "bequest.beneficiary_note"),
        beneficiaries: term("ur", "bequest.beneficiaries"),
        stepsHeading: term("ur", "bequest.steps_heading"),
        stepsToggle: term("ur", "bequest.steps_toggle"),
        source: term("ur", "bequest.source"),
      },
      countryFacts: {
        heading: "اس ملک کے قانون کو جن سوالات کے جواب درکار ہیں",
        estateHeading: "{name} کے ترکے کے لیے",
        legends: { sect: "کیا متوفی سنی تھا؟", pregnancy: "کیا کوئی ایسا غیر پیدا شدہ بچہ ہے جو وارث بن سکتا ہو؟", killing: "کیا کسی وارث نے متوفی کو قتل کیا؟", mixed_religion: "کیا متوفی اور کوئی وارث مختلف مذاہب کے پیروکار ہیں؟", unknown_death_order: "کیا یہ معلوم نہیں کہ پہلے کون فوت ہوا؟" },
        yes: "ہاں",
        no: "نہیں",
        sect: { sunni: "سنی", shia: "شیعہ", other_religion: "کوئی اور مذہب", unknown: "معلوم نہیں" },
        offsets: {
          heading: "پہلے سے دیے گئے ہبے اور وصیتیں",
          estateNote: "ترکے کی رقم وہ درج کریں جو قرض اور تجہیز و تکفین کے اخراجات کے بعد بچی ہو۔ وصیتِ واجبہ یا یہاں درج اختیاری وصیتیں منہا نہ کریں، کیونکہ حساب انہیں خود الگ کرتا ہے۔",
          legendGift: "متوفی کی زندگی میں {name} کو ہبہ",
          legendBequest: "{name} کے لیے اختیاری وصیت",
          none: "کوئی نہیں",
          amount: "ایک رقم",
          amountLabel: "SAR میں رقم",
          amountLabelCurrency: "{currency} میں رقم",
          save: "محفوظ کریں",
          estateRequired: "ہبہ یا وصیت صفر سے زیادہ ہے، اس لیے حساب کو ترکے کی رقم درکار ہے۔ اسے متوفی کی معلومات میں شامل کریں۔",
          errors: { invalid: "کوئی عدد درج کریں جیسے 1250 یا 1250.50۔", decimals: "زیادہ سے زیادہ دو اعشاری مقامات استعمال کریں۔", currency_precision: "اس رقم میں منتخب کرنسی کی اجازت سے زیادہ اعشاری مقامات ہیں۔", too_large: "وہ رقم بہت بڑی ہے۔", generic: "وہ محفوظ نہیں ہو سکا۔ دوبارہ کوشش کریں۔" },
        },
      },
      autosavePinChanged: "ملکی قانون کا نیا ورژن میرے کیسز میں رکھنے کے لیے محفوظ کریں۔",
      countryRecalcNotice: "{country} کے قانون کا نیا ورژن موجود ہے ({newer})۔ یہ کیس {pinned} کا ورژن استعمال کرتا ہے۔ دوبارہ حساب کریں؟",
      countryRecalculate: "دوبارہ حساب کریں",
      countryPinnedLine: "ملکی قانون: {country}، {date} کا ورژن",
      countrySharedNewer: "اس ملکی قانون کا نیا ورژن موجود ہے ({date})۔ صرف کیس کا مالک دوبارہ حساب کر سکتا ہے۔",
    },
    results: {
      save: "محفوظ کریں",
      shareAction: "شیئر کریں",
      whatsappAction: "واٹس ایپ",
      saving: "محفوظ ہو رہا ہے",
      saved: "میرے کیسز میں محفوظ ہو گیا",
      saveError: "محفوظ نہیں ہو سکا۔ آپ کا خاندان یہیں موجود ہے۔ دوبارہ کوشش کریں۔",
      saveNeedsSchool: "محفوظ کرنے سے پہلے فقہی مسلک منتخب کریں۔",
      saveConflict: "یہ کیس کہیں اور تبدیل ہو گیا۔ آپ کا خاندان یہیں موجود ہے۔",
      saveRetry: "دوبارہ کوشش کریں",
      conflictOpenLatest: "تازہ ترین ورژن کھولیں",
      conflictSaveAsNew: "نئے کیس کے طور پر محفوظ کریں",
      conflictBusy: "کام جاری ہے…",
      conflictOpenFailed: "تازہ ترین ورژن نہیں کھل سکا۔ آپ کا خاندان یہیں موجود ہے۔ دوبارہ کوشش کریں۔",
      conflictCreateFailed: "نئے کیس کے طور پر محفوظ نہیں ہو سکا۔ آپ کا خاندان یہیں موجود ہے۔ دوبارہ کوشش کریں۔",
      copyName: "{name} (کاپی)",
      nameTitle: "اس کیس کو نام دیں",
      nameLabel: "کیس کا نام",
      nameCounter: "{count} / 100",
      nameTooLong: "نام 100 حروف سے لمبا ہے۔",
      nameInvalid: "یہ نام قبول نہیں۔ اسے تبدیل کر کے دوبارہ کوشش کریں۔",
      nameSubmit: "محفوظ کریں",
      nameCancel: "منسوخ کریں",
      authTitle: "جاری رکھنے کے لیے سائن اِن کریں یا اکاؤنٹ بنائیں",
      signIn: "سائن اِن کریں",
      createAccount: "اکاؤنٹ بنائیں",
      close: "بند کریں",
      pdfDownload: "پی ڈی ایف ڈاؤن لوڈ کریں (مسودہ)",
      pdfBusy: "مسودہ تیار ہو رہا ہے…",
      pdfRetry: "ڈاؤن لوڈ دوبارہ کریں",
      pdfFailed: "مسودہ ڈاؤن لوڈ نہیں ہو سکا۔ دوبارہ کوشش کریں۔",
      pdfUnavailable: "ڈاؤن لوڈ سے پہلے انٹرویو پر واپس جا کر کیس جانچیں۔",
      pdfThrottled: "بہت زیادہ درخواستیں۔ انتظار کریں اور دوبارہ کوشش کریں۔",
      pdfTimeout: "ڈاؤن لوڈ کا وقت ختم ہو گیا۔ دوبارہ کوشش کریں۔",
      heading: "نتائج",
      loading: "نتائج لوڈ ہو رہے ہیں…",
      loadFailed: "کیس لوڈ نہیں ہو سکا۔ براہ کرم دوبارہ کوشش کریں۔",
      loadRetry: "دوبارہ کوشش کریں",
      emptyCase: "نتائج دکھانے کے لیے کوئی کیس نہیں۔",
      incompleteCase: "کیس نامکمل ہے: نتائج دیکھنے کے لیے انٹرویو میں مسلک، متوفی اور وارث شامل کریں۔",
      startInterview: "انٹرویو شروع کریں",
      backToInterview: "انٹرویو پر واپس جائیں",
      school: "{school} مسلک کے تحت حساب کیا گیا۔",
      sharesHeading: "حصے",
      share: "حصہ",
      percent: "فیصد",
      kirat: "قیراط (24 میں سے)",
      amount: "رقم",
      noShare: "اس کیس میں کوئی حصہ نہیں ملتا۔",
      proofToggleFor: "{heir} کا حصہ کیسے نکالا گیا",
      proofToggle: "یہ حصہ کیسے نکالا گیا",
      proofRule: "اصول",
      proofCondition: "شرط",
      proofBlockedBy: "جس کی وجہ سے محروم",
      proofSchoolRule: "مسلک کا اصول",
      proofOption: "اختیار",
      proofFraction: "مقررہ حصہ",
      proofVerse: "آیت",
      proofSource: "ماخذ",
      stepsHeading: "حساب کے مراحل",
      schoolRulesHeading: "لاگو کیے گئے مسلک کے اصول",
      layeredNote: "متواتر وفاتوں کے حصوں کی وضاحت ابھی دستیاب نہیں۔",
      familyHeading: "خاندان",
      table: {
        caption: "وراثت کا جدول",
        death: "وفات {n}",
        deceasedShare: "متوفی کے حصے",
        multiplier: "ضارب",
        jamia: "جامعہ",
        noShare: "کوئی حصہ نہیں",
        unallocated: "غیر الاٹ شدہ",
        tamathul: "تماثل",
        tawafuq: "توافق",
        tabayun: "تباین",
        name: "نام",
        relation: "رشتہ",
        prescribed: "مقررہ حصہ",
        residuary: "عصبہ",
        blocked: "محروم",
        total: "کل",
        percent: "فیصد",
        kirat: "قیراط (24 میں سے)",
        amount: "رقم",
        noteFor: "{heir} کا حصہ کیسے نکالا گیا",
        noteTitle: "{heir} کے حصے کی وضاحت",
        noteHint: "کسی وارث پر ہوور کریں، فوکس کریں یا کلک کریں تاکہ اس کا حصہ نکالنے کا طریقہ دکھائی دے۔ بند کرنے کے لیے Escape دبائیں۔",
      },
      contactHelp: "مدد چاہیے؟ سپورٹ سے رابطہ کریں",
    },
    cta: "ابھی کیس شروع کریں",
    pageError: { title: "یہ صفحہ درست طور پر لوڈ نہیں ہوا", body: "جاری رکھنے کے لیے صفحہ دوبارہ لوڈ کریں۔ آپ کے محفوظ جوابات برقرار ہیں۔", reload: "صفحہ دوبارہ لوڈ کریں", interview: "انٹرویو پر واپس جائیں" },
    footer: {
      "label": "سائٹ کی معلومات",
      "about": "تعارف",
      "terms": "شرائط و ضوابط",
      "privacy": "رازداری کی پالیسی",
      "note": "مواریث ایک حسابی معاون ہے، فتویٰ یا قانونی مشورہ نہیں۔",
      "contact": "رابطہ",
      "whatsapp": "واٹس ایپ",
      "whatsappGreeting": "السلام علیکم، مجھے مواریث کے بارے میں مدد چاہیے۔",
    },
    contact: {
      heading: "سپورٹ سے رابطہ کریں",
      topicLabel: "موضوع",
      messageLab: "پیغام",
      messageHint: "اپنا سوال یا مسئلہ بیان کریں",
      emailLabel: "ای میل پتہ",
      caseLinkLabel: "کیس کا لنک (اختیاری)",
      caseLinkHint: "اگر آپ کا سوال کسی خاص کیس سے متعلق ہے تو اس کا لنک یہاں چسپاں کریں",
      submit: "بھیجیں",
      submitting: "بھیجا جا رہا ہے…",
      successSent: "درخواست موصول ہو گئی۔ ٹکٹ نمبر {number}، تصدیق آپ کے ای میل پر بھیج دی گئی ہے۔",
      successPending: "درخواست موصول ہو گئی۔ ٹکٹ نمبر {number}۔ آپ کو جلد تصدیقی ای میل ملے گی۔",
      whatsappLabel: "واٹس ایپ پر ہم سے رابطہ کریں",
      whatsappGreeting: "السلام علیکم، مجھے مواریث کے بارے میں مدد چاہیے۔",
      retryAt: "بہت زیادہ درخواستیں۔ {time} کے بعد دوبارہ کوشش کریں۔",
      errorNetwork: "سرور تک رسائی نہیں ہو سکی۔ آپ کا پیغام نہیں بھیجا گیا۔",
      errorRejected: "آپ کی درخواست پر کارروائی نہیں ہو سکی۔ اپنی تفصیلات جانچیں اور دوبارہ کوشش کریں۔",
      errorUnknown: "ایک غیر متوقع خرابی پیش آئی۔ براہ کرم دوبارہ کوشش کریں۔",
      fieldRequired: "یہ خانہ ضروری ہے۔",
      fieldInvalid: "یہ قدر قبول نہیں کی جا سکتی۔ اسے جانچیں اور دوبارہ کوشش کریں۔",
      topicInvalid: "فہرست میں سے کوئی موضوع منتخب کریں۔",
      messageTooLong: "آپ کا پیغام بہت لمبا ہے۔ اسے {limit} حروف یا اس سے کم تک مختصر کریں۔",
      emailInvalid: "درست ای میل پتہ درج کریں، مثلاً name@example.com۔",
      caseLinkInvalid: "https:// سے شروع ہونے والا مکمل لنک درج کریں۔",
      caseLinkTooLong: "یہ لنک بہت لمبا ہے۔",
      loadError: "فارم لوڈ نہیں ہو سکا۔",
      characterCount: "{count} / {limit}",
    },
  },
  hi: {
    supportDeletion: {
      heading: "अपना सहायता टिकट हटाएँ",
      explanation: "नीचे दिया बटन दबाने पर आपका सहायता टिकट और उसके सभी संदेश हमेशा के लिए हट जाएँगे। इसे वापस नहीं किया जा सकता।",
      confirm: "टिकट हमेशा के लिए हटाएँ",
      working: "हटाया जा रहा है...",
      deleted: "टिकट और उसके सभी संदेश हटा दिए गए हैं।",
      invalid: "यह लिंक अमान्य है, इसकी अवधि समाप्त हो चुकी है या यह पहले ही इस्तेमाल हो चुका है।",
      contactLink: "हमसे संपर्क करें",
      error: "अभी टिकट हटाया नहीं जा सका। कृपया फिर से कोशिश करें।",
      retry: "फिर से कोशिश करें",
    },
    account: {
      heading: "खाता",
      save: "बदलाव सहेजें",
      saved: "आपके बदलाव सहेज लिए गए हैं।",
      passwordLink: "पासवर्ड बदलें",
      emailNote: "आपका ईमेल पता यहाँ बदला नहीं जा सकता।",
      contactLink: "इसे बदलने के लिए हमसे संपर्क करें",
    },
    auth: {
      change: "पासवर्ड बदलें",
      old_password: "मौजूदा पासवर्ड",
      noPassword: "यह खाता फ़ेसबुक या लिंक्डइन से साइन इन करता है और इसमें बदलने के लिए कोई पासवर्ड नहीं है।",
      passwordRequirements: "कम से कम 8 अक्षर रखें, अपने यूज़रनेम और आम पासवर्डों से मिलता-जुलता पासवर्ड न रखें, और केवल अंकों वाला पासवर्ड न रखें।",
      login: "साइन इन करें",
      signup: "खाता बनाएँ",
      reset: "पासवर्ड रीसेट करें",
      confirm: "नया पासवर्ड चुनें",
      username: "यूज़रनेम",
      email: "ईमेल पता",
      password: "पासवर्ड",
      password2: "पासवर्ड की पुष्टि करें",
      new_password1: "नया पासवर्ड",
      new_password2: "नए पासवर्ड की पुष्टि करें",
      pending: "कृपया प्रतीक्षा करें...",
      throttled: "कृपया बाद में फिर से कोशिश करें।",
      error: "कनेक्ट नहीं हो सका। कृपया फिर से कोशिश करें।",
      invalid: "यह रीसेट लिंक अमान्य है या इसकी अवधि समाप्त हो चुकी है।",
      sent: "यदि इस पते से कोई खाता है, तो हमने पासवर्ड रीसेट करने के निर्देश भेज दिए हैं।",
      complete: "आपका पासवर्ड बदल दिया गया है।",
      facebook: "फ़ेसबुक",
      linkedin: "लिंक्डइन",
      socialError: "सोशल साइन इन विफल रहा। कृपया फिर से कोशिश करें।",
      logout: "साइन आउट करें",
    },
    invites: {
      heading: "ड्राफ़्ट देखने का निमंत्रण",
      email: "ईमेल पता",
      send: "निमंत्रण भेजें",
      sent: "निमंत्रण भेज दिया गया।",
      error: "यह काम नहीं हो सका। कृपया फिर से कोशिश करें।",
      list: "निमंत्रण",
      pending: "लंबित",
      accepted: "स्वीकार किया गया",
      expired: "अवधि समाप्त",
      expires: "समाप्ति",
      revoke: "निमंत्रण वापस लें",
      received: "मेरे साथ साझा किए गए",
      owner: "केस के मालिक",
      empty: "कोई साझा केस नहीं है।",
      open: "ड्राफ़्ट देखें",
      accept: "निमंत्रण स्वीकार करें",
    },
    title: "मवारीस",
    checking: "सेवा से कनेक्शन जाँचा जा रहा है…",
    connected: "सेवा से जुड़ गए हैं।",
    unavailable: "सेवा अभी उपलब्ध नहीं है। कृपया बाद में फिर से कोशिश करें।",
    cases: {
      heading: "मेरे सहेजे हुए केस",
      empty: "अभी कोई सहेजा हुआ केस नहीं है।",
      error: "केस लोड या खोला नहीं जा सका। कृपया फिर से कोशिश करें।",
      signIn: "अपने सहेजे हुए केस देखने के लिए साइन इन करें।",
      open: "खोलें",
      updated: "अपडेट किया गया",
      heirs: "वारिस",
      draft: "ड्राफ़्ट",
      discardTitle: "बिना सहेजे बदलाव छोड़ दें?",
      discardBody: "आपके मौजूदा केस के जो बदलाव \"मेरे केस\" में सहेजे नहीं गए हैं, वे खो जाएँगे।",
      discardYes: "हाँ, छोड़ें और खोलें",
      discardNo: "नहीं, मेरा मौजूदा केस रखें",
      sortLabel: "क्रमबद्ध करें",
      sortRecent: "हाल में बदला गया",
      sortName: "नाम",
      rename: "{name} का नाम बदलें",
      renameSave: "सहेजें",
      renameCancel: "रहने दें",
      renameSaving: "सहेजा जा रहा है…",
      renameFailed: "केस का नाम बदला नहीं जा सका। कृपया फिर से कोशिश करें।",
      renameConflict: "यह केस कहीं और बदला गया है। सहेजा हुआ नाम दिखाया गया है और आपका लिखा पाठ रखा गया है; फिर से कोशिश करने के लिए \"सहेजें\" दबाएँ।",
      retry: "फिर से कोशिश करें",
      loading: "आपके सहेजे हुए केस लोड हो रहे हैं…",
      untitled: "बिना नाम का केस",
      newCase: "नया केस शुरू करें",
      newCaseFailed: "नया केस शुरू नहीं हो सका। कृपया फिर से कोशिश करें।",
      discardConfirmNew: "हाँ, छोड़ें और नया केस शुरू करें",
      delete: "{name} हटाएँ",
      deleteTitle: "“{name}” हटाएँ?",
      deleteBody: "इसे वापस नहीं किया जा सकता। जिन लोगों के साथ यह केस साझा किया गया था, उनकी पहुँच खत्म हो जाएगी और इसके साझा लिंक व निमंत्रण तुरंत काम करना बंद कर देंगे।",
      deleteConfirm: "हाँ, केस हटाएँ",
      deleteCancel: "नहीं, केस रखें",
      deleting: "हटाया जा रहा है…",
      deleted: "केस हटा दिया गया।",
      deleteFailed: "केस हटाया नहीं जा सका। कृपया फिर से कोशिश करें।",
    },
    share: {
      heading: "साझा करने के लिंक",
      preparing: "लिंक बनाया जा रहा है…",
      created: "निजी लिंक बन गया। इसे अभी कॉपी कर लें; यह केवल एक बार दिखाया जाता है।",
      urlLabel: "साझा लिंक",
      copy: "लिंक कॉपी करें",
      copied: "कॉपी हो गया।",
      copyFailed: "कॉपी नहीं हो सका। लिंक चुनकर हाथ से कॉपी करें।",
      createError: "लिंक बनाया नहीं जा सका। कृपया फिर से कोशिश करें।",
      listHeading: "मौजूदा लिंक",
      none: "कोई सक्रिय लिंक नहीं है।",
      privateBadge: "निजी",
      publicBadge: "सार्वजनिक",
      expires: "समाप्ति",
      expired: "अवधि समाप्त",
      makePublic: "सार्वजनिक करें",
      makePrivate: "निजी करें",
      revoke: "रहने दें",
      actionError: "यह काम नहीं हो सका। कृपया फिर से कोशिश करें।",
      warningTitle: "चेतावनी: सार्वजनिक लिंक",
      warningBody: "इस लिंक वाला कोई भी व्यक्ति साइन इन किए बिना परिवार की निजी जानकारी देख सकता है। इसे तभी सार्वजनिक करें जब आप यह स्वीकार करते हों।",
      warningConfirm: "मैं समझता/समझती हूँ, इसे सार्वजनिक करें",
      cancel: "रहने दें",
      whatsappReady: "आपका निजी लिंक व्हाट्सऐप पर भेजने के लिए तैयार है।",
      whatsappOpen: "व्हाट्सऐप खोलें",
      whatsappUnavailable: "व्हाट्सऐप यहाँ खोला नहीं जा सका। ऊपर का लिंक कॉपी करें और किसी और तरीके से भेजें।",
    },
    shared: {
      heading: "साझा किया गया केस",
      loading: "साझा किया गया केस लोड हो रहा है…",
      signInTitle: "यह साझा किया गया केस देखने के लिए साइन इन करें।",
      signIn: "साइन इन करें",
      createAccount: "खाता बनाएँ",
      unavailable: "यह लिंक उपलब्ध नहीं है।",
      error: "साझा किया गया केस लोड नहीं हो सका।",
      retry: "फिर से कोशिश करें",
      banner: "ड्राफ़्ट, प्रमाणित नहीं। केवल जानकारी के लिए प्रारंभिक परिणाम; यह फ़तवा या कानूनी निर्णय नहीं है।",
      readOnly: "मालिक के सबसे हाल में सहेजे गए केस का केवल-पढ़ने वाला दृश्य। आप इसे यहाँ बदल या इसका नाम नहीं बदल सकते।",
      throttled: "बहुत अधिक अनुरोध। कृपया बाद में फिर से कोशिश करें।",
      privateBadge: "निजी",
      publicBadge: "सार्वजनिक",
    },
    nav: {
      cases: "मेरे सहेजे हुए केस",
      account: "खाता",
      label: "मुख्य नेविगेशन",
      home: "मवारीस",
      interview: "केस शुरू करें",
      login: "लॉग इन",
      signup: "साइन अप",
      language: "भाषा",
      discardAndSignOut: "हाँ, छोड़ें और साइन आउट करें",
    },
    interview: {
      heading: "विरासत का केस शुरू करें",
      noscript: "इस पेज के लिए JavaScript ज़रूरी है। कृपया इसे अपने ब्राउज़र में चालू करें और पेज फिर से लोड करें।",
      loading: "लोड हो रहा है…",
      start: "अभी शुरू करें",
      starting: "शुरू हो रहा है…",
      started: "आपका केस शुरू हो गया है।",
      resumed: "वापसी पर स्वागत है। आपका केस फिर से शुरू हो गया है।",
      deceasedHeading: "मृतक के बारे में",
      genderLegend: "मृतक का लिंग",
      genderMale: "पुरुष",
      genderFemale: "महिला",
      estateLabel: "बाँटी जाने वाली संपत्ति",
      estateHint: "वैकल्पिक; आप इसे बाद में भी जोड़ सकते हैं। कर्ज़, कफ़न-दफ़न के खर्च और वसीयतों के बाद बची रकम लिखें। साझा स्वामित्व वाली और नामित लाभार्थी वाली संपत्तियाँ संपत्ति का हिस्सा नहीं हो सकतीं।",
      currencyLabel: "संपत्ति की मुद्रा",
      currencyHint: "आप जो रकम लिखते हैं वह इसी मुद्रा में है। उसे कभी बदला नहीं जाता।",
      currencyAutomatic: "स्वचालित: {label}",
      deceasedSave: "सहेजें और आगे बढ़ें",
      deceasedCancel: "रहने दें",
      deceasedEdit: "मृतक की जानकारी बदलें",
      deceasedSummary: "मृतक",
      estateSummary: "बाँटी जाने वाली संपत्ति",
      estateNone: "अभी दर्ज नहीं की गई",
      heirsHeading: "वारिस",
      heirsEmpty: "अभी कोई वारिस नहीं है। जोड़ने के लिए कोई रिश्ता दबाएँ।",
      heirsListLabel: "जोड़े गए वारिस",
      treeHeading: "वंश-वृक्ष",
      treeDeceased: "मृतक",
      treeDiedBefore: {
        male: "पहले गुज़रे",
        female: "पहले गुज़रीं",
      },
      treeDiedLater: {
        male: "बाद में गुज़रे · अपनी संपत्ति",
        female: "बाद में गुज़रीं · अपनी संपत्ति",
      },
      treeNoShare: "इस केस में कोई हिस्सा नहीं",
      treeAddParent: "+ माता-पिता जोड़ें",
      treeAddSpouse: "+ जीवनसाथी जोड़ें",
      treeFit: "वृक्ष समाएँ",
      treeZoomIn: "बड़ा करें",
      treeZoomOut: "छोटा करें",
      treeZoomStatus: "ज़ूम {percent}",
      treeHint: "वृक्ष में घूमने के लिए खींचें। ज़ूम के लिए बटनों का इस्तेमाल करें।",
      heirRelationshipLabel: "मृतक से रिश्ता",
      heirRelationshipPlaceholder: "कोई रिश्ता चुनें",
      heirRelationshipBlocked: "{relationship} (अब तक के परिवार के साथ वारिस नहीं बनता)",
      heirMoreRelatives: "और रिश्तेदार",
      heirMoreRelativesLabel: "दूसरा रिश्ता",
      addRelativesHeading: "रिश्तेदार जोड़ें",
      addGroupSpouse: "जीवनसाथी",
      addGroupParents: "माता-पिता",
      addGroupChildren: "संतान",
      addGroupSiblings: "भाई-बहन",
      addRelative: "{relationship} जोड़ें",
      addRelativeHere: "यहाँ रिश्तेदार जोड़ें",
      addHereGroup: "{person} के लिए जोड़े जाने वाले रिश्तेदार",
      addHereNone: "यहाँ कोई रिश्तेदार नहीं जोड़ा जा सकता।",
      dropHere: "यहाँ छोड़ें",
      dropNotHere: "अनुमति नहीं है",
      notAllowedHere: "यहाँ अनुमति नहीं है: {reason}",
      positionNotAllowed: "{relationship} को इस व्यक्ति के पास नहीं जोड़ा जा सकता।",
      conflictNotice: "यह केस दूसरे टैब में बदला गया है। नवीनतम रूप दिखाया गया है, और आपका पिछला बदलाव सहेजा नहीं गया।",
      heirNameLabel: "नाम (वैकल्पिक)",
      heirEdit: "{heir} को बदलें",
      heirRemove: "{heir} को हटाएँ",
      heirRemoveConfirm: "{heir} को हटाएँ?",
      heirRemoveYes: "हाँ, हटाएँ",
      heirRemoveNo: "रखें",
      heirNumbered: "{heir} नंबर {n}",
      editClose: "बंद करें",
      statusLegend: "मृत्यु के समय की स्थिति",
      statusAlive: "मृत्यु के समय जीवित",
      statusDiedBefore: "मृतक से पहले या उसी समय गुज़र चुके",
      statusDiedLater: "मृतक के बाद, बँटवारे से पहले गुज़रे",
      laterDeathLimit: "एक केस में बाद की अधिकतम दो मृत्यु दर्ज हो सकती हैं।",
      openOwnEstate: "उनकी अपनी संपत्ति खोलें: {heir}",
      laterDeathAddedMale: "{heir} बाद में गुज़रे। उनके वारिस जोड़ने के लिए उनकी अपनी संपत्ति खोलें।",
      laterDeathAddedFemale: "{heir} बाद में गुज़रीं। उनके वारिस जोड़ने के लिए उनकी अपनी संपत्ति खोलें।",
      estateLevel: "संपत्ति का स्तर",
      removeImpactIntro: "इससे यह भी हट जाएगा:",
      removeImpactEstate: "{heir} की संपत्ति",
      heirEditHeading: "वारिस की जानकारी बदलें",
      heirAdded: "{heir} जोड़ा गया।",
      heirsAdded: "{count} × {relationship} जोड़े गए।",
      undoLastChange: "पिछला बदलाव पलटें",
      undoAction: "पलटें",
      undoDone: "पिछला बदलाव पलट दिया गया।",
      undoFailed: "वह बदलाव पलटा नहीं जा सका। फिर से कोशिश करें।",
      stepperFewer: "एक {relationship} कम",
      stepperMore: "एक {relationship} और",
      stepperCount: "जोड़े जाने वाले {relationship} की संख्या",
      heirUpdated: "{heir} की जानकारी बदल दी गई।",
      heirLinked: "{heir} को केस में पहले से मौजूद व्यक्ति से जोड़ा गया।",
      heirUnlinked: "{heir} अब एक नया व्यक्ति है।",
      linkSameAsLabel: "वही व्यक्ति जो…",
      linkNobody: "कोई और नहीं (एक नया व्यक्ति)",
      heirRemoved: "{heir} को हटा दिया गया।",
      heirGone: "वह वारिस अब मौजूद नहीं है। सूची ताज़ा कर दी गई है।",
      deathsNavLabel: "इस केस की मृत्युएँ",
      deathsFirst: "पहले मृतक",
      deathSecond: "दूसरी मृत्यु",
      deathThird: "तीसरी मृत्यु",
      deathLayerLabel: "{label} ({order})",
      deathMarked: "{heir} को गुज़र चुका दर्ज किया गया है; उनके वारिस जोड़ें।",
      deathUnmarked: "{heir} अब गुज़र चुके के रूप में दर्ज नहीं हैं; उनके वारिस हटा दिए गए।",
      heirsOfHeading: "{heir} के वारिस",
      heirAlsoDied: "यह भी गुज़रे: {heir}",
      heirOpenLayer: "उनके वारिस खोलें: {heir}",
      heirDidNotDie: "नहीं गुज़रे: {heir}",
      heirDidNotDieConfirm: "क्या {heir} नहीं गुज़रे? उनके वारिस भी हटा दिए जाएँगे।",
      heirDidNotDieYes: "हाँ, नहीं गुज़रे",
      heirRemoveConfirmDeceased: "{heir} को हटाएँ? उनकी मृत्यु और उनके वारिस भी हटा दिए जाएँगे।",
      relativesQuestion: "यह व्यक्ति बाद में गुज़रे मृतक से किस तरह जुड़ा है?",
      relativesMotherQuestion: "उनकी माता कौन हैं?",
      sharedFatherQuestion: "क्या पति सभी बच्चों का पिता है?",
      relativesNone: "इनमें से कोई नहीं",
      relativesYes: "हाँ",
      relativesNo: "नहीं",
      relativesSubmit: "आगे बढ़ें",
      deathOrderQuestion: "पहले कौन गुज़रा?",
      deathOrderSimultaneous: "एक ही समय में",
      deathOrderUnknown: "पता नहीं",
      deathOrderCancel: "रहने दें",
      previewOf: "{deceased} के {heir}",
      previewLayerPrompt: "हिस्से यहाँ देखने के लिए हर गुज़रे हुए व्यक्ति के वारिस जोड़ें।",
      formSaving: "सहेजा जा रहा है…",
      startOverConfirm: "फिर से शुरू करने पर इस केस में दर्ज मृतक और वारिस हट जाएँगे। क्या आप आगे बढ़ना चाहते हैं?",
      startOverYes: "हाँ, फिर से शुरू करें",
      startOverNo: "नहीं, मेरा केस रखें",
      relationships: relationshipTerms("hi"),
      fieldErrors: {
        anchor: {
          not_allowed: "उस रिश्तेदार को अब वहाँ नहीं जोड़ा जा सकता।",
          schema_unsupported: "यह केस अभी यह दर्ज नहीं कर सकता कि कोई रिश्तेदार किसका है।",
        },
        status: {
          invalid: "कोई मान्य स्थिति चुनें।",
          schema_unsupported: "यह केस अभी मृतक से पहले हुई मृत्यु दर्ज नहीं कर सकता।",
          first_estate_only: "मृतक से पहले की मृत्यु केवल पहली संपत्ति में तय की जा सकती है।",
          status_locked: "जब तक इस व्यक्ति को किसी से जोड़ा गया है या उसकी अपनी संपत्ति है, उसकी स्थिति नहीं बदली जा सकती।",
        },
        gender: {
          required: "मृतक का लिंग चुनें।",
          invalid: "पुरुष या महिला चुनें।",
          has_husband: "इस परिवार में पति दर्ज है, इसलिए मृतक पुरुष नहीं हो सकता। पति को हटाएँ, या महिला चुनें।",
          has_wife: "इस परिवार में पत्नी दर्ज है, इसलिए मृतक महिला नहीं हो सकती। पत्नी को हटाएँ, या पुरुष चुनें।",
          has_both_spouses: "पति और पत्नी दोनों दर्ज हैं, जो किसी भी लिंग से मेल नहीं खाता। उनमें से एक को हटाएँ, फिर सहेजें।",
        },
        estate: {
          invalid: "अंकों और अधिकतम एक दशमलव चिह्न वाली मान्य रकम लिखें। हज़ार के विभाजक न लगाएँ।",
          not_positive: "रकम शून्य से अधिक होनी चाहिए।",
          too_large: "रकम बहुत बड़ी है। दशमलव बिंदु से पहले अधिकतम 15 अंक रखें।",
          decimals: "दशमलव के बाद अधिकतम 2 अंक रखें।",
          currency_precision: "यह मुद्रा इतने दशमलव स्थानों की अनुमति नहीं देती। रकम बदलें या कोई दूसरी मुद्रा चुनें।",
        },
        currency: {
          invalid_currency: "सूची में से कोई मुद्रा चुनें।",
          offsets_precision: "सहेजे गए किसी उपहार या वसीयत में इस मुद्रा से अधिक दशमलव स्थान हैं। पहले उन रकमों को बदलें।",
        },
        relationship: {
          gender_locked: "इस व्यक्ति को किसी से जोड़ा गया है या गुज़र चुका दर्ज किया गया है, इसलिए उसका लिंग नहीं बदला जा सकता। उसी लिंग वाला रिश्ता चुनें।",
          lineage_locked: "इस व्यक्ति के ज़रिए कोई और रिश्तेदार दर्ज है, इसलिए यह रिश्ता नहीं चुना जा सकता। पहले उस रिश्तेदार को हटाएँ।",
          required: "कोई रिश्ता चुनें।",
          invalid: "सूची में से कोई रिश्ता चुनें।",
          second_father: "केवल एक पिता दर्ज किया जा सकता है। सहेजे गए पिता की जानकारी बदलें, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          second_mother: "केवल एक माता दर्ज की जा सकती है। सहेजी गई माता की जानकारी बदलें, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          second_husband: "केवल एक पति दर्ज किया जा सकता है। सहेजे गए पति की जानकारी बदलें, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          second_grandfather: "केवल एक दादा दर्ज किया जा सकता है। सहेजे गए दादा की जानकारी बदलें, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          second_paternal_grandmother: "केवल एक दादी दर्ज की जा सकती है। सहेजी गई दादी की जानकारी बदलें, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          second_maternal_grandmother: "केवल एक नानी दर्ज की जा सकती है। सहेजी गई नानी की जानकारी बदलें, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          second_maternal_grandfather: "केवल एक नाना दर्ज किया जा सकता है। सहेजे गए नाना की जानकारी बदलें, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          fifth_wife: "अधिकतम चार पत्नियाँ दर्ज की जा सकती हैं। सहेजी गई पत्नियों में से किसी की जानकारी बदलें या उसे हटाएँ, या इस रिश्तेदार के लिए कोई दूसरा रिश्ता चुनें।",
          husband_of_male: "मृतक पुरुष दर्ज है, और पुरुष का कोई पति नहीं होता। यदि आपका मतलब जीवनसाथी से था तो पत्नी चुनें, या मृतक का लिंग सुधारें।",
          wife_of_female: "मृतक महिला दर्ज है, और महिला की कोई पत्नी नहीं होती। यदि आपका मतलब जीवनसाथी से था तो पति चुनें, या मृतक का लिंग सुधारें।",
        },
        relatives: {
          required: "कृपया रिश्तों से जुड़े सवालों का जवाब दें।",
          invalid: "दिए गए जवाबों में से कोई एक चुनें।",
        },
        empty: {
          invalid: "वह अनुरोध पढ़ा नहीं जा सका।",
        },
        same_as: {
          gender_mismatch: "चुने गए व्यक्ति का लिंग अलग है। उसी लिंग वाला व्यक्ति चुनें, या रिश्ता सुधारें।",
          not_alive: "चुना गया व्यक्ति इस मृत्यु के समय जीवित नहीं था। ऐसा व्यक्ति चुनें जो तब जीवित था।",
          already_linked: "यह व्यक्ति पहले से इन वारिसों में शामिल है। मौजूदा प्रविष्टि बदलें, या कोई दूसरा व्यक्ति चुनें।",
          not_allowed: "इस रिश्तेदार को यहाँ किसी दूसरे व्यक्ति से नहीं जोड़ा जा सकता।",
        },
        death: {
          order_required: "इन मृत्युओं का क्रम चाहिए। चुनें कि पहले कौन गुज़रा।",
          simultaneous: "एक ही समय की मृत्युएँ समर्थित नहीं हैं। मृत्यु का क्रम जाँचें; केवल तभी आगे बढ़ें जब वह पता हो।",
          unknown: "अज्ञात मृत्यु-क्रम समर्थित नहीं है। आगे बढ़ने से पहले जाँचें कि पहले कौन गुज़रा।",
          order_conflict: "चुना गया मृत्यु-क्रम दर्ज वारिसों से मेल नहीं खाता। क्रम और हर गुज़रे हुए व्यक्ति के वारिस जाँचें।",
          limit: "इस केस में पहले से बाद की दो मृत्यु दर्ज हैं, जो समर्थित सीमा है। नई जोड़ने से पहले कोई दर्ज मृत्यु हटाएँ।",
          already_deceased: "यह व्यक्ति पहले से गुज़र चुका दर्ज है। इसके बजाय मौजूदा मृत्यु की प्रविष्टि बदलें।",
        },
        name: {
          invalid: "नाम में ऐसे अक्षर हैं जिनकी अनुमति नहीं है।",
          too_long: "नाम 100 अक्षरों से लंबा है।",
        },
        heirs: {
          limit: "आप 50 वारिसों की सीमा तक पहुँच चुके हैं।",
        },
        case: {
          deceased_required: "पहले मृतक की जानकारी दर्ज करें।",
        },
      },
      madhabLabel: "मसलक",
      madhabChange: "मसलक बदलें",
      madhabLegend: "इस केस के लिए मसलक चुनें",
      madhabDefaultNotice: "हंबली मसलक पहले से चुना हुआ है। यदि कोई दूसरा मसलक इस केस पर लागू होता है तो उसे चुनें।",
      madhabContinue: "आगे बढ़ें",
      madhabCancel: "मौजूदा चुनाव रखें",
      madhabSaving: "सहेजा जा रहा है…",
      madhabs: madhabTerms("hi"),
      existing: "आपका एक केस पहले से चल रहा है। क्या आप उसे जारी रखना चाहेंगे या फिर से शुरू करेंगे?",
      resume: "मेरा केस जारी रखें",
      startOver: "फिर से शुरू करें",
      expired: "आपके पिछले केस की अवधि समाप्त हो चुकी है। आप नया केस शुरू कर सकते हैं।",
      expiredTitle: "इस केस की अवधि समाप्त हो चुकी है",
      expiredLifetime: "\"मेरे केस\" में न सहेजे गए केस आखिरी बदलाव के 24 घंटे बाद तक रखे जाते हैं।",
      openFailed: "चुना गया केस खोला नहीं जा सका।",
      backToCases: "\"मेरे केस\" पर वापस जाएँ",
      throttled: "बहुत अधिक कोशिशें। कृपया बाद में फिर से कोशिश करें।",
      failed: "हम सेवा तक नहीं पहुँच सके। कृपया फिर से कोशिश करें।",
      currencyFit: "कुछ भी नहीं बदला गया। पहले संपत्ति की रकम या उपहार और वसीयत की रकमें सुधारें, फिर कोशिश करें।",
      retry: "फिर से कोशिश करें",
      recheck: "फिर से जाँचें",
      previewHeading: "हिस्सों का पूर्वावलोकन",
      previewPrompt: "हिस्से यहाँ देखने के लिए एक वारिस जोड़ें।",
      previewWaiting: "पूर्वावलोकन अपडेट हो रहा है…",
      previewReadyCount: "वारिस: {count}। हिस्से तैयार हैं।",
      previewStillWorking: "पूर्वावलोकन पर अभी काम चल रहा है…",
      offlineEditing: "आप ऑफ़लाइन हैं। बदलाव जारी रखने के लिए फिर से कनेक्ट करें।",
      previewSchool: "{school} मसलक के अनुसार गणना की गई। यह एक पूर्वावलोकन है, अंतिम फ़ैसला नहीं।",
      schoolsAgree: "चारों सुन्नी मसलकों में एक ही परिणाम",
      schoolsDiffer: "इस परिवार के लिए मसलकों के नतीजे अलग-अलग हैं",
      schoolsDifferBecause: "कारण:",
      chooseSchool: "आप किस मसलक को मानते हैं?",
      previewUpdated: "हिस्सों का पूर्वावलोकन अपडेट हो गया।",
      previewShare: "हिस्सा",
      previewAmount: "रकम",
      previewNoShare: "इस केस में कोई हिस्सा नहीं मिलता।",
      previewUnallocated: "किसी वारिस को न दिया गया शेष भाग",
      previewRounding: "पूर्णांकन समायोजन",
      previewUnavailable: "इस केस के लिए पूर्वावलोकन उपलब्ध नहीं है। आप वारिस जोड़ते रह सकते हैं।",
      previewReasons: refusalTerms("hi"),
      previewFailed: "पूर्वावलोकन लोड नहीं हो सका। आपके परिवार का ब्योरा सहेजा गया है, और आप आगे बढ़ सकते हैं।",
      previewThrottled: "अभी पूर्वावलोकन के बहुत अधिक अनुरोध हैं। अगली बार सहेजने पर पूर्वावलोकन फिर से कोशिश करेगा, और आप आगे बढ़ सकते हैं।",
      previewGone: "इस केस का कोई पूर्वावलोकन नहीं है क्योंकि यह दूसरे टैब में बदल गया।",
      previewExpired: "यह केस अब उपलब्ध नहीं है। आगे बढ़ने के लिए पेज फिर से लोड करें।",
      previewRetry: "पूर्वावलोकन फिर से लोड करें",
      previewResultsLink: "पूरे परिणाम देखें",
      unsavedNotice: "बदलाव अभी \"मेरे केस\" में सहेजे नहीं गए हैं",
      unsavedLink: "पूरे परिणाम",
      startOverUnsaved: "\"मेरे केस\" में न सहेजे गए बदलाव खो जाएँगे।",
      autosaveNeedsHeirs: "\"मेरे केस\" में सहेजने के लिए कम से कम एक वारिस जोड़ें।",
      autosaveUnavailable: "यह सहेजा हुआ केस अब उपलब्ध नहीं है, इसलिए बदलाव अपने आप नहीं सहेजे जाते।",
      contactHelp: "मदद चाहिए? सहायता से संपर्क करें",
      countryLawLink: "किसी देश के कानून के अनुसार गणना करें",
      countryLawHeading: "किसी देश का कानून चुनें",
      countryLawLoading: "देशों के कानून लोड हो रहे हैं…",
      countryLawNone: "अभी किसी देश का कानून उपलब्ध नहीं है।",
      countryLawLoadFailed: "देशों के कानून लोड नहीं हो सके।",
      countryLawBack: "चारों मसलकों पर वापस जाएँ",
      countryLawBeta: "बीटा",
      countryLawBetaNote: "बीटा: इस देश की प्रीसेट की अभी किसी योग्य विद्वान ने समीक्षा नहीं की है।",
      countryLawGone: "इस देश का कानून अब उपलब्ध नहीं है।",
      countryLawUncited: "इस देश का कानून इस परिवार के लिए ज़रूरी किसी नियम का हवाला नहीं दे सकता, इसलिए कोई हिस्सा नहीं दिखाया गया।",
      bequestPromptLabel: "किसी देश के कानून के तहत अनिवार्य वसीयत",
      bequestPromptNotNow: "अभी नहीं",
      bequestPromptDismissFailed: "हम वह चुनाव सहेज नहीं सके, इसलिए सुझाव बना रहेगा। फिर से कोशिश करें।",
      bequest: {
        beneficiaryNote: term("hi", "bequest.beneficiary_note"),
        beneficiaries: term("hi", "bequest.beneficiaries"),
        stepsHeading: term("hi", "bequest.steps_heading"),
        stepsToggle: term("hi", "bequest.steps_toggle"),
        source: term("hi", "bequest.source"),
      },
      countryFacts: {
        heading: "वे सवाल जिनके जवाब इस देश के कानून को चाहिए",
        estateHeading: "{name} की संपत्ति के लिए",
        legends: {
          sect: "क्या मृतक सुन्नी था?",
          pregnancy: "क्या कोई अजन्मा बच्चा है जो वारिस बन सकता है?",
          killing: "क्या किसी वारिस ने मृतक की हत्या की?",
          mixed_religion: "क्या मृतक और कोई वारिस अलग-अलग धर्मों को मानते हैं?",
          unknown_death_order: "क्या यह पता नहीं कि पहले कौन गुज़रा?",
        },
        yes: "हाँ",
        no: "नहीं",
        sect: {
          sunni: "सुन्नी",
          shia: "शिया",
          other_religion: "कोई दूसरा धर्म",
          unknown: "पता नहीं",
        },
        offsets: {
          heading: "पहले से दिए गए उपहार और वसीयतें",
          estateNote: "संपत्ति की रकम वह लिखें जो कर्ज़ और कफ़न-दफ़न के खर्च के बाद बची है। अनिवार्य वसीयत या यहाँ दर्ज स्वैच्छिक वसीयतें न घटाएँ, क्योंकि गणना उन्हें खुद अलग कर लेती है।",
          legendGift: "मृतक के जीवनकाल में {name} को दिया गया उपहार",
          legendBequest: "{name} के लिए स्वैच्छिक वसीयत",
          none: "कोई नहीं",
          amount: "कोई रकम",
          amountLabel: "रकम (SAR में)",
          amountLabelCurrency: "रकम ({currency} में)",
          save: "सहेजें",
          estateRequired: "उपहार या वसीयत शून्य से अधिक है, इसलिए गणना को संपत्ति की रकम चाहिए। उसे मृतक के ब्योरे में जोड़ें।",
          errors: {
            invalid: "1250 या 1250.50 जैसी संख्या लिखें।",
            decimals: "अधिकतम दो दशमलव स्थान रखें।",
            currency_precision: "इस रकम में चुनी गई मुद्रा से अधिक दशमलव स्थान हैं।",
            too_large: "यह रकम बहुत बड़ी है।",
            generic: "यह सहेजा नहीं जा सका। फिर से कोशिश करें।",
          },
        },
      },
      autosavePinChanged: "देश के कानून का नया संस्करण \"मेरे केस\" में रखने के लिए सहेजें।",
      countryRecalcNotice: "{country} के कानून का नया संस्करण मौजूद है ({newer})। यह केस {pinned} वाले संस्करण का इस्तेमाल करता है। फिर से गणना करें?",
      countryRecalculate: "फिर से गणना करें",
      countryPinnedLine: "देश का कानून: {country}, {date} का संस्करण",
      countrySharedNewer: "इस देश के कानून का नया संस्करण मौजूद है ({date})। केवल केस का मालिक फिर से गणना कर सकता है।",
    },
    results: {
      save: "सहेजें",
      shareAction: "साझा करें",
      whatsappAction: "व्हाट्सऐप",
      saving: "सहेजा जा रहा है",
      saved: "\"मेरे केस\" में सहेजा गया",
      saveError: "सहेजा नहीं जा सका। आपका परिवार यहीं है। फिर से कोशिश करें।",
      saveNeedsSchool: "सहेजने से पहले मसलक चुनें।",
      saveConflict: "यह केस कहीं और बदल गया है। आपका परिवार यहीं है।",
      saveRetry: "फिर से कोशिश करें",
      conflictOpenLatest: "नवीनतम संस्करण खोलें",
      conflictSaveAsNew: "नए केस के रूप में सहेजें",
      conflictBusy: "काम चल रहा है…",
      conflictOpenFailed: "नवीनतम संस्करण खोला नहीं जा सका। आपका परिवार यहीं है। फिर से कोशिश करें।",
      conflictCreateFailed: "नए केस के रूप में सहेजा नहीं जा सका। आपका परिवार यहीं है। फिर से कोशिश करें।",
      copyName: "{name} (प्रति)",
      nameTitle: "इस केस को नाम दें",
      nameLabel: "केस का नाम",
      nameCounter: "{count} / 100",
      nameTooLong: "नाम 100 अक्षरों से लंबा है।",
      nameInvalid: "यह नाम स्वीकार नहीं किया गया। इसे बदलें और फिर से कोशिश करें।",
      nameSubmit: "सहेजें",
      nameCancel: "रहने दें",
      authTitle: "आगे बढ़ने के लिए साइन इन करें या खाता बनाएँ",
      signIn: "साइन इन करें",
      createAccount: "खाता बनाएँ",
      close: "बंद करें",
      pdfDownload: "PDF डाउनलोड करें (ड्राफ़्ट)",
      pdfBusy: "ड्राफ़्ट बन रहा है…",
      pdfRetry: "डाउनलोड फिर से करें",
      pdfFailed: "ड्राफ़्ट डाउनलोड नहीं हो सका। फिर से कोशिश करें।",
      pdfUnavailable: "डाउनलोड करने से पहले इंटरव्यू पर लौटें और केस की जाँच करें।",
      pdfThrottled: "बहुत अधिक अनुरोध। प्रतीक्षा करें और फिर से कोशिश करें।",
      pdfTimeout: "डाउनलोड का समय समाप्त हो गया। फिर से कोशिश करें।",
      heading: "परिणाम",
      loading: "परिणाम लोड हो रहे हैं…",
      loadFailed: "केस लोड नहीं हो सका। कृपया फिर से कोशिश करें।",
      loadRetry: "फिर से कोशिश करें",
      emptyCase: "परिणाम दिखाने के लिए कोई केस नहीं है।",
      incompleteCase: "केस अधूरा है: परिणाम देखने के लिए इंटरव्यू में मसलक, मृतक और वारिस जोड़ें।",
      startInterview: "इंटरव्यू शुरू करें",
      backToInterview: "इंटरव्यू पर वापस जाएँ",
      school: "{school} मसलक के अनुसार गणना की गई।",
      sharesHeading: "हिस्से",
      share: "हिस्सा",
      percent: "प्रतिशत",
      kirat: "कीरात (24 में से)",
      amount: "रकम",
      noShare: "इस केस में कोई हिस्सा नहीं मिलता।",
      proofToggleFor: "{heir} का हिस्सा कैसे निकला",
      proofToggle: "यह हिस्सा कैसे निकला",
      proofRule: "नियम",
      proofCondition: "शर्त",
      proofBlockedBy: "इनके कारण वंचित",
      proofSchoolRule: "मसलक का नियम",
      proofOption: "विकल्प",
      proofFraction: "निर्धारित अंश",
      proofVerse: "आयत",
      proofSource: "स्रोत",
      stepsHeading: "गणना के चरण",
      schoolRulesHeading: "लागू किए गए मसलक के नियम",
      layeredNote: "क्रमिक मृत्युओं के लिए हिस्सों की व्याख्या अभी उपलब्ध नहीं है।",
      familyHeading: "परिवार",
      table: {
        caption: "विरासत तालिका",
        death: "मृत्यु {n}",
        deceasedShare: "मृतक के अंश",
        multiplier: "गुणक",
        jamia: "जामिआ",
        noShare: "कोई हिस्सा नहीं",
        unallocated: "अवितरित",
        tamathul: "तमासुल",
        tawafuq: "तवाफ़ुक़",
        tabayun: "तबायुन",
        name: "नाम",
        relation: "रिश्ता",
        prescribed: "निर्धारित हिस्सा",
        residuary: "असबा (शेषभोगी)",
        blocked: "वंचित",
        total: "कुल",
        percent: "प्रतिशत",
        kirat: "कीरात (24 में से)",
        amount: "रकम",
        noteFor: "{heir} का हिस्सा कैसे तय हुआ",
        noteTitle: "{heir} के हिस्से की व्याख्या",
        noteHint: "किसी वारिस पर माउस ले जाएँ, फ़ोकस करें या क्लिक करें, यह देखने के लिए कि उसका हिस्सा कैसे तय हुआ। बंद करने के लिए Escape दबाएँ।",
      },
      contactHelp: "मदद चाहिए? सहायता से संपर्क करें",
    },
    cta: "अभी केस शुरू करें",
    pageError: {
      title: "यह पेज ठीक से लोड नहीं हुआ",
      body: "आगे बढ़ने के लिए पेज फिर से लोड करें। आपके सहेजे हुए जवाब रखे गए हैं।",
      reload: "पेज फिर से लोड करें",
      interview: "इंटरव्यू पर वापस जाएँ",
    },
    footer: {
      label: "साइट की जानकारी",
      about: "परिचय",
      terms: "नियम और शर्तें",
      privacy: "गोपनीयता नीति",
      note: "मवारीस एक गणना-सहायक है, फ़तवा या कानूनी सलाह नहीं।",
      contact: "संपर्क",
      whatsapp: "व्हाट्सऐप",
      whatsappGreeting: "नमस्ते, मुझे मवारीस के बारे में मदद चाहिए।",
    },
    contact: {
      heading: "सहायता से संपर्क करें",
      topicLabel: "विषय",
      messageLab: "संदेश",
      messageHint: "अपना सवाल या समस्या बताएँ",
      emailLabel: "ईमेल पता",
      caseLinkLabel: "केस का लिंक (वैकल्पिक)",
      caseLinkHint: "यदि आपका सवाल किसी खास केस से जुड़ा है, तो उसका लिंक यहाँ चिपकाएँ",
      submit: "भेजें",
      submitting: "भेजा जा रहा है…",
      successSent: "अनुरोध मिल गया। टिकट #{number}, पुष्टि आपके ईमेल पर भेज दी गई है।",
      successPending: "अनुरोध मिल गया। टिकट #{number}। आपको जल्द ही पुष्टि का ईमेल मिलेगा।",
      whatsappLabel: "व्हाट्सऐप पर हमसे संपर्क करें",
      whatsappGreeting: "नमस्ते, मुझे मवारीस के बारे में मदद चाहिए।",
      retryAt: "बहुत अधिक अनुरोध। {time} के बाद फिर से कोशिश करें।",
      errorNetwork: "सर्वर तक पहुँच नहीं हो सकी। आपका संदेश नहीं भेजा गया।",
      errorRejected: "आपके अनुरोध पर कार्रवाई नहीं हो सकी। अपना ब्योरा जाँचें और फिर से कोशिश करें।",
      errorUnknown: "एक अप्रत्याशित त्रुटि हुई। कृपया फिर से कोशिश करें।",
      fieldRequired: "यह खाना भरना ज़रूरी है।",
      fieldInvalid: "यह मान स्वीकार नहीं किया जा सकता। इसे जाँचें और फिर से कोशिश करें।",
      topicInvalid: "सूची में से कोई विषय चुनें।",
      messageTooLong: "आपका संदेश बहुत लंबा है। उसे {limit} अक्षरों या उससे कम तक छोटा करें।",
      emailInvalid: "मान्य ईमेल पता लिखें, जैसे name@example.com।",
      caseLinkInvalid: "https:// से शुरू होने वाला पूरा लिंक लिखें।",
      caseLinkTooLong: "यह लिंक बहुत लंबा है।",
      loadError: "फ़ॉर्म लोड नहीं हो सका।",
      characterCount: "{count} / {limit}",
    },
  },
};
