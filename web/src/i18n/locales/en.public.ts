import type { PublicPageText } from "../public-pages.ts";

export const publicText: PublicPageText = {
  landing: {
    "metaTitle": "Mawareeth: Islamic inheritance calculator for the four Sunni schools",
    "metaDescription": "Calculate Islamic inheritance shares step by step under the Hanafi, Maliki, Shafi'i and Hanbali schools. Handles successive deaths, shows the proof and cites the rules. No account needed.",
    "eyebrow": "Islamic inheritance calculator",
    "heading": "Calculate each heir's share, and see exactly why",
    "lede": "Mawareeth divides an estate under the Hanafi, Maliki, Shafi'i or Hanbali school and shows every step with the rule it relies on.",
    "cta": "Start a case now",
    "secondary": "See how it works",
    "note": "No account needed. Create one only to save and share your cases.",
    "howHeading": "How it works",
    "steps": [
      {
        "title": "Describe the family",
        "body": "Enter the deceased, the estate and the surviving relatives."
      },
      {
        "title": "Compare the schools",
        "body": "Mawareeth works out the case under the four Sunni schools. If they agree you get one result; if they differ, it shows how and asks you to choose."
      },
      {
        "title": "Read the proof",
        "body": "Get each heir's share with the steps and citations behind it, and download a draft PDF report."
      }
    ],
    "coverageHeading": "What Mawareeth covers",
    "coverage": [
      {
        "title": "Four Sunni schools",
        "body": "Hanafi, Maliki, Shafi'i and Hanbali."
      },
      {
        "title": "Successive deaths",
        "body": "Record an heir who died before the estate was divided, and their share passes to their own heirs."
      },
      {
        "title": "Step-by-step proof",
        "body": "Every share comes with the steps that produced it and the rule cited at each step."
      },
      {
        "title": "Draft PDF report",
        "body": "Download a draft report of the case and its results."
      },
      {
        "title": "Save and share",
        "body": "With an account, save your cases and share them by link, email invitation or WhatsApp."
      }
    ],
    "disclaimerHeading": "Not a fatwa, not legal advice",
    "disclaimer": "Mawareeth is a calculation aid. Its results are not a fatwa and not legal advice. Before dividing an estate, have a qualified scholar or a lawyer review the result. Where the schools disagree or the engine cannot decide, it says so and shows no shares.",
    "finalHeading": "Ready to calculate?",
    "finalBody": "It takes a few minutes and needs no account."
  },
  about: {
    "metaTitle": "About Mawareeth",
    "metaDescription": "Mawareeth is a free, open-source, non-profit Islamic inheritance calculator, online since 2008. Learn what it does, what it does not do and how to contribute.",
    "history": [
      "Mawareeth.com was first launched in 2008, when there was a clear and strong need for inheritance distribution software that produces calculation reports in line with inheritance law and court requirements.",
      "Mawareeth.com was started to make inheritance learning easier and help people do their own calculations, saving them time and money.",
      "Today Mawareeth guides you through a case step by step, compares the four Sunni schools and explains every share."
    ],
    "todayHeading": "What Mawareeth does today",
    "todayItems": [
      "Guides you through the case in any of the site's languages, with no account needed.",
      "Compares the Hanafi, Maliki, Shafi'i and Hanbali schools: one result when they agree, a choice when they differ.",
      "Handles successive deaths.",
      "Shows each step of the calculation with its citations and the scholars' inheritance table.",
      "Produces a draft PDF report; the estate amount is optional.",
      "Lets you save cases to an account and share them by link, email or WhatsApp."
    ],
    "limitsHeading": "What it does not do",
    "limitsBody": "Mawareeth does not issue fatwas or legal advice. When the schools disagree, it shows how and asks you to choose; when a family is outside what the engine can decide, it says so instead of guessing.",
    "heading": "About Us",
    "promiseHeading": "Our promise",
    "promiseBody": "We promise to provide the best calculations results with accuracy, clarity and simplicity that is not matched elsewhere. Our goal is to provide to our community the best service they deserve paying attention and responding to their needs.",
    "contributeHeading": "Contribution",
    "contributeBody": "We are open to any contribution you are willing to make. This project is open source and non-profit. To contribute to source code please visit",
    "githubLabel": "GitHub Repository."
  },
  faq: {
    "heading": "Frequently asked questions",
    "items": [
      {
        "q": "What is Mawareeth?",
        "a": "Mawareeth is a free web tool that calculates Islamic inheritance shares under the Hanafi, Maliki, Shafi'i and Hanbali schools and shows every step of the calculation."
      },
      {
        "q": "Which schools of law does it support?",
        "a": "The four Sunni schools: Hanafi, Maliki, Shafi'i and Hanbali. When they give the same result for a family you see one result; when they differ, you choose the school and the shares follow its rules."
      },
      {
        "q": "Do I need an account?",
        "a": "No. You can enter a case, read the results and download a draft PDF report without an account. An account is only needed to save cases and share them."
      },
      {
        "q": "Does it handle successive deaths?",
        "a": "Yes. If an heir dies before the estate is divided, record the death and add their heirs: their share is calculated and passes to their heirs."
      },
      {
        "q": "How can I check that the result is right?",
        "a": "Every share comes with a step-by-step proof and the rules it cites, so you can review it yourself or take it to a qualified scholar."
      },
      {
        "q": "Is the result a fatwa or legal advice?",
        "a": "No. Mawareeth is a calculation aid, not a fatwa and not legal advice. For a binding ruling, consult a qualified scholar, a court or a lawyer."
      },
      {
        "q": "Can I save or share a case?",
        "a": "Yes, with an account. Your cases are kept under \"My saved cases\" and you can share them by link, email invitation or WhatsApp."
      }
    ]
  },
  api: {
    metaTitle: "API and MCP: Mawareeth",
    metaDescription: "How to use the Mawareeth API and MCP server: setup by URL, example requests, the free limit, the terms and how to ask for an API key.",
    heading: "API and MCP",
    intro: "Programs and AI assistants can calculate inheritance shares with the same engine as this site. No account is needed.",
    openapiHeading: "OpenAPI document",
    openapiBody: "The OpenAPI document describes every endpoint, field and code. Opening it counts as one request.",
    openapiLink: "Open the OpenAPI document",
    mcpHeading: "Connect an assistant with MCP",
    mcpBody: "Add this address as a remote MCP server in your assistant or client. No sign-in is needed.",
    mcpUrlLabel: "MCP server address",
    mcpProtocol: "Transport: Streamable HTTP. Protocol revisions: {revisions}.",
    mcpToolsIntro: "The server offers three tools:",
    toolCalculate: "calculates the shares of a family",
    toolRelationships: "lists the relationship codes",
    toolBases: "lists the Schools and country laws to calculate under",
    mcpKeyBody: "An API key is optional. To use one, send this header:",
    keyHeaderLabel: "API key header",
    examplesHeading: "Example requests",
    exampleCalculate: "Calculate a family",
    exampleRelationships: "List the relationship codes",
    exampleMcp: "List the MCP tools",
    limitHeading: "Free limit",
    limitValue: "{limit} requests an hour for each IP address, shared by the API and the MCP server.",
    limitUnknown: "The number could not be loaded.",
    termsHeading: "Terms of use",
    terms: ["Use is free within the free limit, commercial use included.", "Above the limit, you need a paid API key.", "Your client must show the disclaimer of every result and name Mawareeth as the source.", "Prices are given on request and are not shown here."],
    keyHeading: "API keys",
    keyBody: "A key has its own hourly quota, shared by the API and the MCP server. Send it as {header}. A revoked key is refused with error {status}.",
    keyHow: "To ask for a key, open a Ticket on the Contact page with the topic “API access”.",
    copy: "Copy",
    copyName: "Copy: {name}",
    copied: "Copied.",
    copyFailed: "Could not copy. Select the text and copy it yourself.",
  },
  terms: {
    "title": "Terms and Conditions",
    "metaDescription": "The terms for using Mawareeth: a free calculation aid for the four Sunni Schools, with open-source code under AGPL-3.0.",
    "blocks": [
    {
      "kind": "p",
      "parts": [
        "These terms describe how Mawareeth may be used. They are a draft that the owner has not yet reviewed. By using the site you accept them. If you do not accept them, please do not use it."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "What Mawareeth is"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "Mawareeth is a calculation aid for Islamic inheritance under the four Sunni Schools. It is not a fatwa and it is not legal advice. Please confirm any result with a qualified scholar or a court before you rely on it."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Use is free"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "Using Mawareeth costs nothing."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Licence"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "The source code of Mawareeth is licensed under the AGPL-3.0. You can read it at ",
        {
          "href": "https://github.com/asamawi/mawareeth",
          "text": "https://github.com/asamawi/mawareeth"
        },
        ". You may use, study, modify and redistribute it under the terms of the AGPL."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "No warranty"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "Mawareeth is provided as it is, without any warranty. Results can be wrong, for example because of a mistake in the data you entered or a mistake in the software. We are not liable for loss that comes from relying on a result."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Accounts"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "You do not need an account to start a Case. If you create one, keep your password safe. Only enter family information that you are entitled to share."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Acceptable use"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "Please do not abuse the service or overload it, for example with automated or excessive requests, and do not try to get into other people's data."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Translations and Beta status"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "The texts in the site's different languages may differ from one another. Mawareeth is a calculation aid and its law and translations are still in Beta."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Changes to these terms"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "We may change these terms. The current version is always the one on this page."
      ]
    }
  ]
  },
  privacy: {
    "title": "Privacy Policy",
    "metaDescription": "What Mawareeth stores about Cases, accounts, support Tickets and use of the API, how long it keeps it, and who processes it.",
    "blocks": [
    {
      "kind": "p",
      "parts": [
        "This page describes what Mawareeth does with information today. It is a draft that the owner has not yet reviewed."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Cases you start without an account"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "A Case you start without an account is kept in your server session, not in an account. It expires 24 hours after the last change."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Accounts and sign-in"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "You can create an account with an email address and a password, or sign in with Facebook or LinkedIn. We keep the details needed to run your account."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Saved Cases and family information"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "A Saved Case contains the family details that you enter, including information about the Deceased and the Heirs. Please enter only what you are entitled to share. My cases lets you open, rename, share and delete a Saved Case. Deleting cannot be undone, and its share links and invitations stop working at once."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Sharing"
      ]
    },
    {
      "kind": "ul",
      "items": [
        [
          "A share link expires after 30 days and you can revoke it before then."
        ],
        [
          "An email invitation is sent through Brevo, our email provider, and expires after 30 days."
        ],
        [
          "WhatsApp: Mawareeth opens WhatsApp on your device with a message that contains the draft notice and your private link. You choose whether to send it. Mawareeth does not send it for you."
        ]
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Cookies"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "Mawareeth uses only the functional cookies that keep your session, protect forms and remember the language you choose (a session cookie, a CSRF cookie and a language cookie kept for one year). It sets no advertising cookies."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Measurement and hosting"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "Cloudflare serves this site. It also runs Cloudflare Web Analytics, a cookie-free beacon at the edge that collects aggregate page-view data such as the page address, the referrer, the browser and the country, without personal identifiers. Mawareeth does not use Google Analytics and has no advertising partners."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Support Tickets"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "When you write to us through the Contact page, we keep your message, your email address and our replies in a Ticket. Ticket emails go through Brevo, our email provider. We delete a closed Ticket 12 months after it is closed. You can ask for it to be deleted sooner, through the Contact page or by replying to a Ticket email. We do this within 30 days, once the request is confirmed from the Ticket's email address."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "The API and AI assistants"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "A program or an AI assistant can send a family to Mawareeth to calculate its shares. Names in the request are used only to label that answer and are not stored. If you use an AI assistant, its provider handles your conversation under its own policy."
      ]
    },
    {
      "kind": "ul",
      "items": [
        [
          "Prefilled links: an answer normally comes with a private link that opens the same family in the Interview. For this link we store the family details, amounts and calculation settings of the request, without names. The link works once and expires after 7 days. We delete these details when the link is used or, if it is not used, in the daily cleanup after it expires."
        ],
        [
          "Hourly limit: to count requests, we keep a coded form of the IP address or of the API key for a short time. A daily cleanup deletes it."
        ],
        [
          "API keys: for each key we store the holder's name and contact, the quota and the number of calculations per month. We keep the monthly numbers for 24 months. The key itself is stored only in a coded form. The holder can ask us to erase the name and contact, by writing from that contact or from the Ticket's email address. We do this within 30 days, and the key stops working. The key's record and its monthly numbers stay, without the name and contact."
        ]
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Backups"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "Information we have deleted can remain in our encrypted backups for up to about 6 months."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Rights of the families whose information is entered"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "People whose family information appears in a Case, including information about the Deceased, can ask what is held about them and ask for it to be corrected or deleted. A dedicated way to send such a request has not been set yet. It will be published on this page. Until then, you can write to us through the Contact page."
      ]
    },
    {
      "kind": "h2",
      "parts": [
        "Changes to this policy"
      ]
    },
    {
      "kind": "p",
      "parts": [
        "We may change this policy. The current version is always the one on this page."
      ]
    }
  ]
  },
};
