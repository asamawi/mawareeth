import type { FactQuestion, MadhabId, PreviewReason, RelationshipId } from "../api/case.ts";

export { messages } from "./messages.generated.ts";
export { directionFrom, directionOf, isLocale, locales, type Locale } from "./locale.ts";

export type Messages = {
  auth: { change: string; old_password: string; noPassword: string; passwordRequirements: string; login: string; signup: string; reset: string; confirm: string; username: string; email: string; password: string; password2: string; new_password1: string; new_password2: string; pending: string; throttled: string; error: string; invalid: string; sent: string; complete: string; facebook: string; linkedin: string; socialError: string; logout: string };
  supportDeletion: { heading: string; explanation: string; confirm: string; working: string; deleted: string; invalid: string; contactLink: string; error: string; retry: string };
  account: { heading: string; save: string; saved: string; passwordLink: string; emailNote: string; contactLink: string };
  invites: { heading: string; email: string; send: string; sent: string; error: string; list: string; pending: string; accepted: string; expired: string; expires: string; revoke: string; received: string; owner: string; empty: string; open: string; accept: string };
  title: string;
  cases: { heading: string; empty: string; error: string; signIn: string; open: string; updated: string; heirs: string; draft: string; discardTitle: string; discardBody: string; discardYes: string; discardNo: string; sortLabel: string; sortRecent: string; sortName: string; rename: string; renameSave: string; renameCancel: string; renameSaving: string; renameFailed: string; renameConflict: string; retry: string; loading: string; untitled: string; newCase: string; newCaseFailed: string; discardConfirmNew: string; delete: string; deleteTitle: string; deleteBody: string; deleteConfirm: string; deleteCancel: string; deleting: string; deleted: string; deleteFailed: string };
  share: { heading: string; preparing: string; created: string; urlLabel: string; copy: string; copied: string; copyFailed: string; createError: string; listHeading: string; none: string; privateBadge: string; publicBadge: string; expires: string; expired: string; makePublic: string; makePrivate: string; revoke: string; actionError: string; warningTitle: string; warningBody: string; warningConfirm: string; cancel: string; whatsappReady: string; whatsappOpen: string; whatsappUnavailable: string };
  prefill: { heading: string; intro: string; open: string; loading: string; opening: string; replaceBody: string; replaceYes: string; expiredBody: string; error: string; };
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
    /** The questions a Country's law needs answered; shown with the refusal. `{name}` is a person's name, in the estate heading and in the `child_` legends; `{date}` is the day the law took effect, in `died_before_law`; `{share}` is the fraction of the estate compared with, in `child_already_inherited` (its wording awaits native review in every language). */
    countryFacts: {
      heading: string;
      estateHeading: string;
      legends: Record<FactQuestion, string>;
      /** A Country's own wording of a question, by preset id; every other question keeps its `legends` text. */
      countryLegends: Record<string, Partial<Record<FactQuestion, string>>>;
      yes: string;
      no: string;
      sect: { sunni: string; shia: string; other_religion: string; unknown: string };
      religion: { sunni: string; shia: string; not_muslim: string; unknown: string };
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
    requestApiKey: string;
    apiPageLink: string;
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
  footer: { label: string; api: string; about: string; terms: string; privacy: string; note: string; contact: string; whatsapp: string; whatsappGreeting: string };
  cta: string;
  pageError: { title: string; body: string; reload: string; interview: string };
};
