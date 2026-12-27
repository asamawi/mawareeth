import type { Locale } from "./messages.ts";

/** A run of legal text: plain, or a link whose text is the link label. */
export type LegalPart = string | { href: string; text: string };

export type LegalBlock =
  | { kind: "h2" | "h3" | "p"; parts: LegalPart[] }
  | { kind: "ul"; items: LegalPart[][] };

/**
 * The text of the public pages. Server components only: it is kept out of messages.ts so
 * the client chunks of the private pages do not carry it.
 */
export type PublicPageText = {
  landing: {
    metaTitle: string; metaDescription: string; eyebrow: string; heading: string; lede: string; cta: string; secondary: string; note: string;
    howHeading: string; steps: { title: string; body: string }[];
    coverageHeading: string; coverage: { title: string; body: string }[];
    disclaimerHeading: string; disclaimer: string; finalHeading: string; finalBody: string;
  };
  about: {
    metaTitle: string; metaDescription: string; heading: string; history: string[];
    todayHeading: string; todayItems: string[]; limitsHeading: string; limitsBody: string;
    promiseHeading: string; promiseBody: string; contributeHeading: string; contributeBody: string; githubLabel: string;
  };
  faq: { heading: string; items: { q: string; a: string }[] };
  terms: { title: string; metaDescription: string; blocks: LegalBlock[] };
  privacy: { title: string; metaDescription: string; blocks: LegalBlock[] };
  /** The page that explains the public API and MCP server, `/{locale}/api/`. */
  api: {
    metaTitle: string; metaDescription: string; heading: string; intro: string;
    openapiHeading: string; openapiBody: string; openapiLink: string;
    mcpHeading: string; mcpBody: string; mcpUrlLabel: string; mcpProtocol: string; mcpToolsIntro: string;
    toolCalculate: string; toolRelationships: string; toolBases: string; mcpKeyBody: string; keyHeaderLabel: string;
    examplesHeading: string; exampleCalculate: string; exampleRelationships: string; exampleMcp: string;
    limitHeading: string; limitValue: string; limitUnknown: string;
    termsHeading: string; terms: string[];
    keyHeading: string; keyBody: string; keyHow: string;
    copy: string; copyName: string; copied: string; copyFailed: string;
  };
};

export const publicText: Record<Locale, PublicPageText> = {
  ar: {
    landing: {
      "metaTitle": "مواريث: حاسبة المواريث الإسلامية للمذاهب السنية الأربعة",
      "metaDescription": "احسب أنصبة الورثة خطوة بخطوة وفق المذاهب الحنفي والمالكي والشافعي والحنبلي. تدعم الوفيات المتتالية وتعرض البرهان مع ذكر القواعد المعتمدة. لا حاجة إلى حساب.",
      "eyebrow": "حاسبة المواريث الإسلامية",
      "heading": "احسب نصيب كل وارث، وتعرّف على سببه بالتفصيل",
      "lede": "تقسّم مواريث التركة وفق المذهب الحنفي أو المالكي أو الشافعي أو الحنبلي، وتعرض كل خطوة مع القاعدة التي اعتمدت عليها.",
      "cta": "ابدأ حالة الآن",
      "secondary": "اطّلع على طريقة العمل",
      "note": "لا حاجة إلى حساب. أنشئ حسابًا فقط إذا أردت حفظ حالاتك ومشاركتها.",
      "howHeading": "طريقة العمل",
      "steps": [
        {
          "title": "صِف الأسرة",
          "body": "أدخل بيانات المتوفى والتركة والأقارب الأحياء."
        },
        {
          "title": "قارن المذاهب",
          "body": "تحسب مواريث الحالة وفق المذاهب السنية الأربعة؛ فإن اتفقت ظهرت نتيجة واحدة، وإن اختلفت بيّنت مواضع الخلاف وطلبت منك اختيار المذهب."
        },
        {
          "title": "اقرأ البرهان",
          "body": "احصل على نصيب كل وارث مع الخطوات والمراجع التي استند إليها، ونزّل تقريرًا بصيغة PDF (مسودة)."
        }
      ],
      "coverageHeading": "ما الذي تغطيه مواريث",
      "coverage": [
        {
          "title": "المذاهب السنية الأربعة",
          "body": "الحنفي والمالكي والشافعي والحنبلي."
        },
        {
          "title": "الوفيات المتتالية",
          "body": "سجّل وارثًا توفي قبل قسمة التركة لتنتقل حصته إلى ورثته."
        },
        {
          "title": "برهان خطوة بخطوة",
          "body": "يأتي كل نصيب مع الخطوات التي أدت إليه وذكر القاعدة المعتمدة في كل خطوة."
        },
        {
          "title": "تقرير PDF (مسودة)",
          "body": "نزّل مسودة تقرير عن الحالة ونتائجها."
        },
        {
          "title": "الحفظ والمشاركة",
          "body": "بعد إنشاء حساب يمكنك حفظ حالاتك ومشاركتها برابط أو بدعوة عبر البريد الإلكتروني أو عبر واتساب."
        }
      ],
      "disclaimerHeading": "ليست فتوى ولا استشارة قانونية",
      "disclaimer": "مواريث أداة مساعدة على الحساب، ونتائجها ليست فتوى ولا استشارة قانونية. اعرض النتيجة على عالم مؤهل أو محامٍ قبل قسمة التركة. وإذا اختلفت المذاهب أو تعذّر على المحرك الحسم، فإنه يذكر ذلك ولا يعرض أنصبة.",
      "finalHeading": "هل أنت مستعد للحساب؟",
      "finalBody": "تستغرق الحاسبة دقائق قليلة ولا تحتاج إلى حساب."
    },
    about: {
      "metaTitle": "عن مواريث",
      "metaDescription": "مواريث حاسبة مواريث إسلامية مجانية ومفتوحة المصدر وغير ربحية، تعمل عبر الإنترنت منذ عام 2008. تعرّف على ما تقدمه وما لا تقدمه وكيف تساهم.",
      "history": [
        "تم إطلاق موقع المواريث لأول مرة في عام 2008 حيث كانت هناك حاجة واضحة لبرامج تقسيم المواريث و التركات التي تنتج تقارير حسابية وفقًا لقوانين الميراث المعمول بها في المحاكم الشرعية.",
        "أنشئ موقع المواريث لتسهيل تعلم المواريث ومساعدة الناس بتقسيم التركات بأنفسهم توفيرا للوقت والمال.",
        "ويقدّم موقع المواريث اليوم مقابلة موجّهة خطوة بخطوة، ويقارن بين المذاهب السنية الأربعة، ويشرح كل نصيب."
      ],
      "todayHeading": "ما تقدمه مواريث اليوم",
      "todayItems": [
        "ترشدك خطوة بخطوة بالعربية أو الإنجليزية أو الفرنسية، دون حاجة إلى حساب.",
        "تقارن بين المذاهب الحنفي والمالكي والشافعي والحنبلي: نتيجة واحدة عند اتفاقها، واختيار المذهب عند اختلافها.",
        "تدعم الوفيات المتتالية.",
        "تعرض كل خطوة من خطوات الحساب مع مراجعها وجدول المسألة.",
        "تُنتج تقريرًا بصيغة PDF (مسودة)، ومبلغ التركة اختياري.",
        "تتيح لك حفظ الحالات في حساب ومشاركتها برابط أو بالبريد الإلكتروني أو عبر واتساب."
      ],
      "limitsHeading": "ما لا تقدمه مواريث",
      "limitsBody": "لا تُصدر مواريث فتاوى ولا استشارات قانونية. وإذا اختلفت المذاهب بيّنت مواضع الخلاف وطلبت منك الاختيار، وإذا كانت الأسرة خارج ما يستطيع المحرك الحسم فيه ذكرت ذلك ولم تخمّن.",
      "heading": "من نحن",
      "promiseHeading": "مهمتنا",
      "promiseBody": "نعدكم بتقديم أفضل النتائج لتقسيم التركات بدقة ووضوح وبساطة لا مثيل لها في أي مكان آخر. هدفنا هو أن نقدم للمجتمع أفضل خدمة يستحقها مع الاهتمام باحتياجاته و التجاوب معها.",
      "contributeHeading": "المساهمة",
      "contributeBody": "نحن منفتحون على أي مساهمة ترغب في تقديمها. هذا المشروع مفتوح المصدر وغير ربحي. للمساهمة في البرمجة يرجى زيارة",
      "githubLabel": "مستودع جيثب."
    },
    faq: {
      "heading": "الأسئلة الشائعة",
      "items": [
        {
          "q": "ما هو موقع مواريث؟",
          "a": "مواريث أداة مجانية على الويب تحسب أنصبة الإرث وفق المذاهب الحنفي والمالكي والشافعي والحنبلي، وتعرض كل خطوة من خطوات الحساب."
        },
        {
          "q": "ما المذاهب المدعومة؟",
          "a": "المذاهب السنية الأربعة: الحنفي والمالكي والشافعي والحنبلي. إذا اتفقت على نتيجة الأسرة ظهرت نتيجة واحدة، وإذا اختلفت تختار المذهب فتُحسب الأنصبة بقواعده."
        },
        {
          "q": "هل أحتاج إلى حساب؟",
          "a": "لا. يمكنك إدخال الحالة وعرض النتائج وتنزيل مسودة تقرير PDF دون حساب. الحساب لازم فقط لحفظ الحالات ومشاركتها."
        },
        {
          "q": "هل تدعم الوفيات المتتالية؟",
          "a": "نعم. إذا توفي أحد الورثة قبل قسمة التركة فسجّل وفاته وأضف ورثته، فتُحسب حصته وتنتقل إلى ورثته."
        },
        {
          "q": "كيف أتحقق من صحة النتيجة؟",
          "a": "يأتي كل نصيب مع برهان خطوة بخطوة والقواعد التي استند إليها، فيمكنك مراجعته بنفسك أو عرضه على عالم مؤهل."
        },
        {
          "q": "هل النتيجة فتوى أو استشارة قانونية؟",
          "a": "لا. مواريث أداة مساعدة على الحساب وليست فتوى ولا استشارة قانونية. وللحصول على حكم مُلزِم راجع عالمًا مؤهلًا أو محكمة أو محاميًا."
        },
        {
          "q": "هل أستطيع حفظ الحالة أو مشاركتها؟",
          "a": "نعم، بعد إنشاء حساب. تُحفظ حالاتك في «حالاتي المحفوظة» ويمكنك مشاركتها برابط أو بدعوة عبر البريد الإلكتروني أو عبر واتساب."
        }
      ]
    },
    api: {
      metaTitle: "واجهة البرمجة وMCP: مواريث",
      metaDescription: "كيفية استخدام واجهة برمجة مواريث وخادم MCP: الإعداد بالرابط، وأمثلة الطلبات، والحد المجاني، والشروط، وطلب مفتاح API.",
      heading: "واجهة البرمجة وMCP",
      intro: "يمكن للبرامج والمساعدات الذكية حساب أنصبة الميراث بالمحرك نفسه الذي يستخدمه هذا الموقع، دون حاجة إلى حساب.",
      openapiHeading: "مستند OpenAPI",
      openapiBody: "يصف مستند OpenAPI كل نقطة وصول وكل حقل ورمز. ويُحتسب فتحه طلبًا واحدًا.",
      openapiLink: "افتح مستند OpenAPI",
      mcpHeading: "ربط مساعد عبر MCP",
      mcpBody: "أضف هذا العنوان خادم MCP بعيدًا في مساعدك أو برنامجك. لا يلزم تسجيل الدخول.",
      mcpUrlLabel: "عنوان خادم MCP",
      mcpProtocol: "النقل: Streamable HTTP. إصدار البروتوكول {revision} فقط.",
      mcpToolsIntro: "يوفر الخادم ثلاث أدوات:",
      toolCalculate: "تحسب أنصبة أسرة",
      toolRelationships: "تسرد رموز القرابة",
      toolBases: "تسرد المذاهب وقوانين الدول التي يمكن الحساب وفقها",
      mcpKeyBody: "مفتاح API اختياري. لاستخدامه أرسل هذه الترويسة:",
      keyHeaderLabel: "ترويسة مفتاح API",
      examplesHeading: "أمثلة الطلبات",
      exampleCalculate: "حساب أسرة",
      exampleRelationships: "سرد رموز القرابة",
      exampleMcp: "سرد أدوات MCP",
      limitHeading: "الحد المجاني",
      limitValue: "الحد: {limit} من الطلبات في الساعة لكل عنوان IP، وتشترك فيه واجهة البرمجة وخادم MCP.",
      limitUnknown: "تعذر تحميل العدد.",
      termsHeading: "شروط الاستخدام",
      terms: ["الاستخدام مجاني ضمن الحد المجاني، ويشمل ذلك الاستخدام التجاري.", "ما زاد على الحد يتطلب مفتاح API مدفوعًا.", "يجب أن يعرض برنامجك إخلاء المسؤولية المرفق بكل نتيجة وأن يذكر مواريث مصدرًا.", "تُقدَّم الأسعار عند الطلب ولا تُعرض هنا."],
      keyHeading: "مفاتيح API",
      keyBody: "لكل مفتاح حصة خاصة به في الساعة، تشترك فيها واجهة البرمجة وخادم MCP. أرسله بالصيغة {header}. ويُرفض المفتاح الملغى بالخطأ {status}.",
      keyHow: "لطلب مفتاح، افتح تذكرة من صفحة التواصل بموضوع «الوصول إلى واجهة البرمجة (API)».",
      copy: "نسخ",
      copyName: "نسخ: {name}",
      copied: "تم النسخ.",
      copyFailed: "تعذر النسخ. حدد النص وانسخه يدويًا.",
    },
    terms: {
      "title": "الشروط والأحكام",
      "metaDescription": "شروط استخدام مواريث: أداة مجانية للمساعدة في الحساب وفق المذاهب السنية الأربعة، وشيفرتها المصدرية مفتوحة برخصة AGPL-3.0.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "تبيّن هذه الشروط كيف يمكن استخدام مواريث. وهي مسودة لم يراجعها المالك بعد. باستخدامك الموقع فإنك توافق عليها، وإن لم توافق فنرجو ألا تستخدمه."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "ما هو مواريث"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "مواريث أداة تساعد في حساب المواريث الإسلامية وفق المذاهب السنية الأربعة. وهي ليست فتوى وليست استشارة قانونية. نرجو أن تتأكد من أي نتيجة لدى عالم مؤهَّل أو لدى المحكمة قبل أن تعتمد عليها."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الاستخدام مجاني"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "استخدام مواريث لا يكلّف شيئًا."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الرخصة"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "الشيفرة المصدرية لمواريث مرخّصة برخصة AGPL-3.0. يمكنك الاطلاع عليها في ",
          {
            "href": "https://github.com/asamawi/mawareeth",
            "text": "https://github.com/asamawi/mawareeth"
          },
          ". ويجوز لك استخدامها ودراستها وتعديلها وإعادة توزيعها وفق شروط رخصة AGPL."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "لا ضمان"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "يُقدَّم مواريث كما هو ودون أي ضمان. وقد تكون النتائج خاطئة، مثلًا بسبب خطأ في البيانات التي أدخلتها أو خطأ في البرنامج. ولا نتحمل مسؤولية أي ضرر ينتج عن الاعتماد على نتيجة."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الحسابات"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "لا تحتاج إلى حساب لتبدأ حالة. وإذا أنشأت حسابًا فاحرص على سرية كلمة المرور. وأدخل فقط بيانات الأسرة التي يحق لك مشاركتها."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الاستخدام المقبول"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "نرجو ألا تسيء استخدام الخدمة أو ترهقها، مثل إرسال طلبات آلية أو مفرطة، وألا تحاول الوصول إلى بيانات غيرك."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الترجمات والحالة التجريبية"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "قد تختلف النصوص العربية والإنجليزية والفرنسية بعضها عن بعض. مواريث أداة مساعدة في الحساب، وأحكامه وترجماته ما زالت في مرحلة تجريبية."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "تغيير هذه الشروط"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "قد نغيّر هذه الشروط. والنسخة المعتمدة دائمًا هي المنشورة في هذه الصفحة."
        ]
      }
    ]
    },
    privacy: {
      "title": "سياسة الخصوصية",
      "metaDescription": "ما يحفظه مواريث عن الحالات والحسابات وتذاكر الدعم واستخدام واجهة البرمجة (API)، ومدة الحفظ، ومن يعالج البيانات.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "تصف هذه الصفحة ما يفعله مواريث بالمعلومات اليوم. وهي مسودة لم يراجعها المالك بعد."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الحالات التي تبدأها دون حساب"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "الحالة التي تبدأها دون حساب تُحفظ في جلسة الخادم الخاصة بك وليس في حساب. وتنتهي صلاحيتها بعد 24 ساعة من آخر تغيير."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الحسابات وتسجيل الدخول"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "يمكنك إنشاء حساب بالبريد الإلكتروني وكلمة المرور، أو تسجيل الدخول عبر فيسبوك أو لينكدإن. ونحتفظ بالبيانات اللازمة لتشغيل حسابك."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "الحالات المحفوظة وبيانات الأسرة"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "تتضمن الحالة المحفوظة بيانات الأسرة التي تدخلها، ومنها معلومات عن المتوفى والورثة. نرجو ألا تدخل إلا ما يحق لك مشاركته. وفي الوقت الحالي تتيح صفحة حالاتي فتح الحالة المحفوظة وإعادة تسميتها ومشاركتها، لكنها لا تتيح حذفها."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "المشاركة"
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "ينتهي رابط المشاركة بعد 30 يومًا، ويمكنك إلغاؤه قبل ذلك."
          ],
          [
            "تُرسل الدعوة بالبريد الإلكتروني عبر Brevo، وهي مزوّد البريد لدينا، وتنتهي صلاحيتها بعد 30 يومًا."
          ],
          [
            "واتساب: يفتح مواريث تطبيق واتساب على جهازك برسالة تتضمن تنبيه المسودة ورابطك الخاص. وأنت من يقرر إرسالها، ولا يرسلها مواريث نيابة عنك."
          ]
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "ملفات الارتباط"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "يستخدم مواريث ملفات الارتباط الوظيفية فقط، وهي التي تحفظ جلستك وتحمي النماذج (ملف جلسة وملف CSRF). ولا يضع أي ملفات ارتباط إعلانية."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "القياس والاستضافة"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "تقدّم Cloudflare هذا الموقع، وتشغّل كذلك Cloudflare Web Analytics، وهو مؤشر عند الحافة لا يستخدم ملفات الارتباط ويجمع بيانات مجمّعة عن مشاهدات الصفحات مثل عنوان الصفحة والمُحيل والمتصفح والبلد، دون معرّفات شخصية. ولا يستخدم مواريث Google Analytics وليس له شركاء إعلانيون."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "تذاكر الدعم"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "عندما تكتب إلينا من صفحة التواصل، نحفظ رسالتك وبريدك الإلكتروني وردودنا في تذكرة. وتمر رسائل التذاكر عبر Brevo، وهي مزوّد البريد لدينا. ونحذف التذكرة المغلقة بعد 12 شهرًا من إغلاقها. ويمكنك طلب حذفها قبل ذلك من صفحة التواصل أو بالرد على رسالة التذكرة. وننفذ ذلك خلال 30 يومًا بعد تأكيد الطلب من البريد الإلكتروني للتذكرة."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "واجهة البرمجة (API) والمساعدات الذكية"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "يمكن لبرنامج أو مساعد ذكاء اصطناعي أن يرسل بيانات أسرة إلى مواريث لحساب الأنصبة. ولا تُستخدم الأسماء الواردة في الطلب إلا لتسمية الأشخاص في ذلك الجواب، ولا تُحفظ. وإذا استخدمت مساعد ذكاء اصطناعي، فإن مزوّده يتعامل مع محادثتك وفق سياسته الخاصة."
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "الروابط المعبّأة مسبقًا: يأتي الجواب عادةً مع رابط خاص يفتح الأسرة نفسها في مواريث. ولأجل هذا الرابط نحفظ بيانات الأسرة والمبالغ وإعدادات الحساب الواردة في الطلب، دون أسماء. ويعمل الرابط مرة واحدة وتنتهي صلاحيته بعد 7 أيام. ونحذف هذه البيانات عند استخدام الرابط، أو في التنظيف اليومي بعد انتهاء صلاحيته إن لم يُستخدم."
          ],
          [
            "الحد لكل ساعة: لعدّ الطلبات نحفظ صيغة مرمّزة من عنوان IP أو من مفتاح API لمدة قصيرة، ويحذفها التنظيف اليومي."
          ],
          [
            "مفاتيح API: نحفظ لكل مفتاح اسم صاحبه ووسيلة التواصل معه، والحصة، وعدد الحسابات في كل شهر. ونحتفظ بالأعداد الشهرية 24 شهرًا. ولا يُحفظ المفتاح نفسه إلا بصيغة مرمّزة. ويمكن لصاحب المفتاح أن يطلب محو اسمه ووسيلة التواصل معه، بالكتابة إلينا من وسيلة التواصل نفسها أو من البريد الإلكتروني للتذكرة. وننفذ ذلك خلال 30 يومًا، ويتوقف المفتاح عن العمل. ويبقى سجل المفتاح وأعداده الشهرية دون الاسم ووسيلة التواصل."
          ]
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "النسخ الاحتياطية"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "قد تبقى المعلومات التي حذفناها في نسخنا الاحتياطية المشفّرة مدة تصل إلى نحو 6 أشهر."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "حقوق الأسر التي تُدخل بياناتها"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "يحق لمن ترد بيانات أسرته في حالة، ومنها المعلومات عن المتوفى، أن يسأل عمّا يُحفظ عنه وأن يطلب تصحيحه أو حذفه. ولم تتحدد بعد طريقة مخصصة لإرسال هذا الطلب، وستُنشر في هذه الصفحة. وحتى ذلك الحين يمكنك الكتابة إلينا من صفحة التواصل."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "تغيير هذه السياسة"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "قد نغيّر هذه السياسة. والنسخة المعتمدة دائمًا هي المنشورة في هذه الصفحة."
        ]
      }
    ]
    },
  },
  en: {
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
        "Guides you through the case in Arabic, English or French, with no account needed.",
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
      mcpProtocol: "Transport: Streamable HTTP. Protocol revision {revision} only.",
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
          "The English, Arabic and French texts may differ from one another. Mawareeth is a calculation aid and its law and translations are still in Beta."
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
          "A Saved Case contains the family details that you enter, including information about the Deceased and the Heirs. Please enter only what you are entitled to share. At the moment My cases lets you open, rename and share a Saved Case, but it does not offer deleting one."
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
          "Mawareeth uses only the functional cookies that keep your session and protect forms (a session cookie and a CSRF cookie). It sets no advertising cookies."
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
  },
  fr: {
    landing: {
      "metaTitle": "Mawareeth : calculateur d’héritage islamique pour les quatre écoles sunnites",
      "metaDescription": "Calculez les parts d’héritage islamique étape par étape selon les écoles hanafite, malikite, chaféite et hanbalite. Prend en charge les décès successifs, montre la preuve et cite les règles. Aucun compte requis.",
      "eyebrow": "Calculateur d’héritage islamique",
      "heading": "Calculez la part de chaque héritier et voyez précisément pourquoi",
      "lede": "Mawareeth répartit une succession selon l’école hanafite, malikite, chaféite ou hanbalite et montre chaque étape avec la règle sur laquelle elle s’appuie.",
      "cta": "Commencer un dossier maintenant",
      "secondary": "Voir comment ça marche",
      "note": "Aucun compte requis. Créez-en un seulement pour enregistrer et partager vos dossiers.",
      "howHeading": "Comment ça marche",
      "steps": [
        {
          "title": "Décrivez la famille",
          "body": "Saisissez le défunt, la succession et les proches survivants."
        },
        {
          "title": "Comparez les écoles",
          "body": "Mawareeth calcule le cas selon les quatre écoles sunnites : si elles concordent, vous obtenez un seul résultat ; si elles divergent, il montre en quoi et vous demande de choisir."
        },
        {
          "title": "Lisez la preuve",
          "body": "Obtenez la part de chaque héritier avec les étapes et les références qui la fondent, puis téléchargez un brouillon de rapport PDF."
        }
      ],
      "coverageHeading": "Ce que couvre Mawareeth",
      "coverage": [
        {
          "title": "Quatre écoles sunnites",
          "body": "Hanafite, malikite, chaféite et hanbalite."
        },
        {
          "title": "Décès successifs",
          "body": "Enregistrez un héritier décédé avant le partage de la succession : sa part passe à ses propres héritiers."
        },
        {
          "title": "Preuve étape par étape",
          "body": "Chaque part est accompagnée des étapes qui y mènent et de la règle citée à chaque étape."
        },
        {
          "title": "Brouillon de rapport PDF",
          "body": "Téléchargez un brouillon de rapport du dossier et de ses résultats."
        },
        {
          "title": "Enregistrer et partager",
          "body": "Avec un compte, enregistrez vos dossiers et partagez-les par lien, par invitation par e-mail ou via WhatsApp."
        }
      ],
      "disclaimerHeading": "Ni fatwa, ni conseil juridique",
      "disclaimer": "Mawareeth est une aide au calcul. Ses résultats ne constituent ni une fatwa ni un conseil juridique. Avant de partager une succession, faites relire le résultat par un savant qualifié ou un avocat. Lorsque les écoles divergent ou que le moteur ne peut pas trancher, il l’indique et n’affiche aucune part.",
      "finalHeading": "Prêt à calculer ?",
      "finalBody": "Cela prend quelques minutes et ne demande aucun compte."
    },
    about: {
      "metaTitle": "À propos de Mawareeth",
      "metaDescription": "Mawareeth est un calculateur d’héritage islamique gratuit, open source et à but non lucratif, en ligne depuis 2008. Découvrez ce qu’il fait, ce qu’il ne fait pas et comment contribuer.",
      "history": [
        "Mawareeth.com a été lancé pour la première fois en 2008, au cours de laquelle il y avait un besoin clair et fort de logiciel de distribution d'héritage qui produise des rapports de calcul conformément aux lois sur les successions et aux exigences des tribunaux.",
        "Mawareeth.com a été lancé pour faciliter l'apprentissage de l'héritage et aider les gens à faire leurs propres calculs, ce qui leur fait gagner du temps et de l'argent.",
        "Aujourd’hui, Mawareeth vous guide pas à pas dans un dossier, compare les quatre écoles sunnites et explique chaque part."
      ],
      "todayHeading": "Ce que fait Mawareeth aujourd’hui",
      "todayItems": [
        "Vous guide pas à pas en arabe, en anglais ou en français, sans compte.",
        "Compare les écoles hanafite, malikite, chaféite et hanbalite : un seul résultat lorsqu’elles concordent, un choix lorsqu’elles divergent.",
        "Prend en charge les décès successifs.",
        "Montre chaque étape du calcul avec ses références et le tableau de partage des savants.",
        "Produit un brouillon de rapport PDF ; le montant de la succession est facultatif.",
        "Permet d’enregistrer des dossiers dans un compte et de les partager par lien, e-mail ou WhatsApp."
      ],
      "limitsHeading": "Ce qu’il ne fait pas",
      "limitsBody": "Mawareeth n’émet ni fatwa ni conseil juridique. Lorsque les écoles divergent, il montre en quoi et vous demande de choisir ; lorsqu’une famille dépasse ce que le moteur peut trancher, il l’indique au lieu de deviner.",
      "heading": "A propos de nous",
      "promiseHeading": "Notre promesse",
      "promiseBody": "Nous nous engageons à fournir les meilleurs résultats de calcul avec une précision, une clarté et une simplicité qui ne sont égalées nulle part ailleurs. Notre objectif est de fournir à notre communauté le meilleur service qu'elle mérite en prêtant attention et en répondant à ses besoins.",
      "contributeHeading": "Contribution",
      "contributeBody": "Nous sommes ouverts à toute contribution que vous souhaitez apporter. Ce projet est open source et à but non lucratif. Pour contribuer au code source, veuillez visiter",
      "githubLabel": "Référentiel GitHub."
    },
    faq: {
      "heading": "Questions fréquentes",
      "items": [
        {
          "q": "Qu’est-ce que Mawareeth ?",
          "a": "Mawareeth est un outil web gratuit qui calcule les parts d’héritage selon les écoles hanafite, malikite, chaféite et hanbalite et montre chaque étape du calcul."
        },
        {
          "q": "Quelles écoles juridiques sont prises en charge ?",
          "a": "Les quatre écoles sunnites : hanafite, malikite, chaféite et hanbalite. Lorsqu’elles donnent le même résultat pour une famille, vous voyez un seul résultat ; lorsqu’elles divergent, vous choisissez l’école et les parts suivent ses règles."
        },
        {
          "q": "Ai-je besoin d’un compte ?",
          "a": "Non. Vous pouvez saisir un dossier, consulter les résultats et télécharger un brouillon de rapport PDF sans compte. Un compte n’est nécessaire que pour enregistrer et partager des dossiers."
        },
        {
          "q": "Les décès successifs sont-ils pris en charge ?",
          "a": "Oui. Si un héritier meurt avant le partage, enregistrez son décès et ajoutez ses héritiers : sa part est calculée puis transmise à ses héritiers."
        },
        {
          "q": "Comment vérifier que le résultat est juste ?",
          "a": "Chaque part est accompagnée d’une preuve étape par étape et des règles citées : vous pouvez la relire vous-même ou la soumettre à un savant qualifié."
        },
        {
          "q": "Le résultat est-il une fatwa ou un conseil juridique ?",
          "a": "Non. Mawareeth est une aide au calcul, pas une fatwa ni un conseil juridique. Pour un avis qui fait autorité, consultez un savant qualifié, un tribunal ou un avocat."
        },
        {
          "q": "Puis-je enregistrer ou partager un dossier ?",
          "a": "Oui, avec un compte. Vos dossiers sont conservés dans « Mes cas enregistrés » et vous pouvez les partager par lien, par invitation par e-mail ou via WhatsApp."
        }
      ]
    },
    api: {
      metaTitle: "API et MCP : Mawareeth",
      metaDescription: "Utiliser l’API et le serveur MCP de Mawareeth : configuration par URL, exemples de requêtes, limite gratuite, conditions et demande d’une clé d’API.",
      heading: "API et MCP",
      intro: "Les programmes et les assistants IA peuvent calculer les parts d’héritage avec le même moteur que ce site. Aucun compte n’est requis.",
      openapiHeading: "Document OpenAPI",
      openapiBody: "Le document OpenAPI décrit chaque point d’accès, champ et code. L’ouvrir compte pour une requête.",
      openapiLink: "Ouvrir le document OpenAPI",
      mcpHeading: "Connecter un assistant avec MCP",
      mcpBody: "Ajoutez cette adresse comme serveur MCP distant dans votre assistant ou client. Aucune connexion n’est requise.",
      mcpUrlLabel: "Adresse du serveur MCP",
      mcpProtocol: "Transport : Streamable HTTP. Révision du protocole {revision} uniquement.",
      mcpToolsIntro: "Le serveur propose trois outils :",
      toolCalculate: "calcule les parts d’une famille",
      toolRelationships: "liste les codes de lien de parenté",
      toolBases: "liste les écoles et les lois nationales selon lesquelles calculer",
      mcpKeyBody: "La clé d’API est facultative. Pour en utiliser une, envoyez cet en-tête :",
      keyHeaderLabel: "En-tête de la clé d’API",
      examplesHeading: "Exemples de requêtes",
      exampleCalculate: "Calculer une famille",
      exampleRelationships: "Lister les codes de lien de parenté",
      exampleMcp: "Lister les outils MCP",
      limitHeading: "Limite gratuite",
      limitValue: "{limit} requêtes par heure pour chaque adresse IP, partagées entre l’API et le serveur MCP.",
      limitUnknown: "Le nombre n’a pas pu être chargé.",
      termsHeading: "Conditions d’utilisation",
      terms: ["L’utilisation est gratuite dans la limite gratuite, usage commercial compris.", "Au-delà de la limite, une clé d’API payante est nécessaire.", "Votre client doit afficher l’avertissement de chaque résultat et citer Mawareeth comme source.", "Les prix sont communiqués sur demande et ne sont pas affichés ici."],
      keyHeading: "Clés d’API",
      keyBody: "Une clé a son propre quota horaire, partagé entre l’API et le serveur MCP. Envoyez-la sous la forme {header}. Une clé révoquée est refusée avec l’erreur {status}.",
      keyHow: "Pour demander une clé, ouvrez un ticket sur la page Contact avec le sujet « Accès à l'API ».",
      copy: "Copier",
      copyName: "Copier : {name}",
      copied: "Copié.",
      copyFailed: "Impossible de copier. Sélectionnez le texte et copiez-le vous-même.",
    },
    terms: {
      "title": "Conditions d’utilisation",
      "metaDescription": "Les conditions d’utilisation de Mawareeth : une aide au calcul gratuite pour les quatre écoles sunnites, dont le code source est ouvert sous licence AGPL-3.0.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "Ces conditions décrivent comment Mawareeth peut être utilisé. C’est un projet que le propriétaire n’a pas encore relu. En utilisant le site, vous les acceptez. Si vous ne les acceptez pas, veuillez ne pas l’utiliser."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Ce qu’est Mawareeth"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth est une aide au calcul des successions islamiques selon les quatre écoles sunnites. Ce n’est ni une fatwa ni un conseil juridique. Veuillez faire confirmer tout résultat par un savant qualifié ou par un tribunal avant de vous y fier."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "L’utilisation est gratuite"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Utiliser Mawareeth ne coûte rien."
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
          "Le code source de Mawareeth est publié sous licence AGPL-3.0. Vous pouvez le consulter sur ",
          {
            "href": "https://github.com/asamawi/mawareeth",
            "text": "https://github.com/asamawi/mawareeth"
          },
          ". Vous pouvez l’utiliser, l’étudier, le modifier et le redistribuer selon les termes de l’AGPL."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Aucune garantie"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth est fourni tel quel, sans aucune garantie. Les résultats peuvent être faux, par exemple à cause d’une erreur dans les données saisies ou d’une erreur du logiciel. Nous ne sommes pas responsables des pertes liées au fait de s’être fié à un résultat."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Comptes"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Vous n’avez pas besoin de compte pour commencer un cas. Si vous en créez un, gardez votre mot de passe en lieu sûr. Ne saisissez que des informations de famille que vous avez le droit de partager."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Usage acceptable"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Veuillez ne pas abuser du service ni le surcharger, par exemple par des requêtes automatisées ou excessives, et ne pas chercher à accéder aux données d’autrui."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Traductions et statut bêta"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Les textes en anglais, en arabe et en français peuvent différer. Mawareeth est une aide au calcul, et son contenu juridique et ses traductions sont encore en version bêta."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Modification de ces conditions"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Nous pouvons modifier ces conditions. La version en vigueur est toujours celle de cette page."
        ]
      }
    ]
    },
    privacy: {
      "title": "Politique de confidentialité",
      "metaDescription": "Ce que Mawareeth conserve sur les cas, les comptes, les tickets d’assistance et l’utilisation de l’API, pendant combien de temps, et qui traite les données.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "Cette page décrit ce que Mawareeth fait aujourd’hui des informations. C’est un projet que le propriétaire n’a pas encore relu."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Cas commencés sans compte"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Un cas commencé sans compte est conservé dans votre session sur le serveur, et non dans un compte. Il expire 24 heures après la dernière modification."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Comptes et connexion"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Vous pouvez créer un compte avec une adresse e-mail et un mot de passe, ou vous connecter avec Facebook ou LinkedIn. Nous conservons les informations nécessaires au fonctionnement de votre compte."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Cas enregistrés et informations de famille"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Un cas enregistré contient les informations de famille que vous saisissez, y compris celles sur la personne décédée et sur les héritiers. Ne saisissez que ce que vous avez le droit de partager. Pour l’instant, Mes cas permet d’ouvrir, de renommer et de partager un cas enregistré, mais pas de le supprimer."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Partage"
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "Un lien de partage expire après 30 jours et vous pouvez le révoquer avant."
          ],
          [
            "Une invitation par e-mail est envoyée par Brevo, notre prestataire d’e-mail, et expire après 30 jours."
          ],
          [
            "WhatsApp : Mawareeth ouvre WhatsApp sur votre appareil avec un message contenant l’avis de projet et votre lien privé. C’est vous qui décidez de l’envoyer. Mawareeth ne l’envoie pas à votre place."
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
          "Mawareeth n’utilise que les cookies fonctionnels qui maintiennent votre session et protègent les formulaires (un cookie de session et un cookie CSRF). Il ne dépose aucun cookie publicitaire."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Mesure d’audience et hébergement"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Cloudflare sert ce site. Cloudflare exécute aussi Cloudflare Web Analytics, une balise sans cookie placée en périphérie du réseau, qui collecte des données agrégées de consultation comme l’adresse de la page, le référent, le navigateur et le pays, sans identifiant personnel. Mawareeth n’utilise pas Google Analytics et n’a aucun partenaire publicitaire."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Tickets d’assistance"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Lorsque vous nous écrivez depuis la page Contact, nous conservons votre message, votre adresse e-mail et nos réponses dans un ticket. Les e-mails des tickets passent par Brevo, notre prestataire d’e-mail. Nous supprimons un ticket clos 12 mois après sa clôture. Vous pouvez demander sa suppression plus tôt, depuis la page Contact ou en répondant à un e-mail du ticket. Nous le faisons dans un délai de 30 jours, une fois la demande confirmée depuis l’adresse e-mail du ticket."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "L’API et les assistants IA"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Un programme ou un assistant IA peut envoyer une famille à Mawareeth pour en calculer les parts. Les noms contenus dans la requête servent uniquement à libeller cette réponse et ne sont pas conservés. Si vous utilisez un assistant IA, son fournisseur traite votre conversation selon sa propre politique."
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "Liens préremplis : une réponse est normalement accompagnée d’un lien privé qui ouvre la même famille dans Mawareeth. Pour ce lien, nous conservons les informations de famille, les montants et les réglages de calcul de la requête, sans les noms. Le lien fonctionne une seule fois et expire après 7 jours. Nous supprimons ces informations lorsque le lien est utilisé ou, s’il ne l’est pas, lors du nettoyage quotidien qui suit son expiration."
          ],
          [
            "Limite horaire : pour compter les requêtes, nous conservons peu de temps une forme codée de l’adresse IP ou de la clé d’API. Un nettoyage quotidien la supprime."
          ],
          [
            "Clés d’API : pour chaque clé, nous conservons le nom et le contact de son titulaire, le quota et le nombre de calculs par mois. Nous conservons les nombres mensuels pendant 24 mois. La clé elle-même n’est conservée que sous une forme codée. Le titulaire peut demander l’effacement du nom et du contact, en écrivant depuis ce contact ou depuis l’adresse e-mail du ticket. Nous le faisons dans un délai de 30 jours, et la clé cesse de fonctionner. L’enregistrement de la clé et ses nombres mensuels restent, sans le nom ni le contact."
          ]
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Sauvegardes"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Les informations que nous avons supprimées peuvent rester dans nos sauvegardes chiffrées pendant environ 6 mois au maximum."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Droits des familles dont les informations sont saisies"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Les personnes dont les informations de famille figurent dans un cas, y compris celles sur la personne décédée, peuvent demander ce qui est conservé à leur sujet et demander que ce soit corrigé ou supprimé. Aucune procédure dédiée à une telle demande n’est encore définie. Elle sera publiée sur cette page. D’ici là, vous pouvez nous écrire depuis la page Contact."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Modification de cette politique"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Nous pouvons modifier cette politique. La version en vigueur est toujours celle de cette page."
        ]
      }
    ]
    },
  },
  ur: {
    landing: {
      "metaTitle": "مواریث: چاروں سنی مسالک کے لیے اسلامی وراثت کیلکولیٹر",
      "metaDescription": "حنفی، مالکی، شافعی اور حنبلی مسالک کے مطابق اسلامی وراثت کے حصے مرحلہ وار نکالیں۔ یکے بعد دیگرے وفات کی صورتیں سنبھالتا ہے، ثبوت دکھاتا ہے اور قواعد کا حوالہ دیتا ہے۔ اکاؤنٹ کی ضرورت نہیں۔",
      "eyebrow": "اسلامی وراثت کیلکولیٹر",
      "heading": "ہر وارث کا حصہ نکالیں، اور دیکھیں کہ کیوں",
      "lede": "مواریث ترکہ کو حنفی، مالکی، شافعی یا حنبلی مسلک کے مطابق تقسیم کرتا ہے اور ہر مرحلے کے ساتھ وہ قاعدہ دکھاتا ہے جس پر وہ مبنی ہے۔",
      "cta": "ابھی کیس شروع کریں",
      "secondary": "دیکھیں یہ کیسے کام کرتا ہے",
      "note": "اکاؤنٹ کی ضرورت نہیں۔ اکاؤنٹ صرف اپنے کیس محفوظ کرنے اور شیئر کرنے کے لیے بنائیں۔",
      "howHeading": "یہ کیسے کام کرتا ہے",
      "steps": [
        {
          "title": "خاندان کی تفصیل دیں",
          "body": "مرحوم، ترکہ اور زندہ رشتہ داروں کی معلومات درج کریں۔"
        },
        {
          "title": "مسالک کا موازنہ کریں",
          "body": "مواریث کیس کو چاروں سنی مسالک کے مطابق نکالتا ہے۔ اگر وہ متفق ہوں تو ایک ہی نتیجہ ملتا ہے؛ اگر مختلف ہوں تو فرق دکھاتا ہے اور آپ سے انتخاب کرنے کو کہتا ہے۔"
        },
        {
          "title": "ثبوت پڑھیں",
          "body": "ہر وارث کا حصہ اس کے پیچھے موجود مراحل اور حوالوں کے ساتھ حاصل کریں، اور مسودہ PDF رپورٹ ڈاؤن لوڈ کریں۔"
        }
      ],
      "coverageHeading": "مواریث کیا کچھ سنبھالتا ہے",
      "coverage": [
        {
          "title": "چار سنی مسالک",
          "body": "حنفی، مالکی، شافعی اور حنبلی۔"
        },
        {
          "title": "یکے بعد دیگرے وفات",
          "body": "اگر کوئی وارث ترکہ تقسیم ہونے سے پہلے فوت ہو جائے تو اسے درج کریں، اور اس کا حصہ اس کے اپنے ورثاء کو منتقل ہو جاتا ہے۔"
        },
        {
          "title": "مرحلہ وار ثبوت",
          "body": "ہر حصے کے ساتھ وہ مراحل آتے ہیں جن سے وہ نکلا اور ہر مرحلے پر حوالہ دیا گیا قاعدہ۔"
        },
        {
          "title": "مسودہ PDF رپورٹ",
          "body": "کیس اور اس کے نتائج کی مسودہ رپورٹ ڈاؤن لوڈ کریں۔"
        },
        {
          "title": "محفوظ کریں اور شیئر کریں",
          "body": "اکاؤنٹ کے ساتھ اپنے کیس محفوظ کریں اور انہیں لنک، ای میل دعوت یا واٹس ایپ کے ذریعے شیئر کریں۔"
        }
      ],
      "disclaimerHeading": "یہ فتویٰ نہیں ہے، نہ قانونی مشورہ",
      "disclaimer": "مواریث حساب کا ایک معاون ذریعہ ہے۔ اس کے نتائج نہ فتویٰ ہیں اور نہ قانونی مشورہ۔ ترکہ تقسیم کرنے سے پہلے کسی مستند عالم یا وکیل سے نتیجے کی جانچ کروائیں۔ جہاں مسالک میں اختلاف ہو یا انجن فیصلہ نہ کر سکے، وہ یہ بتا دیتا ہے اور کوئی حصہ نہیں دکھاتا۔",
      "finalHeading": "حساب کے لیے تیار ہیں؟",
      "finalBody": "اس میں چند منٹ لگتے ہیں اور اکاؤنٹ کی ضرورت نہیں۔"
    },
    about: {
      "metaTitle": "مواریث کے بارے میں",
      "metaDescription": "مواریث ایک مفت، اوپن سورس، غیر منفعتی اسلامی وراثت کیلکولیٹر ہے جو 2008 سے آن لائن ہے۔ جانیں کہ یہ کیا کرتا ہے، کیا نہیں کرتا اور آپ اس میں حصہ کیسے ڈال سکتے ہیں۔",
      "history": [
        "Mawareeth.com پہلی بار 2008 میں شروع ہوا، جب ایسے وراثتی سافٹ ویئر کی واضح اور شدید ضرورت تھی جو وراثت کے قانون اور عدالتی تقاضوں کے مطابق حساب کی رپورٹیں تیار کرے۔",
        "Mawareeth.com اس لیے شروع کیا گیا کہ وراثت سیکھنا آسان ہو اور لوگ اپنا حساب خود کر سکیں، جس سے ان کا وقت اور پیسہ بچے۔",
        "آج مواریث کیس میں آپ کی مرحلہ وار رہنمائی کرتا ہے، چاروں سنی مسالک کا موازنہ کرتا ہے اور ہر حصے کی وضاحت کرتا ہے۔"
      ],
      "todayHeading": "مواریث آج کیا کرتا ہے",
      "todayItems": [
        "عربی، انگریزی، فرانسیسی یا اردو میں کیس کے دوران آپ کی رہنمائی کرتا ہے، اکاؤنٹ کے بغیر۔",
        "حنفی، مالکی، شافعی اور حنبلی مسالک کا موازنہ کرتا ہے: متفق ہوں تو ایک نتیجہ، مختلف ہوں تو انتخاب۔",
        "یکے بعد دیگرے وفات کی صورتیں سنبھالتا ہے۔",
        "حساب کا ہر مرحلہ اس کے حوالوں اور علماء کے وراثتی جدول کے ساتھ دکھاتا ہے۔",
        "مسودہ PDF رپورٹ تیار کرتا ہے؛ ترکہ کی رقم اختیاری ہے۔",
        "کیس کو اکاؤنٹ میں محفوظ کرنے اور لنک، ای میل یا واٹس ایپ سے شیئر کرنے دیتا ہے۔"
      ],
      "limitsHeading": "یہ کیا نہیں کرتا",
      "limitsBody": "مواریث فتویٰ یا قانونی مشورہ نہیں دیتا۔ جب مسالک میں اختلاف ہو تو وہ بتاتا ہے کہ کیسے، اور آپ سے انتخاب کرنے کو کہتا ہے؛ جب کوئی خاندان انجن کے فیصلہ کر سکنے کی حد سے باہر ہو تو اندازہ لگانے کے بجائے یہ بتا دیتا ہے۔",
      "heading": "ہمارے بارے میں",
      "promiseHeading": "ہمارا وعدہ",
      "promiseBody": "ہم وعدہ کرتے ہیں کہ حساب کے بہترین نتائج درستی، وضاحت اور سادگی کے ساتھ فراہم کریں گے، جس کی مثال کہیں اور نہیں ملتی۔ ہمارا مقصد اپنی برادری کو وہ بہترین خدمت دینا ہے جس کی وہ مستحق ہے، ان کی ضروریات پر توجہ دے کر اور ان کا جواب دے کر۔",
      "contributeHeading": "تعاون",
      "contributeBody": "آپ جو بھی تعاون کرنا چاہیں، ہم اس کا خیرمقدم کرتے ہیں۔ یہ منصوبہ اوپن سورس اور غیر منفعتی ہے۔ سورس کوڈ میں حصہ ڈالنے کے لیے براہ کرم یہاں جائیں",
      "githubLabel": "گِٹ ہب ریپوزٹری۔"
    },
    faq: {
      "heading": "اکثر پوچھے جانے والے سوالات",
      "items": [
        {
          "q": "مواریث کیا ہے؟",
          "a": "مواریث ایک مفت ویب ٹول ہے جو حنفی، مالکی، شافعی اور حنبلی مسالک کے مطابق اسلامی وراثت کے حصے نکالتا ہے اور حساب کا ہر مرحلہ دکھاتا ہے۔"
        },
        {
          "q": "یہ کن مسالک کی معاونت کرتا ہے؟",
          "a": "چاروں سنی مسالک: حنفی، مالکی، شافعی اور حنبلی۔ جب وہ کسی خاندان کے لیے ایک ہی نتیجہ دیں تو آپ کو ایک نتیجہ نظر آتا ہے؛ جب مختلف ہوں تو آپ مسلک منتخب کرتے ہیں اور حصے اسی کے قواعد کے مطابق نکلتے ہیں۔"
        },
        {
          "q": "کیا مجھے اکاؤنٹ کی ضرورت ہے؟",
          "a": "نہیں۔ آپ اکاؤنٹ کے بغیر کیس درج کر سکتے ہیں، نتائج پڑھ سکتے ہیں اور مسودہ PDF رپورٹ ڈاؤن لوڈ کر سکتے ہیں۔ اکاؤنٹ صرف کیس محفوظ کرنے اور شیئر کرنے کے لیے درکار ہے۔"
        },
        {
          "q": "کیا یہ یکے بعد دیگرے وفات کو سنبھالتا ہے؟",
          "a": "جی ہاں۔ اگر کوئی وارث ترکہ تقسیم ہونے سے پہلے فوت ہو جائے تو اس کی وفات درج کریں اور اس کے ورثاء شامل کریں: اس کا حصہ نکالا جاتا ہے اور اس کے ورثاء کو منتقل ہو جاتا ہے۔"
        },
        {
          "q": "میں کیسے جانچوں کہ نتیجہ درست ہے؟",
          "a": "ہر حصے کے ساتھ مرحلہ وار ثبوت اور وہ قواعد آتے ہیں جن کا حوالہ دیا گیا ہے، تاکہ آپ خود اس کا جائزہ لے سکیں یا کسی مستند عالم کے پاس لے جا سکیں۔"
        },
        {
          "q": "کیا نتیجہ فتویٰ یا قانونی مشورہ ہے؟",
          "a": "نہیں۔ مواریث حساب کا ایک معاون ذریعہ ہے، نہ فتویٰ اور نہ قانونی مشورہ۔ پابند کن فیصلے کے لیے کسی مستند عالم، عدالت یا وکیل سے رجوع کریں۔"
        },
        {
          "q": "کیا میں کیس محفوظ یا شیئر کر سکتا ہوں؟",
          "a": "جی ہاں، اکاؤنٹ کے ساتھ۔ آپ کے کیس \"میرے محفوظ کیس\" کے تحت رکھے جاتے ہیں اور آپ انہیں لنک، ای میل دعوت یا واٹس ایپ کے ذریعے شیئر کر سکتے ہیں۔"
        }
      ]
    },
    api: {
      metaTitle: "API اور MCP: مواریث",
      metaDescription: "مواریث کا API اور MCP سرور استعمال کرنے کا طریقہ: URL سے ترتیب، درخواستوں کی مثالیں، مفت حد، شرائط اور API کلید کی درخواست۔",
      heading: "API اور MCP",
      intro: "پروگرام اور AI معاون اسی انجن سے وراثت کے حصے نکال سکتے ہیں جو یہ سائٹ استعمال کرتی ہے۔ اکاؤنٹ کی ضرورت نہیں۔",
      openapiHeading: "OpenAPI دستاویز",
      openapiBody: "OpenAPI دستاویز ہر اینڈ پوائنٹ، فیلڈ اور کوڈ کی وضاحت کرتی ہے۔ اسے کھولنا ایک درخواست شمار ہوتا ہے۔",
      openapiLink: "OpenAPI دستاویز کھولیں",
      mcpHeading: "MCP کے ذریعے معاون جوڑیں",
      mcpBody: "یہ پتہ اپنے معاون یا کلائنٹ میں ریموٹ MCP سرور کے طور پر شامل کریں۔ سائن ان کی ضرورت نہیں۔",
      mcpUrlLabel: "MCP سرور کا پتہ",
      mcpProtocol: "ٹرانسپورٹ: Streamable HTTP۔ پروٹوکول کی صرف {revision} نظرِ ثانی۔",
      mcpToolsIntro: "سرور تین ٹول فراہم کرتا ہے:",
      toolCalculate: "خاندان کے حصوں کا حساب کرتا ہے",
      toolRelationships: "رشتوں کے کوڈ دکھاتا ہے",
      toolBases: "وہ مسالک اور ملکی قوانین دکھاتا ہے جن کے تحت حساب ہو سکتا ہے",
      mcpKeyBody: "API کلید اختیاری ہے۔ استعمال کرنے کے لیے یہ ہیڈر بھیجیں:",
      keyHeaderLabel: "API کلید کا ہیڈر",
      examplesHeading: "درخواستوں کی مثالیں",
      exampleCalculate: "خاندان کا حساب کریں",
      exampleRelationships: "رشتوں کے کوڈ دیکھیں",
      exampleMcp: "MCP ٹول دیکھیں",
      limitHeading: "مفت حد",
      limitValue: "ہر IP پتے کے لیے فی گھنٹہ {limit} درخواستیں، جو API اور MCP سرور میں مشترک ہیں۔",
      limitUnknown: "تعداد لوڈ نہیں ہو سکی۔",
      termsHeading: "استعمال کی شرائط",
      terms: ["مفت حد کے اندر استعمال مفت ہے، تجارتی استعمال سمیت۔", "حد سے زیادہ استعمال کے لیے ادائیگی والی API کلید ضروری ہے۔", "آپ کے کلائنٹ کو ہر نتیجے کا اعلانِ دستبرداری دکھانا اور مواریث کو ماخذ کے طور پر بتانا لازم ہے۔", "قیمتیں درخواست پر بتائی جاتی ہیں اور یہاں نہیں دکھائی جاتیں۔"],
      keyHeading: "API کلیدیں",
      keyBody: "ہر کلید کا اپنا فی گھنٹہ کوٹا ہوتا ہے جو API اور MCP سرور میں مشترک ہے۔ اسے {header} کی صورت میں بھیجیں۔ منسوخ کلید {status} خرابی کے ساتھ رد کی جاتی ہے۔",
      keyHow: "کلید مانگنے کے لیے رابطہ صفحے پر «API تک رسائی» موضوع کے ساتھ ٹکٹ کھولیں۔",
      copy: "کاپی کریں",
      copyName: "کاپی کریں: {name}",
      copied: "کاپی ہو گیا۔",
      copyFailed: "کاپی نہیں ہو سکا۔ متن منتخب کر کے خود کاپی کریں۔",
    },
    terms: {
      "title": "شرائط و ضوابط",
      "metaDescription": "مواریث کے استعمال کی شرائط: چاروں سنی مسالک کے لیے حساب کا ایک مفت معاون ذریعہ، جس کا اوپن سورس کوڈ AGPL-3.0 کے تحت ہے۔",
      "blocks": [
        {
          "kind": "p",
          "parts": [
            "یہ شرائط بیان کرتی ہیں کہ مواریث کو کیسے استعمال کیا جا سکتا ہے۔ یہ ایک مسودہ ہیں جس کا مالک نے ابھی جائزہ نہیں لیا۔ سائٹ استعمال کرنے سے آپ انہیں قبول کرتے ہیں۔ اگر آپ انہیں قبول نہیں کرتے تو براہ کرم اسے استعمال نہ کریں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "مواریث کیا ہے"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "مواریث چاروں سنی مسالک کے مطابق اسلامی وراثت کے حساب کا ایک معاون ذریعہ ہے۔ یہ فتویٰ نہیں ہے اور قانونی مشورہ بھی نہیں۔ کسی بھی نتیجے پر انحصار کرنے سے پہلے براہ کرم کسی مستند عالم یا عدالت سے اس کی تصدیق کر لیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "استعمال مفت ہے"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "مواریث کے استعمال پر کوئی خرچ نہیں آتا۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "لائسنس"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "مواریث کا سورس کوڈ AGPL-3.0 کے تحت لائسنس یافتہ ہے۔ آپ اسے یہاں پڑھ سکتے ہیں: ",
            {
              "href": "https://github.com/asamawi/mawareeth",
              "text": "https://github.com/asamawi/mawareeth"
            },
            "۔ آپ AGPL کی شرائط کے تحت اسے استعمال کر سکتے ہیں، اس کا مطالعہ کر سکتے ہیں، اس میں ترمیم کر سکتے ہیں اور دوبارہ تقسیم کر سکتے ہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "کوئی ضمانت نہیں"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "مواریث جیسا ہے ویسا ہی فراہم کیا جاتا ہے، بغیر کسی ضمانت کے۔ نتائج غلط ہو سکتے ہیں، مثلاً آپ کے درج کردہ ڈیٹا میں غلطی یا سافٹ ویئر میں غلطی کی وجہ سے۔ کسی نتیجے پر انحصار سے ہونے والے نقصان کے ہم ذمہ دار نہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "اکاؤنٹس"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "کیس شروع کرنے کے لیے آپ کو اکاؤنٹ کی ضرورت نہیں۔ اگر آپ اکاؤنٹ بنائیں تو اپنا پاس ورڈ محفوظ رکھیں۔ خاندان کی صرف وہی معلومات درج کریں جنہیں شیئر کرنے کا آپ کو حق ہے۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "قابل قبول استعمال"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "براہ کرم سروس کا غلط استعمال نہ کریں اور اس پر بوجھ نہ ڈالیں، مثلاً خودکار یا حد سے زیادہ درخواستوں کے ذریعے، اور دوسرے لوگوں کے ڈیٹا تک پہنچنے کی کوشش نہ کریں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "تراجم اور تجرباتی حیثیت"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "انگریزی، عربی، فرانسیسی اور اردو متن ایک دوسرے سے مختلف ہو سکتے ہیں۔ مواریث حساب کا ایک معاون ذریعہ ہے اور اس کا قانونی مواد اور تراجم ابھی تجرباتی مرحلے میں ہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "ان شرائط میں تبدیلیاں"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "ہم ان شرائط میں تبدیلی کر سکتے ہیں۔ موجودہ ورژن ہمیشہ وہی ہے جو اس صفحے پر ہے۔"
          ]
        }
      ]
    },
    privacy: {
      "title": "رازداری کی پالیسی",
      "metaDescription": "مواریث کیسز، اکاؤنٹس، سپورٹ ٹکٹس اور API کے استعمال کے بارے میں کیا محفوظ کرتا ہے، کتنی دیر کے لیے، اور اسے کون پروسیس کرتا ہے۔",
      "blocks": [
        {
          "kind": "p",
          "parts": [
            "یہ صفحہ بیان کرتا ہے کہ مواریث آج معلومات کے ساتھ کیا کرتا ہے۔ یہ ایک مسودہ ہے جس کا مالک نے ابھی جائزہ نہیں لیا۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "وہ کیس جو آپ اکاؤنٹ کے بغیر شروع کرتے ہیں"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "جو کیس آپ اکاؤنٹ کے بغیر شروع کرتے ہیں وہ آپ کے سرور سیشن میں رکھا جاتا ہے، کسی اکاؤنٹ میں نہیں۔ یہ آخری تبدیلی کے 24 گھنٹے بعد ختم ہو جاتا ہے۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "اکاؤنٹس اور سائن اِن"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "آپ ای میل ایڈریس اور پاس ورڈ سے اکاؤنٹ بنا سکتے ہیں، یا فیس بک یا لنکڈ اِن سے سائن اِن کر سکتے ہیں۔ ہم آپ کا اکاؤنٹ چلانے کے لیے درکار تفصیلات رکھتے ہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "محفوظ کیس اور خاندان کی معلومات"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "محفوظ کیس میں وہ خاندانی تفصیلات ہوتی ہیں جو آپ درج کرتے ہیں، بشمول مرحوم اور ورثاء کی معلومات۔ براہ کرم صرف وہی درج کریں جسے شیئر کرنے کا آپ کو حق ہے۔ فی الحال \"میرے کیس\" آپ کو محفوظ کیس کھولنے، اس کا نام بدلنے اور شیئر کرنے دیتا ہے، لیکن اسے حذف کرنے کی سہولت نہیں دیتا۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "شیئرنگ"
          ]
        },
        {
          "kind": "ul",
          "items": [
            [
              "شیئر لنک 30 دن بعد ختم ہو جاتا ہے اور آپ اس سے پہلے اسے منسوخ کر سکتے ہیں۔"
            ],
            [
              "ای میل دعوت ہمارے ای میل فراہم کنندہ Brevo کے ذریعے بھیجی جاتی ہے اور 30 دن بعد ختم ہو جاتی ہے۔"
            ],
            [
              "واٹس ایپ: مواریث آپ کے آلے پر واٹس ایپ کھولتا ہے، ایک ایسے پیغام کے ساتھ جس میں مسودے کا نوٹس اور آپ کا نجی لنک ہوتا ہے۔ بھیجنا ہے یا نہیں، یہ آپ طے کرتے ہیں۔ مواریث اسے آپ کی جگہ نہیں بھیجتا۔"
            ]
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "کوکیز"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "مواریث صرف وہ فعلی کوکیز استعمال کرتا ہے جو آپ کا سیشن برقرار رکھتی ہیں اور فارموں کی حفاظت کرتی ہیں (ایک سیشن کوکی اور ایک CSRF کوکی)۔ یہ کوئی اشتہاری کوکیز سیٹ نہیں کرتا۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "پیمائش اور ہوسٹنگ"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "Cloudflare اس سائٹ کو فراہم کرتا ہے۔ وہ Cloudflare Web Analytics بھی چلاتا ہے، جو ایج پر ایک کوکی سے پاک بیکن ہے اور مجموعی صفحہ مشاہدات کا ڈیٹا جمع کرتا ہے، جیسے صفحے کا پتہ، ریفرر، براؤزر اور ملک، بغیر ذاتی شناخت کنندگان کے۔ مواریث Google Analytics استعمال نہیں کرتا اور اس کے کوئی اشتہاری شراکت دار نہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "سپورٹ ٹکٹس"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "جب آپ رابطہ صفحے سے ہمیں لکھتے ہیں تو ہم آپ کا پیغام، آپ کا ای میل ایڈریس اور اپنے جوابات ایک ٹکٹ میں رکھتے ہیں۔ ٹکٹ کی ای میلز ہمارے ای میل فراہم کنندہ Brevo کے ذریعے جاتی ہیں۔ ہم بند ٹکٹ کو اس کے بند ہونے کے 12 ماہ بعد حذف کر دیتے ہیں۔ آپ اسے پہلے حذف کروانے کی درخواست رابطہ صفحے سے یا ٹکٹ کی ای میل کا جواب دے کر کر سکتے ہیں۔ ٹکٹ کے ای میل ایڈریس سے درخواست کی تصدیق ہونے پر ہم 30 دن کے اندر ایسا کرتے ہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "API اور AI اسسٹنٹس"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "کوئی پروگرام یا AI اسسٹنٹ حصوں کے حساب کے لیے کسی خاندان کی تفصیلات مواریث کو بھیج سکتا ہے۔ درخواست میں دیے گئے نام صرف اسی جواب میں افراد کی نشاندہی کے لیے استعمال ہوتے ہیں اور محفوظ نہیں کیے جاتے۔ اگر آپ AI اسسٹنٹ استعمال کرتے ہیں تو اس کا فراہم کنندہ آپ کی گفتگو کو اپنی پالیسی کے مطابق سنبھالتا ہے۔"
          ]
        },
        {
          "kind": "ul",
          "items": [
            [
              "پہلے سے بھرے ہوئے لنک: جواب کے ساتھ عام طور پر ایک نجی لنک آتا ہے جو اسی خاندان کو مواریث میں کھولتا ہے۔ اس لنک کے لیے ہم درخواست کی خاندانی تفصیلات، رقوم اور حساب کی ترتیبات ناموں کے بغیر محفوظ کرتے ہیں۔ لنک صرف ایک بار کام کرتا ہے اور 7 دن بعد ختم ہو جاتا ہے۔ لنک استعمال ہونے پر ہم یہ تفصیلات حذف کر دیتے ہیں، اور استعمال نہ ہو تو اس کے ختم ہونے کے بعد روزانہ کی صفائی میں۔"
            ],
            [
              "فی گھنٹہ حد: درخواستیں گننے کے لیے ہم IP پتے یا API کلید کی ایک کوڈ شدہ شکل تھوڑی دیر کے لیے رکھتے ہیں۔ روزانہ کی صفائی اسے حذف کر دیتی ہے۔"
            ],
            [
              "API کلیدیں: ہر کلید کے لیے ہم اس کے حامل کا نام اور رابطہ، کوٹا اور ہر ماہ کے حسابات کی تعداد محفوظ کرتے ہیں۔ ماہانہ تعداد ہم 24 ماہ تک رکھتے ہیں۔ خود کلید صرف کوڈ شدہ شکل میں محفوظ ہوتی ہے۔ کلید کا حامل اسی رابطے سے یا ٹکٹ کے ای میل ایڈریس سے لکھ کر نام اور رابطہ مٹانے کی درخواست کر سکتا ہے۔ ہم 30 دن کے اندر ایسا کرتے ہیں، اور کلید کام کرنا بند کر دیتی ہے۔ کلید کا ریکارڈ اور اس کی ماہانہ تعداد نام اور رابطے کے بغیر باقی رہتی ہے۔"
            ]
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "بیک اپ"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "جو معلومات ہم حذف کر چکے ہیں وہ ہمارے خفیہ کردہ بیک اپ میں زیادہ سے زیادہ تقریباً 6 ماہ تک باقی رہ سکتی ہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "ان خاندانوں کے حقوق جن کی معلومات درج کی جاتی ہیں"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "وہ لوگ جن کی خاندانی معلومات کسی کیس میں آتی ہیں، بشمول مرحوم کی معلومات، پوچھ سکتے ہیں کہ ان کے بارے میں کیا رکھا گیا ہے اور اسے درست یا حذف کروانے کی درخواست کر سکتے ہیں۔ ایسی درخواست بھیجنے کا مخصوص طریقہ ابھی طے نہیں ہوا۔ اسے اس صفحے پر شائع کیا جائے گا۔ تب تک آپ رابطہ صفحے سے ہمیں لکھ سکتے ہیں۔"
          ]
        },
        {
          "kind": "h2",
          "parts": [
            "اس پالیسی میں تبدیلیاں"
          ]
        },
        {
          "kind": "p",
          "parts": [
            "ہم اس پالیسی میں تبدیلی کر سکتے ہیں۔ موجودہ ورژن ہمیشہ وہی ہے جو اس صفحے پر ہے۔"
          ]
        }
      ]
    },
  },
  hi: {
    landing: {
      metaTitle: "मवारीस (Mawareeth): चार सुन्नी मसलकों के लिए इस्लामी विरासत कैलकुलेटर",
      metaDescription: "हनफ़ी, मालिकी, शाफ़ई और हंबली मसलक के अनुसार इस्लामी विरासत के हिस्से चरण-दर-चरण निकालें। क्रमिक मृत्युओं को सँभालता है, प्रमाण दिखाता है और नियमों का हवाला देता है। खाते की ज़रूरत नहीं।",
      eyebrow: "इस्लामी विरासत कैलकुलेटर",
      heading: "हर वारिस का हिस्सा निकालें, और ठीक-ठीक देखें कि क्यों",
      lede: "मवारीस हनफ़ी, मालिकी, शाफ़ई या हंबली मसलक के अनुसार संपत्ति का बँटवारा करता है और हर चरण उस नियम के साथ दिखाता है जिस पर वह टिका है।",
      cta: "अभी केस शुरू करें",
      secondary: "देखें यह कैसे काम करता है",
      note: "खाते की ज़रूरत नहीं। अपने केस सहेजने और साझा करने के लिए ही खाता बनाएँ।",
      howHeading: "यह कैसे काम करता है",
      steps: [
        {
          title: "परिवार का ब्योरा दें",
          body: "मृतक, संपत्ति और जीवित रिश्तेदारों की जानकारी भरें।",
        },
        {
          title: "मसलकों की तुलना करें",
          body: "मवारीस केस की गणना चारों सुन्नी मसलकों के अनुसार करता है। यदि वे सहमत हों तो एक परिणाम मिलता है; यदि अलग हों तो वह बताता है कि कैसे और आपसे चुनने को कहता है।",
        },
        {
          title: "प्रमाण पढ़ें",
          body: "हर वारिस का हिस्सा उसके पीछे के चरणों और हवालों के साथ पाएँ, और ड्राफ़्ट PDF रिपोर्ट डाउनलोड करें।",
        },
      ],
      coverageHeading: "मवारीस क्या-क्या सँभालता है",
      coverage: [
        {
          title: "चार सुन्नी मसलक",
          body: "हनफ़ी, मालिकी, शाफ़ई और हंबली।",
        },
        {
          title: "क्रमिक मृत्युएँ",
          body: "संपत्ति बँटने से पहले गुज़र चुके वारिस को दर्ज करें, और उसका हिस्सा उसके अपने वारिसों को चला जाता है।",
        },
        {
          title: "चरण-दर-चरण प्रमाण",
          body: "हर हिस्से के साथ वे चरण आते हैं जिनसे वह निकला, और हर चरण पर दिया गया नियम।",
        },
        {
          title: "ड्राफ़्ट PDF रिपोर्ट",
          body: "केस और उसके परिणामों की ड्राफ़्ट रिपोर्ट डाउनलोड करें।",
        },
        {
          title: "सहेजें और साझा करें",
          body: "खाते के साथ अपने केस सहेजें और उन्हें लिंक, ईमेल निमंत्रण या व्हाट्सऐप से साझा करें।",
        },
      ],
      disclaimerHeading: "फ़तवा नहीं, कानूनी सलाह नहीं",
      disclaimer: "मवारीस एक गणना-सहायक है। इसके परिणाम फ़तवा नहीं हैं और कानूनी सलाह भी नहीं हैं। संपत्ति बाँटने से पहले किसी योग्य विद्वान या वकील से परिणाम की जाँच करवाएँ। जहाँ मसलकों में मतभेद हो या इंजन फ़ैसला न कर सके, वह यही बताता है और कोई हिस्सा नहीं दिखाता।",
      finalHeading: "गणना के लिए तैयार हैं?",
      finalBody: "इसमें कुछ ही मिनट लगते हैं और खाते की ज़रूरत नहीं है।",
    },
    about: {
      metaTitle: "मवारीस के बारे में",
      metaDescription: "मवारीस एक निःशुल्क, ओपन-सोर्स, गैर-लाभकारी इस्लामी विरासत कैलकुलेटर है, जो 2008 से ऑनलाइन है। जानें कि यह क्या करता है, क्या नहीं करता और आप योगदान कैसे दे सकते हैं।",
      history: [
        "Mawareeth.com पहली बार 2008 में शुरू हुआ, जब ऐसे विरासत-वितरण सॉफ़्टवेयर की साफ़ और ज़ोरदार ज़रूरत थी जो विरासत के कानून और अदालतों की अपेक्षाओं के अनुरूप गणना रिपोर्टें तैयार करे।",
        "Mawareeth.com इसलिए शुरू किया गया कि विरासत के बारे में सीखना आसान हो और लोग अपनी गणना खुद कर सकें, जिससे उनका समय और पैसा बचे।",
        "आज मवारीस केस में आपका चरण-दर-चरण मार्गदर्शन करता है, चारों सुन्नी मसलकों की तुलना करता है और हर हिस्से की व्याख्या करता है।",
      ],
      todayHeading: "मवारीस आज क्या करता है",
      todayItems: [
        "अरबी, अंग्रेज़ी, फ़्रेंच, उर्दू या हिन्दी में केस के दौरान आपका मार्गदर्शन करता है, खाते के बिना।",
        "हनफ़ी, मालिकी, शाफ़ई और हंबली मसलकों की तुलना करता है: सहमत हों तो एक परिणाम, अलग हों तो चुनाव।",
        "क्रमिक मृत्युओं को सँभालता है।",
        "गणना का हर चरण उसके हवालों और विद्वानों की विरासत तालिका के साथ दिखाता है।",
        "ड्राफ़्ट PDF रिपोर्ट बनाता है; संपत्ति की रकम वैकल्पिक है।",
        "केस को खाते में सहेजने और लिंक, ईमेल या व्हाट्सऐप से साझा करने देता है।",
      ],
      limitsHeading: "यह क्या नहीं करता",
      limitsBody: "मवारीस फ़तवा या कानूनी सलाह नहीं देता। जब मसलकों में मतभेद हो, तो वह बताता है कि कैसे और आपसे चुनने को कहता है; जब कोई परिवार इंजन के फ़ैसला कर पाने की सीमा से बाहर हो, तो वह अंदाज़ा लगाने के बजाय यही बता देता है।",
      heading: "हमारे बारे में",
      promiseHeading: "हमारा वादा",
      promiseBody: "हम वादा करते हैं कि सटीकता, स्पष्टता और सरलता के साथ सबसे अच्छे गणना-परिणाम देंगे, जिसकी बराबरी कहीं और नहीं है। हमारा लक्ष्य अपने समुदाय को वह सर्वश्रेष्ठ सेवा देना है जिसके वे हक़दार हैं, उनकी ज़रूरतों पर ध्यान देते हुए और उनका जवाब देते हुए।",
      contributeHeading: "योगदान",
      contributeBody: "आप जो भी योगदान देना चाहें, हम उसका स्वागत करते हैं। यह परियोजना ओपन-सोर्स और गैर-लाभकारी है। सोर्स कोड में योगदान के लिए कृपया यहाँ जाएँ",
      githubLabel: "GitHub रिपॉज़िटरी।",
    },
    faq: {
      heading: "अक्सर पूछे जाने वाले सवाल",
      items: [
        {
          q: "मवारीस क्या है?",
          a: "मवारीस एक निःशुल्क वेब टूल है जो हनफ़ी, मालिकी, शाफ़ई और हंबली मसलक के अनुसार इस्लामी विरासत के हिस्से निकालता है और गणना का हर चरण दिखाता है।",
        },
        {
          q: "यह कौन-से मसलकों को समर्थन देता है?",
          a: "चारों सुन्नी मसलक: हनफ़ी, मालिकी, शाफ़ई और हंबली। जब वे किसी परिवार के लिए एक ही परिणाम दें तो आपको एक परिणाम दिखता है; जब अलग हों तो आप मसलक चुनते हैं और हिस्से उसके नियमों के अनुसार निकलते हैं।",
        },
        {
          q: "क्या मुझे खाता चाहिए?",
          a: "नहीं। आप खाते के बिना केस दर्ज कर सकते हैं, परिणाम पढ़ सकते हैं और ड्राफ़्ट PDF रिपोर्ट डाउनलोड कर सकते हैं। खाता केवल केस सहेजने और साझा करने के लिए चाहिए।",
        },
        {
          q: "क्या यह क्रमिक मृत्युओं को सँभालता है?",
          a: "हाँ। यदि कोई वारिस संपत्ति बँटने से पहले गुज़र जाए, तो उसकी मृत्यु दर्ज करें और उसके वारिस जोड़ें: उसका हिस्सा निकाला जाता है और उसके वारिसों को चला जाता है।",
        },
        {
          q: "मैं कैसे जाँचूँ कि परिणाम सही है?",
          a: "हर हिस्से के साथ चरण-दर-चरण प्रमाण और उसमें दिए गए नियम आते हैं, ताकि आप खुद उसे परख सकें या किसी योग्य विद्वान के पास ले जा सकें।",
        },
        {
          q: "क्या परिणाम फ़तवा या कानूनी सलाह है?",
          a: "नहीं। मवारीस एक गणना-सहायक है, फ़तवा या कानूनी सलाह नहीं। बाध्यकारी निर्णय के लिए किसी योग्य विद्वान, अदालत या वकील से परामर्श करें।",
        },
        {
          q: "क्या मैं केस सहेज या साझा कर सकता/सकती हूँ?",
          a: "हाँ, खाते के साथ। आपके केस \"मेरे सहेजे हुए केस\" में रखे जाते हैं और आप उन्हें लिंक, ईमेल निमंत्रण या व्हाट्सऐप से साझा कर सकते हैं।",
        },
      ],
    },
    api: {
      metaTitle: "API और MCP: मवारीस",
      metaDescription: "मवारीस का API और MCP सर्वर कैसे इस्तेमाल करें: URL से सेटअप, अनुरोधों के उदाहरण, मुफ़्त सीमा, शर्तें और API कुंजी का अनुरोध।",
      heading: "API और MCP",
      intro: "प्रोग्राम और AI सहायक उसी इंजन से विरासत के हिस्से निकाल सकते हैं जो यह साइट इस्तेमाल करती है। खाते की ज़रूरत नहीं है।",
      openapiHeading: "OpenAPI दस्तावेज़",
      openapiBody: "OpenAPI दस्तावेज़ हर एंडपॉइंट, फ़ील्ड और कोड का वर्णन करता है। इसे खोलना एक अनुरोध गिना जाता है।",
      openapiLink: "OpenAPI दस्तावेज़ खोलें",
      mcpHeading: "MCP से सहायक जोड़ें",
      mcpBody: "यह पता अपने सहायक या क्लाइंट में रिमोट MCP सर्वर के रूप में जोड़ें। साइन इन की ज़रूरत नहीं है।",
      mcpUrlLabel: "MCP सर्वर का पता",
      mcpProtocol: "ट्रांसपोर्ट: Streamable HTTP। केवल प्रोटोकॉल संस्करण {revision}।",
      mcpToolsIntro: "सर्वर तीन टूल देता है:",
      toolCalculate: "परिवार के हिस्सों की गणना करता है",
      toolRelationships: "रिश्तों के कोड बताता है",
      toolBases: "वे मसलक और देशों के क़ानून बताता है जिनके अनुसार गणना हो सकती है",
      mcpKeyBody: "API कुंजी वैकल्पिक है। इस्तेमाल करने के लिए यह हेडर भेजें:",
      keyHeaderLabel: "API कुंजी का हेडर",
      examplesHeading: "अनुरोधों के उदाहरण",
      exampleCalculate: "परिवार की गणना करें",
      exampleRelationships: "रिश्तों के कोड देखें",
      exampleMcp: "MCP टूल देखें",
      limitHeading: "मुफ़्त सीमा",
      limitValue: "हर IP पते के लिए प्रति घंटा {limit} अनुरोध, जो API और MCP सर्वर में साझा हैं।",
      limitUnknown: "संख्या लोड नहीं हो सकी।",
      termsHeading: "उपयोग की शर्तें",
      terms: ["मुफ़्त सीमा के भीतर उपयोग मुफ़्त है, व्यावसायिक उपयोग सहित।", "सीमा से ऊपर उपयोग के लिए भुगतान वाली API कुंजी चाहिए।", "आपके क्लाइंट को हर परिणाम का अस्वीकरण दिखाना और स्रोत के रूप में मवारीस का नाम देना ज़रूरी है।", "कीमतें अनुरोध पर बताई जाती हैं और यहाँ नहीं दिखाई जातीं।"],
      keyHeading: "API कुंजियाँ",
      keyBody: "हर कुंजी का अपना प्रति घंटा कोटा होता है, जो API और MCP सर्वर में साझा है। इसे {header} के रूप में भेजें। रद्द की गई कुंजी {status} त्रुटि के साथ अस्वीकार होती है।",
      keyHow: "कुंजी माँगने के लिए संपर्क पृष्ठ पर «API पहुँच» विषय के साथ टिकट खोलें।",
      copy: "कॉपी करें",
      copyName: "कॉपी करें: {name}",
      copied: "कॉपी हो गया।",
      copyFailed: "कॉपी नहीं हो सका। टेक्स्ट चुनकर खुद कॉपी करें।",
    },
    terms: {
      title: "नियम और शर्तें",
      metaDescription: "मवारीस के इस्तेमाल के नियम: चार सुन्नी मसलकों के लिए एक निःशुल्क गणना-सहायक, जिसका ओपन-सोर्स कोड AGPL-3.0 के तहत है।",
      blocks: [
        {
          kind: "p",
          parts: [
            "ये नियम बताते हैं कि मवारीस का इस्तेमाल कैसे किया जा सकता है। यह एक ड्राफ़्ट है जिसकी समीक्षा मालिक ने अभी नहीं की है। साइट का इस्तेमाल करके आप इन्हें स्वीकार करते हैं। यदि आप इन्हें स्वीकार नहीं करते, तो कृपया इसका इस्तेमाल न करें।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "मवारीस क्या है",
          ],
        },
        {
          kind: "p",
          parts: [
            "मवारीस चार सुन्नी मसलकों के अनुसार इस्लामी विरासत के लिए एक गणना-सहायक है। यह फ़तवा नहीं है और कानूनी सलाह भी नहीं है। किसी भी परिणाम पर भरोसा करने से पहले उसकी पुष्टि किसी योग्य विद्वान या अदालत से करवाएँ।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "इस्तेमाल निःशुल्क है",
          ],
        },
        {
          kind: "p",
          parts: [
            "मवारीस के इस्तेमाल का कोई शुल्क नहीं है।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "लाइसेंस",
          ],
        },
        {
          kind: "p",
          parts: [
            "मवारीस का सोर्स कोड AGPL-3.0 लाइसेंस के तहत है। आप इसे यहाँ पढ़ सकते हैं: ",
            {
              href: "https://github.com/asamawi/mawareeth",
              text: "https://github.com/asamawi/mawareeth",
            },
            "। आप AGPL की शर्तों के तहत इसका इस्तेमाल, अध्ययन, संशोधन और पुनर्वितरण कर सकते हैं।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "कोई वारंटी नहीं",
          ],
        },
        {
          kind: "p",
          parts: [
            "मवारीस जैसा है वैसा ही, बिना किसी वारंटी के उपलब्ध कराया जाता है। परिणाम गलत हो सकते हैं, जैसे आपके भरे डेटा में गलती या सॉफ़्टवेयर में गलती के कारण। किसी परिणाम पर भरोसा करने से होने वाले नुकसान के लिए हम ज़िम्मेदार नहीं हैं।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "खाते",
          ],
        },
        {
          kind: "p",
          parts: [
            "केस शुरू करने के लिए आपको खाते की ज़रूरत नहीं है। यदि आप खाता बनाते हैं, तो अपना पासवर्ड सुरक्षित रखें। परिवार की वही जानकारी भरें जिसे साझा करने का आपको अधिकार है।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "स्वीकार्य उपयोग",
          ],
        },
        {
          kind: "p",
          parts: [
            "कृपया सेवा का दुरुपयोग न करें और उस पर बोझ न डालें, जैसे स्वचालित या अत्यधिक अनुरोधों से, और दूसरे लोगों के डेटा तक पहुँचने की कोशिश न करें।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "अनुवाद और बीटा स्थिति",
          ],
        },
        {
          kind: "p",
          parts: [
            "अंग्रेज़ी, अरबी, फ़्रेंच, उर्दू और हिन्दी के पाठ एक-दूसरे से अलग हो सकते हैं। मवारीस एक गणना-सहायक है और इसका कानून और अनुवाद अभी बीटा में हैं।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "इन नियमों में बदलाव",
          ],
        },
        {
          kind: "p",
          parts: [
            "हम इन नियमों में बदलाव कर सकते हैं। मौजूदा संस्करण हमेशा वही है जो इस पेज पर है।",
          ],
        },
      ],
    },
    privacy: {
      title: "गोपनीयता नीति",
      metaDescription: "मवारीस केस, खातों, सहायता टिकटों और API के इस्तेमाल के बारे में क्या रखता है, कितने समय तक, और कौन उसे प्रोसेस करता है।",
      blocks: [
        {
          kind: "p",
          parts: [
            "यह पेज बताता है कि मवारीस आज जानकारी का क्या करता है। यह एक ड्राफ़्ट है जिसकी समीक्षा मालिक ने अभी नहीं की है।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "खाते के बिना शुरू किए गए केस",
          ],
        },
        {
          kind: "p",
          parts: [
            "खाते के बिना शुरू किया गया केस आपके सर्वर सेशन में रखा जाता है, किसी खाते में नहीं। आखिरी बदलाव के 24 घंटे बाद उसकी अवधि समाप्त हो जाती है।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "खाते और साइन-इन",
          ],
        },
        {
          kind: "p",
          parts: [
            "आप ईमेल पते और पासवर्ड से खाता बना सकते हैं, या फ़ेसबुक या लिंक्डइन से साइन इन कर सकते हैं। आपका खाता चलाने के लिए ज़रूरी ब्योरा हम रखते हैं।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "सहेजे गए केस और परिवार की जानकारी",
          ],
        },
        {
          kind: "p",
          parts: [
            "सहेजे गए केस में वह पारिवारिक ब्योरा होता है जो आप भरते हैं, जिसमें मृतक और वारिसों की जानकारी शामिल है। कृपया वही जानकारी भरें जिसे साझा करने का आपको अधिकार है। फ़िलहाल \"मेरे केस\" में आप सहेजा हुआ केस खोल सकते हैं, उसका नाम बदल सकते हैं और उसे साझा कर सकते हैं, पर उसे हटाने की सुविधा नहीं है।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "साझा करना",
          ],
        },
        {
          kind: "ul",
          items: [
            [
              "साझा लिंक 30 दिन बाद समाप्त हो जाता है और आप उससे पहले उसे वापस ले सकते हैं।",
            ],
            [
              "ईमेल निमंत्रण हमारे ईमेल प्रदाता Brevo के ज़रिए भेजा जाता है और 30 दिन बाद समाप्त हो जाता है।",
            ],
            [
              "व्हाट्सऐप: मवारीस आपके डिवाइस पर व्हाट्सऐप खोलता है, ऐसे संदेश के साथ जिसमें ड्राफ़्ट की सूचना और आपका निजी लिंक होता है। भेजना है या नहीं, यह आप तय करते हैं। मवारीस उसे आपके लिए नहीं भेजता।",
            ],
          ],
        },
        {
          kind: "h2",
          parts: [
            "कुकीज़",
          ],
        },
        {
          kind: "p",
          parts: [
            "मवारीस केवल वही कार्यात्मक कुकीज़ इस्तेमाल करता है जो आपका सेशन बनाए रखती हैं और फ़ॉर्मों की सुरक्षा करती हैं (एक सेशन कुकी और एक CSRF कुकी)। यह कोई विज्ञापन कुकी नहीं लगाता।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "मापन और होस्टिंग",
          ],
        },
        {
          kind: "p",
          parts: [
            "यह साइट Cloudflare से चलती है। वही Cloudflare Web Analytics भी चलाता है, जो एज पर एक कुकी-रहित बीकन है और पेज का पता, रेफ़रर, ब्राउज़र और देश जैसा समग्र पेज-व्यू डेटा बिना किसी व्यक्तिगत पहचान के इकट्ठा करता है। मवारीस Google Analytics का इस्तेमाल नहीं करता और उसका कोई विज्ञापन साझेदार नहीं है।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "सहायता टिकट",
          ],
        },
        {
          kind: "p",
          parts: [
            "जब आप संपर्क पृष्ठ से हमें लिखते हैं, तो हम आपका संदेश, आपका ईमेल पता और अपने जवाब एक टिकट में रखते हैं। टिकट के ईमेल हमारे ईमेल प्रदाता Brevo के ज़रिए जाते हैं। बंद टिकट को हम उसके बंद होने के 12 महीने बाद हटा देते हैं। आप उसे पहले हटाने का अनुरोध संपर्क पृष्ठ से या टिकट के ईमेल का जवाब देकर कर सकते हैं। टिकट के ईमेल पते से अनुरोध की पुष्टि होने पर हम 30 दिन के भीतर ऐसा करते हैं।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "API और AI सहायक",
          ],
        },
        {
          kind: "p",
          parts: [
            "कोई प्रोग्राम या AI सहायक हिस्सों की गणना के लिए किसी परिवार का ब्योरा मवारीस को भेज सकता है। अनुरोध में दिए गए नाम केवल उसी जवाब में लोगों की पहचान के लिए इस्तेमाल होते हैं और रखे नहीं जाते। अगर आप AI सहायक इस्तेमाल करते हैं, तो उसका प्रदाता आपकी बातचीत को अपनी नीति के अनुसार संभालता है।",
          ],
        },
        {
          kind: "ul",
          items: [
            [
              "पहले से भरे लिंक: जवाब के साथ आम तौर पर एक निजी लिंक आता है जो उसी परिवार को मवारीस में खोलता है। इस लिंक के लिए हम अनुरोध का पारिवारिक ब्योरा, रकम और गणना की सेटिंग बिना नामों के रखते हैं। लिंक केवल एक बार काम करता है और 7 दिन बाद समाप्त हो जाता है। लिंक इस्तेमाल होने पर हम यह ब्योरा हटा देते हैं; इस्तेमाल न हो, तो समाप्त होने के बाद रोज़ की सफ़ाई में हटाते हैं।",
            ],
            [
              "प्रति घंटा सीमा: अनुरोध गिनने के लिए हम IP पते या API कुंजी का एक कोडित रूप थोड़े समय के लिए रखते हैं। रोज़ की सफ़ाई उसे हटा देती है।",
            ],
            [
              "API कुंजियाँ: हर कुंजी के लिए हम उसके धारक का नाम और संपर्क, कोटा और हर महीने की गणनाओं की संख्या रखते हैं। मासिक संख्याएँ हम 24 महीने तक रखते हैं। कुंजी खुद केवल कोडित रूप में रखी जाती है। धारक उसी संपर्क से या टिकट के ईमेल पते से लिखकर नाम और संपर्क मिटाने का अनुरोध कर सकता है। हम 30 दिन के भीतर ऐसा करते हैं, और कुंजी काम करना बंद कर देती है। कुंजी का रिकॉर्ड और उसकी मासिक संख्याएँ नाम और संपर्क के बिना बनी रहती हैं।",
            ],
          ],
        },
        {
          kind: "h2",
          parts: [
            "बैकअप",
          ],
        },
        {
          kind: "p",
          parts: [
            "जो जानकारी हम हटा चुके हैं, वह हमारे एन्क्रिप्ट किए गए बैकअप में ज़्यादा से ज़्यादा लगभग 6 महीने तक रह सकती है।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "उन परिवारों के अधिकार जिनकी जानकारी भरी जाती है",
          ],
        },
        {
          kind: "p",
          parts: [
            "जिन लोगों के परिवार की जानकारी किसी केस में आती है, जिसमें मृतक की जानकारी भी शामिल है, वे पूछ सकते हैं कि उनके बारे में क्या रखा गया है और उसे सुधारने या हटाने को कह सकते हैं। ऐसा अनुरोध भेजने का कोई विशेष तरीका अभी तय नहीं हुआ है। वह इसी पेज पर प्रकाशित किया जाएगा। तब तक आप संपर्क पृष्ठ से हमें लिख सकते हैं।",
          ],
        },
        {
          kind: "h2",
          parts: [
            "इस नीति में बदलाव",
          ],
        },
        {
          kind: "p",
          parts: [
            "हम इस नीति में बदलाव कर सकते हैं। मौजूदा संस्करण हमेशा वही है जो इस पेज पर है।",
          ],
        },
      ],
    },
  },
  id: {
    landing: {
      "metaTitle": "Mawareeth: kalkulator waris Islam untuk keempat mazhab Sunni",
      "metaDescription": "Hitung bagian waris Islam langkah demi langkah menurut Mazhab Hanafi, Maliki, Syafi'i dan Hanbali. Menangani kematian berturut-turut, menampilkan pembuktian dan mengutip aturannya. Tanpa akun.",
      "eyebrow": "Kalkulator waris Islam",
      "heading": "Hitung bagian setiap ahli waris, dan lihat dengan jelas alasannya",
      "lede": "Mawareeth membagi harta warisan menurut Mazhab Hanafi, Maliki, Syafi'i atau Hanbali dan menampilkan setiap langkah beserta aturan yang menjadi dasarnya.",
      "cta": "Mulai kasus sekarang",
      "secondary": "Lihat cara kerjanya",
      "note": "Tanpa akun. Buat akun hanya jika Anda ingin menyimpan dan membagikan kasus Anda.",
      "howHeading": "Cara kerjanya",
      "steps": [
        {
          "title": "Gambarkan keluarganya",
          "body": "Masukkan data pewaris, harta warisan dan kerabat yang masih hidup."
        },
        {
          "title": "Bandingkan mazhab",
          "body": "Mawareeth menghitung kasus ini menurut keempat mazhab Sunni. Jika hasilnya sama, Anda mendapat satu hasil; jika berbeda, Mawareeth menunjukkan perbedaannya dan meminta Anda memilih."
        },
        {
          "title": "Baca pembuktiannya",
          "body": "Lihat bagian setiap ahli waris beserta langkah dan kutipan di baliknya, lalu unduh laporan PDF draf."
        }
      ],
      "coverageHeading": "Cakupan Mawareeth",
      "coverage": [
        {
          "title": "Empat mazhab Sunni",
          "body": "Hanafi, Maliki, Syafi'i dan Hanbali."
        },
        {
          "title": "Kematian berturut-turut",
          "body": "Catat ahli waris yang meninggal sebelum harta warisan dibagi, dan bagiannya berpindah kepada ahli warisnya sendiri."
        },
        {
          "title": "Pembuktian langkah demi langkah",
          "body": "Setiap bagian disertai langkah yang menghasilkannya dan aturan yang dikutip pada tiap langkah."
        },
        {
          "title": "Laporan PDF draf",
          "body": "Unduh laporan draf tentang kasus dan hasilnya."
        },
        {
          "title": "Simpan dan bagikan",
          "body": "Dengan akun, simpan kasus Anda dan bagikan melalui tautan, undangan email atau WhatsApp."
        }
      ],
      "disclaimerHeading": "Bukan fatwa, bukan nasihat hukum",
      "disclaimer": "Mawareeth adalah alat bantu hitung. Hasilnya bukan fatwa dan bukan nasihat hukum. Sebelum membagi harta warisan, mintalah ulama yang berkompeten atau pengacara untuk memeriksa hasilnya. Jika mazhab berbeda pendapat atau mesin tidak dapat memutuskan, hal itu dinyatakan dan tidak ada bagian yang ditampilkan.",
      "finalHeading": "Siap menghitung?",
      "finalBody": "Hanya butuh beberapa menit dan tidak perlu akun."
    },
    about: {
      "metaTitle": "Tentang Mawareeth",
      "metaDescription": "Mawareeth adalah kalkulator waris Islam yang gratis, bersumber terbuka dan nirlaba, daring sejak 2008. Pelajari apa yang dilakukannya, apa yang tidak dilakukannya dan cara berkontribusi.",
      "history": [
        "Mawareeth.com pertama kali diluncurkan pada tahun 2008, ketika kebutuhan akan perangkat lunak pembagian waris yang menghasilkan laporan perhitungan sesuai hukum waris dan persyaratan pengadilan sangat jelas dan kuat.",
        "Mawareeth.com dibuat untuk mempermudah belajar waris dan membantu orang menghitung sendiri, sehingga menghemat waktu dan biaya mereka.",
        "Kini Mawareeth memandu Anda melalui kasus langkah demi langkah, membandingkan keempat mazhab Sunni dan menjelaskan setiap bagian."
      ],
      "todayHeading": "Yang dilakukan Mawareeth saat ini",
      "todayItems": [
        "Memandu Anda melalui kasus dalam bahasa Arab, Inggris, Prancis, Urdu, Hindi, Indonesia atau Melayu, tanpa akun.",
        "Membandingkan Mazhab Hanafi, Maliki, Syafi'i dan Hanbali: satu hasil jika sama, dan pilihan jika berbeda.",
        "Menangani kematian berturut-turut.",
        "Menampilkan setiap langkah perhitungan beserta kutipannya dan tabel waris para ulama, serta menjelaskan bahwa wasiat wajibah di sini diberikan kepada keturunan seorang anak yang meninggal sebelum atau bersamaan dengan pewaris (KHI Pasal 209 memakai nama yang sama untuk anak angkat).",
        "Menghasilkan laporan PDF draf; jumlah harta warisan bersifat opsional.",
        "Memungkinkan Anda menyimpan kasus ke akun dan membagikannya melalui tautan, email atau WhatsApp."
      ],
      "limitsHeading": "Yang tidak dilakukannya",
      "limitsBody": "Mawareeth tidak mengeluarkan fatwa atau nasihat hukum. Jika mazhab berbeda pendapat, Mawareeth menunjukkan perbedaannya dan meminta Anda memilih; jika suatu keluarga berada di luar kemampuan mesin untuk memutuskan, hal itu dinyatakan, bukan ditebak.",
      "heading": "Tentang Kami",
      "promiseHeading": "Janji kami",
      "promiseBody": "Kami berjanji menyajikan hasil perhitungan terbaik dengan ketepatan, kejelasan dan kesederhanaan yang tidak ada tandingannya di tempat lain. Tujuan kami adalah memberikan layanan terbaik yang layak diterima komunitas kami, dengan memperhatikan dan menanggapi kebutuhan mereka.",
      "contributeHeading": "Kontribusi",
      "contributeBody": "Kami terbuka untuk setiap kontribusi yang bersedia Anda berikan. Proyek ini bersumber terbuka dan nirlaba. Untuk berkontribusi pada kode sumber, silakan kunjungi",
      "githubLabel": "Repositori GitHub."
    },
    faq: {
      "heading": "Pertanyaan yang sering diajukan",
      "items": [
        {
          "q": "Apa itu Mawareeth?",
          "a": "Mawareeth adalah alat web gratis yang menghitung bagian waris Islam menurut Mazhab Hanafi, Maliki, Syafi'i dan Hanbali serta menampilkan setiap langkah perhitungannya."
        },
        {
          "q": "Mazhab apa saja yang didukung?",
          "a": "Keempat mazhab Sunni: Hanafi, Maliki, Syafi'i dan Hanbali. Jika keempatnya memberi hasil yang sama untuk suatu keluarga, Anda melihat satu hasil; jika berbeda, Anda memilih mazhab dan bagian mengikuti aturannya."
        },
        {
          "q": "Apakah saya perlu akun?",
          "a": "Tidak. Anda dapat memasukkan kasus, membaca hasil dan mengunduh laporan PDF draf tanpa akun. Akun hanya diperlukan untuk menyimpan dan membagikan kasus."
        },
        {
          "q": "Apakah kematian berturut-turut dapat ditangani?",
          "a": "Ya. Jika seorang ahli waris meninggal sebelum harta warisan dibagi, catat kematiannya dan tambahkan ahli warisnya: bagiannya dihitung dan berpindah kepada ahli warisnya."
        },
        {
          "q": "Bagaimana saya memeriksa bahwa hasilnya benar?",
          "a": "Setiap bagian disertai pembuktian langkah demi langkah dan aturan yang dikutipnya, sehingga Anda dapat memeriksanya sendiri atau membawanya kepada ulama yang berkompeten. Wasiat wajibah di sini diberikan kepada keturunan seorang anak yang meninggal sebelum atau bersamaan dengan pewaris; di Indonesia, KHI Pasal 209 memakai nama yang sama untuk anak angkat dan orang tua angkat, tetapi Mawareeth tidak memakainya untuk itu."
        },
        {
          "q": "Apakah hasilnya fatwa atau nasihat hukum?",
          "a": "Tidak. Mawareeth adalah alat bantu hitung, bukan fatwa dan bukan nasihat hukum. Untuk putusan yang mengikat, tanyakan kepada ulama yang berkompeten, pengadilan atau pengacara."
        },
        {
          "q": "Bisakah saya menyimpan atau membagikan kasus?",
          "a": "Bisa, dengan akun. Kasus Anda disimpan di “Kasus tersimpan saya” dan dapat dibagikan melalui tautan, undangan email atau WhatsApp."
        }
      ]
    },
    api: {
      metaTitle: "API dan MCP: Mawareeth",
      metaDescription: "Cara memakai API dan server MCP Mawareeth: penyiapan lewat URL, contoh permintaan, batas gratis, ketentuan, dan cara meminta kunci API.",
      heading: "API dan MCP",
      intro: "Program dan asisten AI dapat menghitung bagian waris dengan mesin yang sama seperti situs ini. Tidak perlu akun.",
      openapiHeading: "Dokumen OpenAPI",
      openapiBody: "Dokumen OpenAPI menjelaskan setiap endpoint, kolom, dan kode. Membukanya dihitung sebagai satu permintaan.",
      openapiLink: "Buka dokumen OpenAPI",
      mcpHeading: "Hubungkan asisten dengan MCP",
      mcpBody: "Tambahkan alamat ini sebagai server MCP jarak jauh di asisten atau klien Anda. Tidak perlu masuk.",
      mcpUrlLabel: "Alamat server MCP",
      mcpProtocol: "Transport: Streamable HTTP. Hanya revisi protokol {revision}.",
      mcpToolsIntro: "Server menyediakan tiga alat:",
      toolCalculate: "menghitung bagian sebuah keluarga",
      toolRelationships: "menampilkan kode hubungan keluarga",
      toolBases: "menampilkan mazhab dan hukum negara yang dapat dipakai untuk menghitung",
      mcpKeyBody: "Kunci API bersifat opsional. Untuk memakainya, kirim header ini:",
      keyHeaderLabel: "Header kunci API",
      examplesHeading: "Contoh permintaan",
      exampleCalculate: "Hitung sebuah keluarga",
      exampleRelationships: "Tampilkan kode hubungan keluarga",
      exampleMcp: "Tampilkan alat MCP",
      limitHeading: "Batas gratis",
      limitValue: "{limit} permintaan per jam untuk setiap alamat IP, dipakai bersama oleh API dan server MCP.",
      limitUnknown: "Angkanya tidak dapat dimuat.",
      termsHeading: "Ketentuan penggunaan",
      terms: ["Penggunaan gratis dalam batas gratis, termasuk penggunaan komersial.", "Di atas batas itu, Anda memerlukan kunci API berbayar.", "Klien Anda wajib menampilkan sanggahan pada setiap hasil dan menyebut Mawareeth sebagai sumber.", "Harga diberikan atas permintaan dan tidak ditampilkan di sini."],
      keyHeading: "Kunci API",
      keyBody: "Setiap kunci memiliki kuota per jam sendiri, dipakai bersama oleh API dan server MCP. Kirimkan sebagai {header}. Kunci yang dicabut ditolak dengan galat {status}.",
      keyHow: "Untuk meminta kunci, buka Tiket di halaman Kontak dengan topik “Akses API”.",
      copy: "Salin",
      copyName: "Salin: {name}",
      copied: "Tersalin.",
      copyFailed: "Tidak dapat menyalin. Pilih teksnya dan salin sendiri.",
    },
    terms: {
      "title": "Syarat dan Ketentuan",
      "metaDescription": "Syarat penggunaan Mawareeth: alat bantu hitung gratis untuk keempat mazhab Sunni, dengan kode sumber terbuka di bawah AGPL-3.0.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "Syarat ini menjelaskan cara Mawareeth boleh digunakan. Syarat ini adalah draf yang belum ditinjau oleh pemilik. Dengan menggunakan situs ini, Anda menyetujuinya. Jika Anda tidak menyetujuinya, mohon jangan menggunakannya."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Apa itu Mawareeth"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth adalah alat bantu hitung waris Islam menurut keempat mazhab Sunni. Mawareeth bukan fatwa dan bukan nasihat hukum. Mohon pastikan setiap hasil kepada ulama yang berkompeten atau pengadilan sebelum Anda mengandalkannya."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Penggunaan gratis"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Menggunakan Mawareeth tidak dipungut biaya."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Lisensi"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Kode sumber Mawareeth dilisensikan di bawah AGPL-3.0. Anda dapat membacanya di ",
          {
            "href": "https://github.com/asamawi/mawareeth",
            "text": "https://github.com/asamawi/mawareeth"
          },
          ". Anda boleh menggunakan, mempelajari, mengubah dan menyebarkannya kembali sesuai ketentuan AGPL."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Tanpa jaminan"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth disediakan apa adanya, tanpa jaminan apa pun. Hasil dapat salah, misalnya karena kesalahan pada data yang Anda masukkan atau kesalahan pada perangkat lunak. Kami tidak bertanggung jawab atas kerugian yang timbul karena mengandalkan suatu hasil."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Akun"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Anda tidak memerlukan akun untuk memulai Kasus. Jika Anda membuatnya, jaga kata sandi Anda. Masukkan hanya informasi keluarga yang berhak Anda bagikan."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Penggunaan yang dapat diterima"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mohon jangan menyalahgunakan layanan atau membebaninya secara berlebihan, misalnya dengan permintaan otomatis atau berlebihan, dan jangan mencoba mengakses data orang lain."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Terjemahan dan status Beta"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Teks bahasa Inggris, Arab, Prancis, Urdu, Hindi, Indonesia dan Melayu dapat berbeda satu sama lain. Mawareeth adalah alat bantu hitung dan hukum serta terjemahannya masih dalam Beta."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Perubahan pada syarat ini"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Kami dapat mengubah syarat ini. Versi yang berlaku selalu versi yang ada di halaman ini."
        ]
      }
    ]
    },
    privacy: {
      "title": "Kebijakan Privasi",
      "metaDescription": "Apa yang disimpan Mawareeth tentang Kasus, akun, Tiket Dukungan, dan penggunaan API, berapa lama, dan siapa yang memprosesnya.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "Halaman ini menjelaskan apa yang dilakukan Mawareeth terhadap informasi saat ini. Halaman ini adalah draf yang belum ditinjau oleh pemilik."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Kasus yang Anda mulai tanpa akun"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Kasus yang Anda mulai tanpa akun disimpan dalam sesi server Anda, bukan dalam akun. Kasus ini kedaluwarsa 24 jam setelah perubahan terakhir."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Akun dan proses masuk"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Anda dapat membuat akun dengan alamat email dan kata sandi, atau masuk dengan Facebook atau LinkedIn. Kami menyimpan data yang diperlukan untuk menjalankan akun Anda."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Kasus tersimpan dan informasi keluarga"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Kasus Tersimpan berisi data keluarga yang Anda masukkan, termasuk informasi tentang pewaris dan ahli waris. Mohon masukkan hanya yang berhak Anda bagikan. Saat ini Kasus saya memungkinkan Anda membuka, mengganti nama dan membagikan Kasus Tersimpan, tetapi belum menyediakan penghapusan."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Berbagi"
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "Tautan berbagi kedaluwarsa setelah 30 hari dan Anda dapat mencabutnya sebelum itu."
          ],
          [
            "Undangan email dikirim melalui Brevo, penyedia email kami, dan kedaluwarsa setelah 30 hari."
          ],
          [
            "WhatsApp: Mawareeth membuka WhatsApp di perangkat Anda dengan pesan yang berisi pemberitahuan draf dan tautan pribadi Anda. Anda yang memilih apakah akan mengirimnya. Mawareeth tidak mengirimkannya untuk Anda."
          ]
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Kuki"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth hanya memakai kuki fungsional yang menjaga sesi Anda dan melindungi formulir (kuki sesi dan kuki CSRF). Mawareeth tidak memasang kuki iklan."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Pengukuran dan hosting"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Cloudflare melayani situs ini. Cloudflare juga menjalankan Cloudflare Web Analytics, suar tanpa kuki di sisi tepi yang mengumpulkan data kunjungan halaman secara agregat, seperti alamat halaman, perujuk, peramban dan negara, tanpa pengenal pribadi. Mawareeth tidak memakai Google Analytics dan tidak memiliki mitra iklan."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Tiket Dukungan"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Ketika Anda menulis kepada kami melalui halaman Kontak, kami menyimpan pesan Anda, alamat email Anda, dan balasan kami dalam sebuah Tiket. Email Tiket dikirim melalui Brevo, penyedia email kami. Kami menghapus Tiket yang ditutup 12 bulan setelah penutupannya. Anda dapat meminta penghapusan lebih awal melalui halaman Kontak atau dengan membalas email Tiket. Kami melakukannya dalam 30 hari setelah permintaan dikonfirmasi dari alamat email Tiket."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "API dan asisten AI"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Sebuah program atau asisten AI dapat mengirim data keluarga ke Mawareeth untuk menghitung bagiannya. Nama dalam permintaan hanya dipakai untuk memberi label pada jawaban itu dan tidak disimpan. Jika Anda memakai asisten AI, penyedianya menangani percakapan Anda menurut kebijakannya sendiri."
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "Tautan terisi otomatis: jawaban biasanya disertai tautan pribadi yang membuka keluarga yang sama di Mawareeth. Untuk tautan ini kami menyimpan data keluarga, jumlah uang, dan pengaturan perhitungan dari permintaan, tanpa nama. Tautan berfungsi sekali dan kedaluwarsa setelah 7 hari. Kami menghapus data ini ketika tautan dipakai atau, jika tidak dipakai, dalam pembersihan harian setelah tautan kedaluwarsa."
          ],
          [
            "Batas per jam: untuk menghitung permintaan, kami menyimpan bentuk terkode dari alamat IP atau kunci API untuk waktu singkat. Pembersihan harian menghapusnya."
          ],
          [
            "Kunci API: untuk setiap kunci kami menyimpan nama dan kontak pemegangnya, kuota, dan jumlah perhitungan per bulan. Jumlah bulanan kami simpan selama 24 bulan. Kunci itu sendiri hanya disimpan dalam bentuk terkode. Pemegang kunci dapat meminta kami menghapus nama dan kontak dengan menulis dari kontak tersebut atau dari alamat email Tiket. Kami melakukannya dalam 30 hari, dan kunci berhenti berfungsi. Catatan kunci dan jumlah bulanannya tetap ada, tanpa nama dan kontak."
          ]
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Cadangan"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Informasi yang sudah kami hapus dapat tetap ada dalam cadangan terenkripsi kami hingga sekitar 6 bulan."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Hak keluarga yang informasinya dimasukkan"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Orang yang informasi keluarganya muncul dalam suatu Kasus, termasuk informasi tentang pewaris, dapat menanyakan apa yang disimpan tentang mereka dan meminta agar informasi itu diperbaiki atau dihapus. Cara khusus untuk mengirim permintaan seperti itu belum ditetapkan. Cara itu akan dipublikasikan di halaman ini. Sampai saat itu, Anda dapat menulis kepada kami melalui halaman Kontak."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Perubahan pada kebijakan ini"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Kami dapat mengubah kebijakan ini. Versi yang berlaku selalu versi yang ada di halaman ini."
        ]
      }
    ]
    },
  },
  ms: {
    landing: {
      metaTitle: "Mawareeth: kalkulator pusaka Islam untuk empat mazhab Sunni",
      metaDescription: "Kira bahagian pusaka Islam langkah demi langkah mengikut mazhab Hanafi, Maliki, Syafii dan Hanbali. Mengendalikan kematian berturut-turut, menunjukkan bukti dan memetik peraturan. Tidak perlu akaun.",
      eyebrow: "Kalkulator pusaka Islam",
      heading: "Kira bahagian setiap waris, dan lihat dengan tepat sebabnya",
      lede: "Mawareeth membahagikan harta pusaka mengikut mazhab Hanafi, Maliki, Syafii atau Hanbali dan menunjukkan setiap langkah bersama peraturan yang menjadi asasnya.",
      cta: "Mulakan kes sekarang",
      secondary: "Lihat cara ia berfungsi",
      note: "Tidak perlu akaun. Buat akaun hanya untuk menyimpan dan berkongsi kes anda.",
      howHeading: "Cara ia berfungsi",
      steps: [
        {
          title: "Huraikan keluarga",
          body: "Masukkan si mati, harta pusaka dan saudara-mara yang masih hidup.",
        },
        {
          title: "Bandingkan mazhab",
          body: "Mawareeth mengira kes ini mengikut empat mazhab Sunni. Jika mazhab-mazhab itu sependapat, anda mendapat satu keputusan; jika berbeza, ia menunjukkan perbezaannya dan meminta anda memilih.",
        },
        {
          title: "Baca buktinya",
          body: "Dapatkan bahagian setiap waris bersama langkah dan petikan di sebaliknya, dan muat turun laporan PDF draf.",
        },
      ],
      coverageHeading: "Perkara yang dilindungi Mawareeth",
      coverage: [
        {
          title: "Empat mazhab Sunni",
          body: "Hanafi, Maliki, Syafii dan Hanbali.",
        },
        {
          title: "Kematian berturut-turut",
          body: "Rekodkan waris yang meninggal dunia sebelum harta pusaka dibahagikan, dan bahagiannya berpindah kepada waris mereka sendiri.",
        },
        {
          title: "Bukti langkah demi langkah",
          body: "Setiap bahagian disertakan dengan langkah yang menghasilkannya dan peraturan yang dipetik pada setiap langkah.",
        },
        {
          title: "Laporan PDF draf",
          body: "Muat turun laporan draf bagi kes itu dan keputusannya.",
        },
        {
          title: "Simpan dan kongsi",
          body: "Dengan akaun, simpan kes anda dan kongsikannya melalui pautan, jemputan e-mel atau WhatsApp.",
        },
      ],
      disclaimerHeading: "Bukan fatwa, bukan nasihat undang-undang",
      disclaimer: "Mawareeth ialah alat bantu pengiraan. Keputusannya bukan fatwa dan bukan nasihat undang-undang. Sebelum membahagikan harta pusaka, minta seorang ulama yang bertauliah atau seorang peguam menyemak keputusan itu. Jika mazhab-mazhab berbeza pendapat atau enjin tidak dapat memutuskan, ia menyatakannya dan tidak menunjukkan sebarang bahagian.",
      finalHeading: "Bersedia untuk mengira?",
      finalBody: "Ia mengambil masa beberapa minit dan tidak memerlukan akaun.",
    },
    about: {
      metaTitle: "Tentang Mawareeth",
      metaDescription: "Mawareeth ialah kalkulator pusaka Islam yang percuma, sumber terbuka dan bukan untuk keuntungan, dalam talian sejak 2008. Ketahui apa yang dilakukannya, apa yang tidak dilakukannya dan cara menyumbang.",
      history: [
        "Mawareeth.com mula dilancarkan pada tahun 2008, ketika wujud keperluan yang jelas dan kuat terhadap perisian pembahagian pusaka yang menghasilkan laporan pengiraan selaras dengan undang-undang pusaka dan keperluan mahkamah.",
        "Mawareeth.com dimulakan untuk memudahkan pembelajaran tentang pusaka dan membantu orang ramai membuat pengiraan sendiri, sekali gus menjimatkan masa dan wang mereka.",
        "Hari ini Mawareeth membimbing anda melalui sesuatu kes langkah demi langkah, membandingkan empat mazhab Sunni dan menerangkan setiap bahagian.",
      ],
      todayHeading: "Apa yang dilakukan Mawareeth hari ini",
      todayItems: [
        "Membimbing Anda melalui kes dalam bahasa Arab, Inggeris, Perancis, Urdu, Hindi, Indonesia atau Melayu, tanpa akaun.",
        "Membandingkan mazhab Hanafi, Maliki, Syafii dan Hanbali: satu keputusan apabila sependapat, satu pilihan apabila berbeza.",
        "Mengendalikan kematian berturut-turut.",
        "Menunjukkan setiap langkah pengiraan bersama petikannya dan jadual pusaka para ulama.",
        "Menghasilkan laporan PDF draf; jumlah harta pusaka adalah pilihan.",
        "Membolehkan anda menyimpan kes dalam akaun dan berkongsinya melalui pautan, e-mel atau WhatsApp.",
      ],
      limitsHeading: "Apa yang tidak dilakukannya",
      limitsBody: "Mawareeth tidak mengeluarkan fatwa atau nasihat undang-undang. Apabila mazhab-mazhab berbeza pendapat, ia menunjukkan perbezaannya dan meminta anda memilih; apabila sesebuah keluarga berada di luar perkara yang dapat diputuskan oleh enjin, ia menyatakannya dan tidak membuat andaian.",
      heading: "Tentang Kami",
      promiseHeading: "Janji kami",
      promiseBody: "Kami berjanji untuk memberikan keputusan pengiraan yang terbaik dengan ketepatan, kejelasan dan kesederhanaan yang tiada tandingannya di tempat lain. Matlamat kami ialah memberikan perkhidmatan terbaik yang layak diterima oleh komuniti kami dengan memberi perhatian dan menjawab keperluan mereka.",
      contributeHeading: "Sumbangan",
      contributeBody: "Kami terbuka kepada sebarang sumbangan yang ingin anda berikan. Projek ini bersumber terbuka dan bukan untuk keuntungan. Untuk menyumbang kepada kod sumber, sila layari",
      githubLabel: "Repositori GitHub.",
    },
    faq: {
      heading: "Soalan lazim",
      items: [
        {
          q: "Apakah Mawareeth?",
          a: "Mawareeth ialah alat web percuma yang mengira bahagian pusaka Islam mengikut mazhab Hanafi, Maliki, Syafii dan Hanbali serta menunjukkan setiap langkah pengiraan.",
        },
        {
          q: "Mazhab manakah yang disokongnya?",
          a: "Empat mazhab Sunni: Hanafi, Maliki, Syafii dan Hanbali. Apabila mazhab-mazhab itu memberikan keputusan yang sama bagi sesebuah keluarga, anda melihat satu keputusan; apabila berbeza, anda memilih mazhab dan bahagian mengikut peraturannya.",
        },
        {
          q: "Adakah saya memerlukan akaun?",
          a: "Tidak. Anda boleh memasukkan kes, membaca keputusan dan memuat turun laporan PDF draf tanpa akaun. Akaun hanya diperlukan untuk menyimpan dan berkongsi kes.",
        },
        {
          q: "Adakah ia mengendalikan kematian berturut-turut?",
          a: "Ya. Jika seorang waris meninggal dunia sebelum harta pusaka dibahagikan, rekodkan kematian itu dan tambahkan waris mereka: bahagiannya dikira dan berpindah kepada waris mereka.",
        },
        {
          q: "Bagaimanakah saya boleh menyemak bahawa keputusan itu betul?",
          a: "Setiap bahagian disertakan dengan bukti langkah demi langkah dan peraturan yang dipetiknya, supaya anda boleh menyemaknya sendiri atau membawanya kepada seorang ulama yang bertauliah.",
        },
        {
          q: "Adakah keputusan itu fatwa atau nasihat undang-undang?",
          a: "Tidak. Mawareeth ialah alat bantu pengiraan, bukan fatwa dan bukan nasihat undang-undang. Untuk keputusan yang mengikat, rujuklah seorang ulama yang bertauliah, sebuah mahkamah atau seorang peguam.",
        },
        {
          q: "Bolehkah saya menyimpan atau berkongsi sesuatu kes?",
          a: "Boleh, dengan akaun. Kes anda disimpan di bawah \"Kes saya yang disimpan\" dan anda boleh berkongsinya melalui pautan, jemputan e-mel atau WhatsApp.",
        },
      ],
    },
    api: {
      metaTitle: "API dan MCP: Mawareeth",
      metaDescription: "Cara menggunakan API dan pelayan MCP Mawareeth: persediaan melalui URL, contoh permintaan, had percuma, terma dan cara meminta kunci API.",
      heading: "API dan MCP",
      intro: "Program dan pembantu AI boleh mengira bahagian pusaka dengan enjin yang sama seperti laman ini. Akaun tidak diperlukan.",
      openapiHeading: "Dokumen OpenAPI",
      openapiBody: "Dokumen OpenAPI menerangkan setiap titik akhir, medan dan kod. Membukanya dikira sebagai satu permintaan.",
      openapiLink: "Buka dokumen OpenAPI",
      mcpHeading: "Sambungkan pembantu dengan MCP",
      mcpBody: "Tambahkan alamat ini sebagai pelayan MCP jauh dalam pembantu atau klien anda. Log masuk tidak diperlukan.",
      mcpUrlLabel: "Alamat pelayan MCP",
      mcpProtocol: "Pengangkutan: Streamable HTTP. Semakan protokol {revision} sahaja.",
      mcpToolsIntro: "Pelayan menyediakan tiga alat:",
      toolCalculate: "mengira bahagian sesebuah keluarga",
      toolRelationships: "menyenaraikan kod pertalian",
      toolBases: "menyenaraikan mazhab dan undang-undang negara yang boleh digunakan untuk pengiraan",
      mcpKeyBody: "Kunci API adalah pilihan. Untuk menggunakannya, hantar pengepala ini:",
      keyHeaderLabel: "Pengepala kunci API",
      examplesHeading: "Contoh permintaan",
      exampleCalculate: "Kira sebuah keluarga",
      exampleRelationships: "Senaraikan kod pertalian",
      exampleMcp: "Senaraikan alat MCP",
      limitHeading: "Had percuma",
      limitValue: "{limit} permintaan sejam bagi setiap alamat IP, dikongsi oleh API dan pelayan MCP.",
      limitUnknown: "Angka itu tidak dapat dimuatkan.",
      termsHeading: "Terma penggunaan",
      terms: ["Penggunaan adalah percuma dalam had percuma, termasuk penggunaan komersial.", "Melebihi had itu, anda memerlukan kunci API berbayar.", "Klien anda mesti memaparkan penafian bagi setiap keputusan dan menamakan Mawareeth sebagai sumber.", "Harga diberikan atas permintaan dan tidak dipaparkan di sini."],
      keyHeading: "Kunci API",
      keyBody: "Setiap kunci mempunyai kuota sejam sendiri, dikongsi oleh API dan pelayan MCP. Hantarnya sebagai {header}. Kunci yang dibatalkan ditolak dengan ralat {status}.",
      keyHow: "Untuk meminta kunci, buka tiket di halaman Hubungi dengan topik “Akses API”.",
      copy: "Salin",
      copyName: "Salin: {name}",
      copied: "Disalin.",
      copyFailed: "Tidak dapat menyalin. Pilih teks itu dan salin sendiri.",
    },
    terms: {
      title: "Terma dan Syarat",
      metaDescription: "Terma penggunaan Mawareeth: alat bantu pengiraan percuma untuk empat mazhab Sunni, dengan kod sumber terbuka di bawah AGPL-3.0.",
      blocks: [
        {
          kind: "p",
          parts: [
            "Terma ini menerangkan cara Mawareeth boleh digunakan. Ia ialah draf yang belum disemak oleh pemilik. Dengan menggunakan tapak ini, anda menerimanya. Jika anda tidak menerimanya, sila jangan gunakan tapak ini.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Apakah Mawareeth",
          ],
        },
        {
          kind: "p",
          parts: [
            "Mawareeth ialah alat bantu pengiraan pusaka Islam di bawah empat mazhab Sunni. Ia bukan fatwa dan bukan nasihat undang-undang. Sila sahkan sebarang keputusan dengan seorang ulama yang bertauliah atau sebuah mahkamah sebelum anda bergantung kepadanya.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Penggunaan adalah percuma",
          ],
        },
        {
          kind: "p",
          parts: [
            "Menggunakan Mawareeth tidak dikenakan sebarang bayaran.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Lesen",
          ],
        },
        {
          kind: "p",
          parts: [
            "Kod sumber Mawareeth dilesenkan di bawah AGPL-3.0. Anda boleh membacanya di ",
            {
              href: "https://github.com/asamawi/mawareeth",
              text: "https://github.com/asamawi/mawareeth",
            },
            ". Anda boleh menggunakan, mengkaji, mengubah suai dan mengedarkan semula kod itu mengikut terma AGPL.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Tiada waranti",
          ],
        },
        {
          kind: "p",
          parts: [
            "Mawareeth disediakan sebagaimana adanya, tanpa sebarang waranti. Keputusan boleh tersilap, misalnya kerana kesilapan pada data yang anda masukkan atau kesilapan pada perisian. Kami tidak bertanggungjawab atas kerugian yang timbul daripada bergantung pada sesuatu keputusan.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Akaun",
          ],
        },
        {
          kind: "p",
          parts: [
            "Anda tidak memerlukan akaun untuk memulakan sesuatu Kes. Jika anda membuat akaun, jagalah kata laluan anda dengan selamat. Masukkan hanya maklumat keluarga yang anda berhak untuk berkongsi.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Penggunaan yang boleh diterima",
          ],
        },
        {
          kind: "p",
          parts: [
            "Sila jangan menyalahgunakan perkhidmatan ini atau membebankannya, misalnya dengan permintaan automatik atau berlebihan, dan jangan cuba mengakses data orang lain.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Terjemahan dan status Beta",
          ],
        },
        {
          kind: "p",
          parts: [
            "Teks bahasa Inggeris, Arab, Perancis dan Melayu mungkin berbeza antara satu sama lain. Mawareeth ialah alat bantu pengiraan dan undang-undang serta terjemahannya masih dalam Beta.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Perubahan pada terma ini",
          ],
        },
        {
          kind: "p",
          parts: [
            "Kami boleh mengubah terma ini. Versi semasa sentiasa versi yang terdapat pada halaman ini.",
          ],
        },
      ],
    },
    privacy: {
      title: "Dasar Privasi",
      metaDescription: "Apa yang Mawareeth simpan tentang Kes, akaun, Tiket Sokongan dan penggunaan API, untuk berapa lama, dan siapa yang memprosesnya.",
      blocks: [
        {
          kind: "p",
          parts: [
            "Halaman ini menerangkan apa yang Mawareeth lakukan dengan maklumat pada hari ini. Ia ialah draf yang belum disemak oleh pemilik.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Kes yang anda mulakan tanpa akaun",
          ],
        },
        {
          kind: "p",
          parts: [
            "Kes yang anda mulakan tanpa akaun disimpan dalam sesi pelayan anda, bukan dalam akaun. Ia tamat tempoh 24 jam selepas perubahan terakhir.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Akaun dan log masuk",
          ],
        },
        {
          kind: "p",
          parts: [
            "Anda boleh membuat akaun dengan alamat e-mel dan kata laluan, atau log masuk dengan Facebook atau LinkedIn. Kami menyimpan butiran yang diperlukan untuk menjalankan akaun anda.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Kes tersimpan dan maklumat keluarga",
          ],
        },
        {
          kind: "p",
          parts: [
            "Kes saya yang disimpan mengandungi butiran keluarga yang anda masukkan, termasuk maklumat tentang si mati dan para waris. Sila masukkan hanya apa yang anda berhak untuk berkongsi. Buat masa ini, Kes saya yang disimpan membolehkan anda membuka, menamakan semula dan berkongsi Kes saya yang disimpan, tetapi tidak menawarkan pemadamannya.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Perkongsian",
          ],
        },
        {
          kind: "ul",
          items: [
            [
              "Pautan perkongsian tamat tempoh selepas 30 hari dan anda boleh membatalkannya sebelum itu.",
            ],
            [
              "Jemputan e-mel dihantar melalui Brevo, penyedia e-mel kami, dan tamat tempoh selepas 30 hari.",
            ],
            [
              "WhatsApp: Mawareeth membuka WhatsApp pada peranti anda dengan mesej yang mengandungi notis draf dan pautan peribadi anda. Anda memilih sama ada hendak menghantarnya. Mawareeth tidak menghantarnya untuk anda.",
            ],
          ],
        },
        {
          kind: "h2",
          parts: [
            "Kuki",
          ],
        },
        {
          kind: "p",
          parts: [
            "Mawareeth hanya menggunakan kuki berfungsi yang mengekalkan sesi anda dan melindungi borang (kuki sesi dan kuki CSRF). Ia tidak menetapkan sebarang kuki pengiklanan.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Pengukuran dan pengehosan",
          ],
        },
        {
          kind: "p",
          parts: [
            "Cloudflare menyajikan tapak ini. Ia juga menjalankan Cloudflare Web Analytics, suar tanpa kuki di bahagian tepi rangkaian yang mengumpulkan data agregat paparan halaman seperti alamat halaman, perujuk, pelayar dan negara, tanpa pengecam peribadi. Mawareeth tidak menggunakan Google Analytics dan tidak mempunyai rakan pengiklanan.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Tiket Sokongan",
          ],
        },
        {
          kind: "p",
          parts: [
            "Apabila anda menulis kepada kami melalui halaman Hubungi, kami menyimpan mesej anda, alamat e-mel anda dan balasan kami dalam sebuah Tiket. E-mel Tiket dihantar melalui Brevo, penyedia e-mel kami. Kami memadamkan Tiket yang ditutup 12 bulan selepas ia ditutup. Anda boleh meminta ia dipadamkan lebih awal melalui halaman Hubungi atau dengan membalas e-mel Tiket. Kami melakukannya dalam tempoh 30 hari selepas permintaan disahkan daripada alamat e-mel Tiket.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "API dan pembantu AI",
          ],
        },
        {
          kind: "p",
          parts: [
            "Sebuah program atau pembantu AI boleh menghantar maklumat keluarga kepada Mawareeth untuk mengira bahagiannya. Nama dalam permintaan hanya digunakan untuk melabelkan jawapan itu dan tidak disimpan. Jika anda menggunakan pembantu AI, penyedianya mengendalikan perbualan anda mengikut dasarnya sendiri.",
          ],
        },
        {
          kind: "ul",
          items: [
            [
              "Pautan yang diisi terlebih dahulu: jawapan biasanya disertakan dengan pautan peribadi yang membuka keluarga yang sama di Mawareeth. Untuk pautan ini, kami menyimpan butiran keluarga, jumlah wang dan tetapan pengiraan daripada permintaan itu, tanpa nama. Pautan berfungsi sekali dan tamat tempoh selepas 7 hari. Kami memadamkan butiran ini apabila pautan digunakan atau, jika tidak digunakan, dalam pembersihan harian selepas ia tamat tempoh.",
            ],
            [
              "Had setiap jam: untuk mengira permintaan, kami menyimpan bentuk berkod alamat IP atau kunci API untuk masa yang singkat. Pembersihan harian memadamkannya.",
            ],
            [
              "Kunci API: bagi setiap kunci, kami menyimpan nama dan maklumat hubungan pemegangnya, kuota dan bilangan pengiraan setiap bulan. Bilangan bulanan kami simpan selama 24 bulan. Kunci itu sendiri hanya disimpan dalam bentuk berkod. Pemegang kunci boleh meminta kami memadamkan nama dan maklumat hubungan dengan menulis daripada hubungan tersebut atau daripada alamat e-mel Tiket. Kami melakukannya dalam tempoh 30 hari, dan kunci itu berhenti berfungsi. Rekod kunci dan bilangan bulanannya kekal, tanpa nama dan maklumat hubungan.",
            ],
          ],
        },
        {
          kind: "h2",
          parts: [
            "Sandaran",
          ],
        },
        {
          kind: "p",
          parts: [
            "Maklumat yang telah kami padamkan boleh kekal dalam sandaran kami yang disulitkan sehingga kira-kira 6 bulan.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Hak keluarga yang maklumatnya dimasukkan",
          ],
        },
        {
          kind: "p",
          parts: [
            "Orang yang maklumat keluarganya terdapat dalam sesuatu Kes, termasuk maklumat tentang si mati, boleh bertanya apa yang disimpan tentang mereka dan meminta supaya ia dibetulkan atau dipadamkan. Cara khusus untuk menghantar permintaan sedemikian belum ditetapkan. Ia akan diterbitkan pada halaman ini. Sehingga itu, anda boleh menulis kepada kami melalui halaman Hubungi.",
          ],
        },
        {
          kind: "h2",
          parts: [
            "Perubahan pada dasar ini",
          ],
        },
        {
          kind: "p",
          parts: [
            "Kami boleh mengubah dasar ini. Versi semasa sentiasa versi yang terdapat pada halaman ini.",
          ],
        },
      ],
    },
  },
  tr: {
    landing: {
      "metaTitle": "Mawareeth: dört Sünni mezhep için İslami miras hesaplayıcısı",
      "metaDescription": "İslami miras paylarını Hanefi, Maliki, Şafii ve Hanbeli mezheplerine göre adım adım hesaplayın. Art arda ölümleri ele alır, ispatı gösterir ve kuralları belirtir. Hesap gerekmez.",
      "eyebrow": "İslami miras hesaplayıcısı",
      "heading": "Her mirasçının payını hesaplayın ve nedenini tam olarak görün",
      "lede": "Mawareeth, terekeyi Hanefi, Maliki, Şafii veya Hanbeli mezhebine göre paylaştırır ve her adımı dayandığı kuralla birlikte gösterir.",
      "cta": "Şimdi bir dosya başlat",
      "secondary": "Nasıl çalıştığını gör",
      "note": "Hesap gerekmez. Yalnızca dosyalarınızı kaydetmek ve paylaşmak için bir hesap oluşturun.",
      "howHeading": "Nasıl çalışır",
      "steps": [
        {
          "title": "Aileyi tanımlayın",
          "body": "Miras bırakanı, terekeyi ve hayatta olan akrabaları girin."
        },
        {
          "title": "Mezhepleri karşılaştırın",
          "body": "Mawareeth dosyayı dört Sünni mezhebe göre hesaplar. Aynı sonucu verirlerse tek bir sonuç görürsünüz; farklılarsa nasıl farklılaştıklarını gösterir ve sizden seçim yapmanızı ister."
        },
        {
          "title": "İspatı okuyun",
          "body": "Her mirasçının payını, arkasındaki adımlar ve atıflarla birlikte alın ve taslak bir PDF raporu indirin."
        }
      ],
      "coverageHeading": "Mawareeth neleri kapsar",
      "coverage": [
        {
          "title": "Dört Sünni mezhep",
          "body": "Hanefi, Maliki, Şafii ve Hanbeli."
        },
        {
          "title": "Art arda ölümler",
          "body": "Tereke paylaştırılmadan önce ölen bir mirasçıyı kaydedin; payı kendi mirasçılarına geçer."
        },
        {
          "title": "Adım adım ispat",
          "body": "Her pay, onu oluşturan adımlarla ve her adımda belirtilen kuralla birlikte gelir."
        },
        {
          "title": "Taslak PDF raporu",
          "body": "Dosyanın ve sonuçlarının taslak raporunu indirin."
        },
        {
          "title": "Kaydet ve paylaş",
          "body": "Bir hesapla dosyalarınızı kaydedin ve bağlantı, e-posta daveti veya WhatsApp ile paylaşın."
        }
      ],
      "disclaimerHeading": "Fetva değildir, hukuki danışmanlık değildir",
      "disclaimer": "Mawareeth bir hesaplama aracıdır. Sonuçları fetva değildir ve hukuki danışmanlık değildir. Terekeyi paylaştırmadan önce sonucu nitelikli bir alime veya bir avukata inceletin. Mezhepler ayrıldığında veya hesaplayıcı karar veremediğinde bunu söyler ve pay göstermez.",
      "finalHeading": "Hesaplamaya hazır mısınız?",
      "finalBody": "Birkaç dakika sürer ve hesap gerektirmez."
    },
    about: {
      "metaTitle": "Mawareeth hakkında",
      "metaDescription": "Mawareeth, 2008'den beri çevrimiçi olan ücretsiz, açık kaynaklı, kâr amacı gütmeyen bir İslami miras hesaplayıcısıdır. Ne yaptığını, neyi yapmadığını ve nasıl katkı verebileceğinizi öğrenin.",
      "history": [
        "Mawareeth.com ilk olarak 2008'de, miras hukukuna ve mahkeme şartlarına uygun hesap raporları üreten bir miras paylaştırma yazılımına açık ve güçlü bir ihtiyaç olduğu dönemde yayına girdi.",
        "Mawareeth.com, miras öğrenmeyi kolaylaştırmak ve insanların kendi hesaplarını yapmasına yardımcı olarak zaman ve para kazandırmak için kuruldu.",
        "Bugün Mawareeth, dosya boyunca adım adım size rehberlik eder, dört Sünni mezhebi karşılaştırır ve her payı açıklar."
      ],
      "todayHeading": "Mawareeth bugün neler yapıyor",
      "todayItems": [
        "Dosya boyunca Arapça, İngilizce, Fransızca, Urduca, Hintçe, Endonezce, Malayca veya Türkçe size rehberlik eder; hesap gerekmez.",
        "Hanefi, Maliki, Şafii ve Hanbeli mezheplerini karşılaştırır: aynı sonucu verirlerse tek bir sonuç, farklılarsa bir seçim sunar.",
        "Art arda ölümleri ele alır.",
        "Hesabın her adımını atıflarıyla ve alimlerin miras tablosuyla gösterir; ayrıca vacip vasiyetin burada miras bırakandan önce veya onunla birlikte ölen bir çocuğun altsoyuna verildiğini, bunun bir fıkıh kuralı olduğunu ve Türk medeni hukukunun parçası olmadığını açıklar.",
        "Taslak bir PDF raporu üretir; tereke tutarı isteğe bağlıdır.",
        "Dosyaları bir hesapta kaydetmenizi ve bağlantı, e-posta veya WhatsApp ile paylaşmanızı sağlar."
      ],
      "limitsHeading": "Neyi yapmaz",
      "limitsBody": "Mawareeth fetva vermez ve hukuki danışmanlık yapmaz. Mezhepler ayrıldığında nasıl ayrıldığını gösterir ve sizden seçim yapmanızı ister; bir aile hesaplayıcının karar verebileceği kapsamın dışında kaldığında tahmin yürütmek yerine bunu söyler. Vacip vasiyet, miras bırakandan önce veya onunla birlikte ölen bir çocuğun altsoyuna verilen bir fıkıh kuralıdır; Türk medeni hukukunun parçası değildir.",
      "heading": "Hakkımızda",
      "promiseHeading": "Sözümüz",
      "promiseBody": "En iyi hesaplama sonuçlarını, başka hiçbir yerde bulunmayan doğruluk, açıklık ve sadelikle sunmayı vadediyoruz. Amacımız, topluluğumuza hak ettiği en iyi hizmeti sunmak, ihtiyaçlarına dikkat etmek ve onlara yanıt vermektir.",
      "contributeHeading": "Katkı",
      "contributeBody": "Yapmak istediğiniz her türlü katkıya açığız. Bu proje açık kaynaklıdır ve kâr amacı gütmez. Kaynak koduna katkıda bulunmak için lütfen şu adresi ziyaret edin:",
      "githubLabel": "GitHub deposu."
    },
    faq: {
      "heading": "Sık sorulan sorular",
      "items": [
        {
          "q": "Mawareeth nedir?",
          "a": "Mawareeth, İslami miras paylarını Hanefi, Maliki, Şafii ve Hanbeli mezheplerine göre hesaplayan ve hesabın her adımını gösteren ücretsiz bir web aracıdır."
        },
        {
          "q": "Hangi mezhepleri destekler?",
          "a": "Dört Sünni mezhebi: Hanefi, Maliki, Şafii ve Hanbeli. Bir aile için aynı sonucu verirlerse tek bir sonuç görürsünüz; farklılarsa mezhebi siz seçersiniz ve paylar onun kurallarına göre belirlenir."
        },
        {
          "q": "Hesap açmam gerekir mi?",
          "a": "Hayır. Hesap olmadan da bir dosya girebilir, sonuçları okuyabilir ve taslak bir PDF raporu indirebilirsiniz. Hesap yalnızca dosyaları kaydetmek ve paylaşmak için gerekir."
        },
        {
          "q": "Art arda ölümleri ele alır mı?",
          "a": "Evet. Bir mirasçı tereke paylaştırılmadan önce ölürse ölümü kaydedin ve mirasçılarını ekleyin: payı hesaplanır ve mirasçılarına geçer."
        },
        {
          "q": "Sonucun doğru olduğunu nasıl kontrol edebilirim?",
          "a": "Her pay, adım adım bir ispat ve atıf yaptığı kurallarla birlikte gelir; böylece kendiniz inceleyebilir veya nitelikli bir alime götürebilirsiniz."
        },
        {
          "q": "Sonuç fetva veya hukuki danışmanlık mıdır?",
          "a": "Hayır. Mawareeth bir hesaplama aracıdır; fetva ya da hukuki danışmanlık değildir. Bağlayıcı bir hüküm için nitelikli bir alime, bir mahkemeye veya bir avukata başvurun. Vacip vasiyet de bir fıkıh kuralıdır: miras bırakandan önce veya onunla birlikte ölen bir çocuğun altsoyuna verilir ve Türk medeni hukukunun parçası değildir."
        },
        {
          "q": "Bir dosyayı kaydedebilir veya paylaşabilir miyim?",
          "a": "Evet, bir hesapla. Dosyalarınız \"Kayıtlı dosyalarım\" altında tutulur ve bunları bağlantı, e-posta daveti veya WhatsApp ile paylaşabilirsiniz."
        }
      ]
    },
    api: {
      metaTitle: "API ve MCP: Mawareeth",
      metaDescription: "Mawareeth API’sini ve MCP sunucusunu kullanma: URL ile kurulum, örnek istekler, ücretsiz sınır, koşullar ve API anahtarı isteme.",
      heading: "API ve MCP",
      intro: "Programlar ve yapay zekâ asistanları, bu sitenin kullandığı hesaplayıcıyla miras paylarını hesaplayabilir. Hesap gerekmez.",
      openapiHeading: "OpenAPI belgesi",
      openapiBody: "OpenAPI belgesi her uç noktayı, alanı ve kodu açıklar. Açmak bir istek sayılır.",
      openapiLink: "OpenAPI belgesini aç",
      mcpHeading: "MCP ile bir asistan bağlayın",
      mcpBody: "Bu adresi asistanınıza veya istemcinize uzak MCP sunucusu olarak ekleyin. Oturum açmak gerekmez.",
      mcpUrlLabel: "MCP sunucusu adresi",
      mcpProtocol: "Aktarım: Streamable HTTP. Yalnızca {revision} protokol sürümü.",
      mcpToolsIntro: "Sunucu üç araç sunar:",
      toolCalculate: "bir ailenin paylarını hesaplar",
      toolRelationships: "akrabalık kodlarını listeler",
      toolBases: "hesaplamada kullanılabilecek mezhepleri ve ülke yasalarını listeler",
      mcpKeyBody: "API anahtarı isteğe bağlıdır. Kullanmak için şu başlığı gönderin:",
      keyHeaderLabel: "API anahtarı başlığı",
      examplesHeading: "Örnek istekler",
      exampleCalculate: "Bir aileyi hesaplayın",
      exampleRelationships: "Akrabalık kodlarını listeleyin",
      exampleMcp: "MCP araçlarını listeleyin",
      limitHeading: "Ücretsiz sınır",
      limitValue: "Her IP adresi için saatte {limit} istek; API ve MCP sunucusu bunu ortak kullanır.",
      limitUnknown: "Sayı yüklenemedi.",
      termsHeading: "Kullanım koşulları",
      terms: ["Ücretsiz sınır içinde kullanım, ticari kullanım dahil, ücretsizdir.", "Sınırın üzerinde ücretli bir API anahtarı gerekir.", "İstemciniz her sonucun sorumluluk reddi metnini göstermeli ve kaynak olarak Mawareeth’i belirtmelidir.", "Fiyatlar istek üzerine bildirilir ve burada gösterilmez."],
      keyHeading: "API anahtarları",
      keyBody: "Her anahtarın, API ve MCP sunucusunun ortak kullandığı kendi saatlik kotası vardır. Anahtarı {header} biçiminde gönderin. İptal edilen anahtar {status} hatasıyla reddedilir.",
      keyHow: "Anahtar istemek için İletişim sayfasında “API erişimi” konusuyla bir destek talebi açın.",
      copy: "Kopyala",
      copyName: "Kopyala: {name}",
      copied: "Kopyalandı.",
      copyFailed: "Kopyalanamadı. Metni seçip kendiniz kopyalayın.",
    },
    terms: {
      "title": "Şartlar ve Koşullar",
      "metaDescription": "Mawareeth'in kullanım şartları: AGPL-3.0 altında açık kaynak koduyla, dört Sünni mezhep için ücretsiz bir hesaplama aracı.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "Bu şartlar, Mawareeth'in nasıl kullanılabileceğini açıklar. Sahibinin henüz incelemediği bir taslaktır. Siteyi kullanarak bunları kabul etmiş olursunuz. Kabul etmiyorsanız lütfen kullanmayın."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Mawareeth nedir"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth, dört Sünni mezhebe göre İslami miras için bir hesaplama aracıdır. Fetva değildir ve hukuki danışmanlık değildir. Bir sonuca güvenmeden önce lütfen nitelikli bir alim veya bir mahkeme ile doğrulayın."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Kullanım ücretsizdir"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth'i kullanmak hiçbir bedel gerektirmez."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Lisans"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth'in kaynak kodu AGPL-3.0 ile lisanslıdır. Şu adresten okuyabilirsiniz: ",
          {
            "href": "https://github.com/asamawi/mawareeth",
            "text": "https://github.com/asamawi/mawareeth"
          },
          ". AGPL şartları çerçevesinde kullanabilir, inceleyebilir, değiştirebilir ve yeniden dağıtabilirsiniz."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Garanti yok"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth olduğu gibi sunulur, hiçbir garanti verilmez. Sonuçlar yanlış olabilir; örneğin girdiğiniz verilerdeki bir hata veya yazılımdaki bir hata nedeniyle. Bir sonuca güvenmekten doğan kayıptan sorumlu değiliz."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Hesaplar"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Bir dosya başlatmak için hesaba ihtiyacınız yok. Hesap oluşturursanız parolanızı güvende tutun. Yalnızca paylaşmaya hakkınız olan aile bilgilerini girin."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Kabul edilebilir kullanım"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Lütfen hizmeti kötüye kullanmayın veya aşırı yüklemeyin; örneğin otomatik veya aşırı isteklerle. Başkalarının verilerine girmeye çalışmayın."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Çeviriler ve Beta durumu"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "İngilizce, Arapça, Fransızca ve Türkçe metinler birbirinden farklı olabilir. Mawareeth bir hesaplama aracıdır; hukuku ve çevirileri hâlâ Beta aşamasındadır."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Bu şartlardaki değişiklikler"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Bu şartları değiştirebiliriz. Geçerli sürüm her zaman bu sayfadakidir."
        ]
      }
    ]
    },
    privacy: {
      "title": "Gizlilik Politikası",
      "metaDescription": "Mawareeth'in dosyalar, hesaplar, destek talepleri ve API kullanımı hakkında neleri sakladığı, ne kadar süre sakladığı ve kimin işlediği.",
      "blocks": [
      {
        "kind": "p",
        "parts": [
          "Bu sayfa, Mawareeth'in bugün bilgilerle ne yaptığını açıklar. Sahibinin henüz incelemediği bir taslaktır."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Hesap olmadan başlattığınız dosyalar"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Hesap olmadan başlattığınız bir dosya bir hesapta değil, sunucu oturumunuzda tutulur. Son değişiklikten 24 saat sonra sona erer."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Hesaplar ve giriş"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Bir e-posta adresi ve parolayla hesap oluşturabilir veya Facebook ya da LinkedIn ile giriş yapabilirsiniz. Hesabınızı işletmek için gereken bilgileri saklarız."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Kayıtlı dosyalar ve aile bilgileri"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Kayıtlı bir dosya, girdiğiniz aile bilgilerini, miras bırakan ve mirasçılara ilişkin bilgiler dahil içerir. Lütfen yalnızca paylaşmaya hakkınız olanı girin. Şu anda Dosyalarım, kayıtlı bir dosyayı açmanıza, yeniden adlandırmanıza ve paylaşmanıza izin verir ancak silme seçeneği sunmaz."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Paylaşım"
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "Bir paylaşım bağlantısı 30 gün sonra sona erer ve öncesinde geri çekebilirsiniz."
          ],
          [
            "E-posta daveti, e-posta sağlayıcımız Brevo üzerinden gönderilir ve 30 gün sonra sona erer."
          ],
          [
            "WhatsApp: Mawareeth, cihazınızda taslak bildirimini ve özel bağlantınızı içeren bir mesajla WhatsApp'ı açar. Göndermeyi siz seçersiniz. Mawareeth sizin yerinize göndermez."
          ]
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Çerezler"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Mawareeth yalnızca oturumunuzu tutan ve formları koruyan işlevsel çerezleri kullanır (bir oturum çerezi ve bir CSRF çerezi). Reklam çerezi ayarlamaz."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Ölçüm ve barındırma"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Bu siteyi Cloudflare sunar. Ayrıca, uçta çalışan ve sayfa adresi, yönlendiren, tarayıcı ve ülke gibi toplu sayfa görüntüleme verilerini kişisel tanımlayıcı olmadan toplayan çerezsiz bir işaretçi olan Cloudflare Web Analytics'i çalıştırır. Mawareeth Google Analytics kullanmaz ve reklam ortağı yoktur."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Destek talepleri"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "İletişim sayfasından bize yazdığınızda mesajınızı, e-posta adresinizi ve yanıtlarımızı bir destek talebinde saklarız. Destek talebi e-postaları, e-posta sağlayıcımız Brevo üzerinden iletilir. Kapatılan bir talebi, kapatılmasından 12 ay sonra sileriz. Daha erken silinmesini İletişim sayfasından veya talebin e-postasını yanıtlayarak isteyebilirsiniz. İstek, talebin e-posta adresinden doğrulandıktan sonra bunu 30 gün içinde yaparız."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "API ve yapay zekâ asistanları"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Bir program veya yapay zekâ asistanı, payların hesaplanması için bir ailenin bilgilerini Mawareeth'e gönderebilir. İstekteki adlar yalnızca o yanıttaki kişileri belirtmek için kullanılır ve saklanmaz. Bir yapay zekâ asistanı kullanıyorsanız, sağlayıcısı konuşmanızı kendi politikasına göre işler."
        ]
      },
      {
        "kind": "ul",
        "items": [
          [
            "Önceden doldurulmuş bağlantılar: yanıtla birlikte normalde aynı aileyi Mawareeth'te açan özel bir bağlantı gelir. Bu bağlantı için istekteki aile bilgilerini, tutarları ve hesaplama ayarlarını adlar olmadan saklarız. Bağlantı bir kez çalışır ve 7 gün sonra sona erer. Bu bilgileri bağlantı kullanıldığında, kullanılmazsa süresi dolduktan sonraki günlük temizlikte sileriz."
          ],
          [
            "Saatlik sınır: istekleri saymak için IP adresinin veya API anahtarının kodlanmış bir biçimini kısa süre tutarız. Günlük temizlik bunu siler."
          ],
          [
            "API anahtarları: her anahtar için sahibinin adını ve iletişim bilgisini, kotayı ve aylık hesaplama sayısını saklarız. Aylık sayıları 24 ay tutarız. Anahtarın kendisi yalnızca kodlanmış biçimde saklanır. Anahtar sahibi, bu iletişim adresinden veya destek talebinin e-posta adresinden yazarak adın ve iletişim bilgisinin silinmesini isteyebilir. Bunu 30 gün içinde yaparız ve anahtar çalışmaz hale gelir. Anahtarın kaydı ve aylık sayıları, ad ve iletişim bilgisi olmadan kalır."
          ]
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Yedekler"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Sildiğimiz bilgiler, şifreli yedeklerimizde en fazla yaklaşık 6 ay kalabilir."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Bilgileri girilen ailelerin hakları"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Aile bilgileri bir dosyada yer alan kişiler, miras bırakanla ilgili bilgiler dahil, kendileri hakkında nelerin tutulduğunu sorabilir ve bunların düzeltilmesini veya silinmesini isteyebilir. Böyle bir talep için özel bir yol henüz belirlenmedi. Bu sayfada yayımlanacak. O zamana kadar İletişim sayfasından bize yazabilirsiniz."
        ]
      },
      {
        "kind": "h2",
        "parts": [
          "Bu politikadaki değişiklikler"
        ]
      },
      {
        "kind": "p",
        "parts": [
          "Bu politikayı değiştirebiliriz. Geçerli sürüm her zaman bu sayfadakidir."
        ]
      }
    ]
    },
  },
};
