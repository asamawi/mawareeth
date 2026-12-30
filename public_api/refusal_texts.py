"""The words of the two refusals that are not the engine's: a preset version that is not available, and a preset
that cannot cite a rule it used.

The term catalogs have no entry for them; the web app words them itself. These are its sentences
(`countryLawGone` and `countryLawUncited` in web/src/i18n/locales/<code>.messages.ts), and a test keeps them equal.
"""
TEXTS = {
    'preset_unavailable': {
        'ar': 'قانون هذا البلد لم يعد متاحًا.',
        'en': 'This country law is no longer available.',
        'fr': "Ce droit national n'est plus disponible.",
        'ur': 'یہ ملکی قانون اب دستیاب نہیں۔',
        'hi': 'इस देश का कानून अब उपलब्ध नहीं है।',
        'id': 'Hukum negara ini tidak tersedia lagi.',
        'ms': 'Undang-undang negara ini tidak lagi tersedia.',
        'tr': 'Bu ülke hukuku artık kullanılamıyor.',
        'de': 'Dieses Landesrecht ist nicht mehr verfügbar.',
        'es': 'Esta ley de país ya no está disponible.',
        'it': 'Questa legge nazionale non è più disponibile.',
        'zh': '该国家法律已不可用。',
    },
    'citation_missing': {
        'ar': 'لا يستطيع قانون هذا البلد الاستشهاد بقاعدة تحتاجها هذه الأسرة، لذلك لا تُعرض أي أنصبة.',
        'en': 'This country law cannot cite a rule this family needs, so no shares are shown.',
        'fr': "Ce droit national ne peut pas citer une règle dont cette famille a besoin, donc aucune part n'est affichée.",
        'ur': 'یہ ملکی قانون اس خاندان کے لیے درکار کسی اصول کا حوالہ نہیں دے سکتا، اس لیے کوئی حصہ نہیں دکھایا گیا۔',
        'hi': 'इस देश का कानून इस परिवार के लिए ज़रूरी किसी नियम का हवाला नहीं दे सकता, इसलिए कोई हिस्सा नहीं दिखाया गया।',
        'id': 'Hukum negara ini tidak dapat mengutip aturan yang dibutuhkan keluarga ini, sehingga tidak ada bagian yang ditampilkan.',
        'ms': 'Undang-undang negara ini tidak dapat memetik peraturan yang diperlukan oleh keluarga ini, jadi tiada bahagian dipaparkan.',
        'tr': 'Bu ülke hukuku, bu ailenin ihtiyaç duyduğu bir kurala atıf yapamıyor, bu yüzden pay gösterilmiyor.',
        'de': 'Dieses Landesrecht kann eine Regel, die diese Familie benötigt, nicht belegen, daher werden keine Anteile angezeigt.',
        'es': 'Esta ley de país no puede citar una regla que esta familia necesita, así que no se muestran partes.',
        'it': 'Per questa legge nazionale non è possibile citare una regola necessaria per questa famiglia, quindi non viene mostrata alcuna quota.',
        'zh': '该国家法律无法为本家庭所需的规则提供引据，因此不显示任何份额。',
    },
}
