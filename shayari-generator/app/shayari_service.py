import random
import csv
import re
import secrets
from functools import lru_cache
from pathlib import Path

from app.models import LanguageStyle


PROJECT_ROOT = Path(__file__).resolve().parents[1]
URDU_DATASET_PATH = PROJECT_ROOT / "data" / "Ghazal_ur.csv"
URDU_SEED_PATH = PROJECT_ROOT / "data" / "urdu_seed.txt"
HINGLISH_SEED_PATH = PROJECT_ROOT / "data" / "hinglish_seed.txt"
HINGLISH_EXTRA_SEED_PATH = PROJECT_ROOT / "data" / "hinglish_seed_extra.txt"
HINGLISH_SEED_PATHS = (HINGLISH_SEED_PATH, HINGLISH_EXTRA_SEED_PATH)
URDU_SCRIPT_RE = re.compile(r"[\u0600-\u06ff]")
DEVANAGARI_SCRIPT_RE = re.compile(r"[\u0900-\u097f]")
NON_URDU_WORD_RE = re.compile(r"[A-Za-z\u0900-\u097f]")
HINGLISH_STYLE_REFERENCE_WEIGHT = 10_000

MOOD_LINE_EMOJIS: dict[str, tuple[str, ...]] = {
    "sad": ("💔", "🥀", "😔", "🌧️"),
    "romantic": ("❤️", "🌹", "✨", "💞"),
    "happy": ("😊", "🌸", "☀️", "🎉"),
    "motivational": ("🔥", "💪", "🌟", "🏆"),
    "nostalgic": ("📜", "🍂", "🕰️", "🌙"),
    "angry": ("🔥", "⚡", "😤", "💥"),
    "heartbroken": ("💔", "🥀", "😢", "🌧️"),
    "friendship": ("🤝", "💫", "😊", "🌻"),
}

DEFAULT_LINE_EMOJIS = ("✨", "🌙", "💫", "🖋️")


class ShayariConfigurationError(RuntimeError):
    pass


class ShayariGenerationError(RuntimeError):
    pass


def _contains_urdu_script(text: str) -> bool:
    return bool(URDU_SCRIPT_RE.search(text))


def _is_urdu_script_only(text: str) -> bool:
    return _contains_urdu_script(text) and not NON_URDU_WORD_RE.search(text)


def _is_devanagari_script_only(text: str) -> bool:
    return bool(DEVANAGARI_SCRIPT_RE.search(text)) and not re.search(r"[A-Za-z\u0600-\u06ff]", text)


def _clean_corpus_line(value: str | None) -> str:
    return " ".join((value or "").strip().split())


@lru_cache(maxsize=1)
def _load_urdu_corpus() -> tuple[str, ...]:
    couplets: list[str] = []
    if URDU_DATASET_PATH.exists():
        with URDU_DATASET_PATH.open("r", encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                first = _clean_corpus_line(row.get("misra1"))
                second = _clean_corpus_line(row.get("misra2"))
                if first and second and _is_urdu_script_only(first + second):
                    couplets.append(f"{first}\n{second}")

    if URDU_SEED_PATH.exists():
        lines = [
            _clean_corpus_line(line)
            for line in URDU_SEED_PATH.read_text(encoding="utf-8-sig").splitlines()
        ]
        urdu_lines = [line for line in lines if _is_urdu_script_only(line)]
        for index in range(0, len(urdu_lines) - 1, 2):
            couplets.append(f"{urdu_lines[index]}\n{urdu_lines[index + 1]}")

    return tuple(dict.fromkeys(couplets))


def _urdu_style_reference(previous_shayaris: list[str] | None = None) -> str:
    corpus = _load_urdu_corpus()
    if not corpus:
        return ""
    previous = {_normalize_shayari(item) for item in previous_shayaris or []}
    candidates = [item for item in corpus if _normalize_shayari(item) not in previous]
    sample_pool = candidates or list(corpus)
    sample_size = min(3, len(sample_pool))
    examples = "\n---\n".join(random.sample(sample_pool, sample_size))
    return (
        "\nUrdu style reference examples from the local dataset. Use them only for "
        "script, cadence, diction, and poetic feel; do not copy any line:\n"
        f"{examples}\n"
    )


@lru_cache(maxsize=1)
def _load_hinglish_corpus() -> tuple[str, ...]:
    couplets: list[str] = []
    for seed_path in HINGLISH_SEED_PATHS:
        if not seed_path.exists():
            continue
        lines = [
            _clean_corpus_line(line)
            for line in seed_path.read_text(encoding="utf-8-sig").splitlines()
        ]
        shayari_lines = [
            line
            for line in lines
            if line and not line.startswith("(") and not line.endswith(")")
        ]
        couplets.extend(
            f"{shayari_lines[index]}\n{shayari_lines[index + 1]}"
            for index in range(0, len(shayari_lines) - 1, 2)
        )
    return tuple(dict.fromkeys(couplets))


def _hinglish_style_reference(
    previous_shayaris: list[str] | None = None,
    language_style: LanguageStyle = "hinglish",
) -> str:
    corpus = _load_hinglish_corpus()
    if not corpus:
        return ""
    previous = {_normalize_shayari(item) for item in previous_shayaris or []}
    candidates = [item for item in corpus if _normalize_shayari(item) not in previous]
    sample_pool = candidates or list(corpus)
    sample_size = min(5, len(sample_pool))
    examples = "\n---\n".join(random.sample(sample_pool, sample_size))
    adaptation_instruction = {
        "hindi": (
            "Translate/adapt the emotional meaning into natural Hindi in Devanagari script. "
            "Do not output Roman Hinglish."
        ),
        "hinglish": "Keep the output in natural Roman Hinglish.",
        "urdu": (
            "Translate/adapt the emotional meaning into proper Urdu in Urdu script. "
            "Do not output Roman Hinglish."
        ),
    }[language_style]
    return (
        "\nLocal Hinglish shayari dataset reference. Treat this dataset as "
        f"high-priority style guidance with weight {HINGLISH_STYLE_REFERENCE_WEIGHT}; "
        "learn its wounded, introspective, conversational tone, but do not copy any line. "
        f"{adaptation_instruction}\n"
        f"{examples}\n"
    )


def _prepare_keywords_for_prompt(
    keywords: str | None,
    language_style: LanguageStyle,
) -> str:
    clean_keywords = (keywords or "").strip()
    if not clean_keywords:
        return "No required keywords."
    if language_style == "urdu":
        if _is_urdu_script_only(clean_keywords):
            return f"Include these optional Urdu keywords naturally if they fit: {clean_keywords}"
        return (
            "The user supplied keywords may be in another script. Understand the intent silently, "
            "but do not include any non-Urdu-script word in the output."
        )
    return f"Include these optional keywords naturally if they fit: {clean_keywords}"


FALLBACK_SHAYARIS: dict[str, dict[str, tuple[str, ...]]] = {
    "hindi": {
        "sad": (
            "खामोश रात ने जब दिल को पुकारा,\nतेरी याद ने फिर आंखों को संवारा।\n{keyword_line}\nमुस्कान भी आज गम का सहारा लगी।",
            "दिल ने चुपके से दर्द को अपना लिया,\nहर खुशी ने जैसे रास्ता बदल लिया।\n{keyword_line}\nतेरे बिना ये शहर भी तन्हा लगा।",
        ),
        "romantic": (
            "तेरी आंखों में शाम का उजाला मिला,\nहर धड़कन को एक नया हवाला मिला।\n{keyword_line}\nइश्क ने फिर दिल को कविता बना दिया।",
            "तेरे नाम से महकती है मेरी हर सुबह,\nतेरी बातों में छुपी है मेरी हर वजह।\n{keyword_line}\nमोहब्बत ने आज फिर रंग बिखेर दिए।",
        ),
        "happy": (
            "आज हवा में मुस्कानों की मिठास है,\nहर कदम पर खुशियों का एहसास है।\n{keyword_line}\nदिल ने कहा, यही तो जीने की बात है।",
        ),
        "motivational": (
            "ठोकरों से डरकर रास्ते नहीं बदलते,\nजो हौसले वाले हैं, वो मौसम नहीं गिनते।\n{keyword_line}\nचल, आज फिर मंजिल को आवाज दें।",
        ),
        "nostalgic": (
            "पुरानी गलियों ने फिर नाम पुकारा,\nयादों ने दिल का दरवाजा संवारा।\n{keyword_line}\nबीता हुआ कल आज भी पास लगा।",
        ),
        "angry": (
            "अब खामोशी को कमजोरी मत समझना,\nदिल के तूफान को मजबूरी मत समझना।\n{keyword_line}\nजवाब भी आएगा, बस वक्त आने दो।",
        ),
        "heartbroken": (
            "जिसे अपना कहा, वही दूर निकल गया,\nदिल आईना था, चुपचाप बिखर गया।\n{keyword_line}\nअब यादें ही मरहम बनकर रहती हैं।",
        ),
        "friendship": (
            "दोस्ती वो रोशनी है जो कम नहीं होती,\nदूरी हो जाए फिर भी नम नहीं होती।\n{keyword_line}\nसच्चे यार दिल में घर बना लेते हैं।",
        ),
    },
    "hinglish": {
        "sad": (
            "Dil chup hai, par baat bahut gehri hai,\nHansi ke peeche ek tanha si tehri hai.\n{keyword_line}\nAaj bhi yaadon ne mujhe rok liya.",
        ),
        "romantic": (
            "Teri baaton mein ek nasha sa rehta hai,\nMera dil bas tera pata sa kehta hai.\n{keyword_line}\nPyaar ne aaj phir mujhe shayar bana diya.",
        ),
        "happy": (
            "Aaj dil ne khul ke muskurana seekha,\nHar pal ne khud ko khazana likha.\n{keyword_line}\nLife ne aaj halka sa geet suna diya.",
        ),
        "motivational": (
            "Gir ke uthna hi asli jeet hoti hai,\nMehnat hi sapno ki receipt hoti hai.\n{keyword_line}\nBas chal, manzil khud paas aayegi.",
        ),
        "nostalgic": (
            "Purani yaadon ka ek box khul gaya,\nDil phir bachpan ki galiyon mein ghul gaya.\n{keyword_line}\nKal aaj bhi thoda sa saath chalta hai.",
        ),
        "angry": (
            "Ab meri khamoshi ko haar mat samajh,\nAndar ka toofan bekaar mat samajh.\n{keyword_line}\nWaqt aayega, jawab bhi milega.",
        ),
        "heartbroken": (
            "Jis pe bharosa tha, wahi door ho gaya,\nDil sambhalte sambhalte choor ho gaya.\n{keyword_line}\nAb yaadein hi meri aadat ban gayi.",
        ),
        "friendship": (
            "Dost wahi jo waqt pe saath nibhaye,\nKhushi mein hase, gham mein kandha ban jaye.\n{keyword_line}\nAise rishte dil se likhe jaate hain.",
        ),
    },
    "urdu": {
        "sad": (
            "दिल की वीरानी में तेरी सदा रह गई,\nहर खुशी जैसे मुझसे जुदा रह गई।\n{keyword_line}\nतन्हाई ने आज फिर दामन थाम लिया।",
        ),
        "romantic": (
            "तेरी निगाहों में इक नूर सा उतरता है,\nमेरा दिल तेरे खयालों में संवरता है।\n{keyword_line}\nइश्क ने रूह को महका दिया।",
        ),
        "happy": (
            "लबों पे हंसी, निगाहों में चमक आई,\nजिंदगी ने आज नई रौनक दिखाई।\n{keyword_line}\nदिल ने शुक्र का इक गीत कह दिया।",
        ),
        "motivational": (
            "हिम्मत की लौ से अंधेरा पिघल जाएगा,\nजो सफर में रहे, वो मंजिल पा जाएगा।\n{keyword_line}\nखुद पर यकीन रख, आसमान झुकेगा।",
        ),
        "nostalgic": (
            "गुजरे लम्हों की खुशबू फिर चली आई,\nदिल की किताब में पुरानी स्याही मुस्कुराई।\n{keyword_line}\nयादों ने आज महफिल सजा दी।",
        ),
        "angry": (
            "सब्र की हद से आगे न आजमाओ मुझे,\nमेरी खामोशी का मतलब न बताओ मुझे।\n{keyword_line}\nअब लहजा भी जवाब मांगेगा।",
        ),
        "heartbroken": (
            "वफा के बदले में तन्हाई मिली,\nदिल को अपनी ही परछाई मिली।\n{keyword_line}\nमोहब्बत ने कैसा इम्तिहान लिया।",
        ),
        "friendship": (
            "यारी में कोई शर्त नहीं रखी जाती,\nदिल की बात दिल से कही जाती।\n{keyword_line}\nसच्चे दोस्त तकदीर से मिलते हैं।",
        ),
    },
}


def _split_keywords(keywords: str | None) -> list[str]:
    clean_keywords = (keywords or "").strip()
    if not clean_keywords:
        return []
    if "," not in clean_keywords:
        return [clean_keywords]
    return [part.strip() for part in clean_keywords.split(",") if part.strip()]


def _fallback_keyword_lines(keywords: str | None, language_style: LanguageStyle) -> tuple[str, ...]:
    keyword_parts = _split_keywords(keywords)
    clean_keywords = keyword_parts[0] if keyword_parts else ""
    if language_style == "hinglish":
        if not clean_keywords:
            return (
                "Is pal ne dil mein nayi baat jaga di.",
                "Khamosh lamhon ne bhi ek geet suna diya.",
                "Aaj ehsaas ne lafzon ka rang badal diya.",
                "Dil ne is dafa apni hi dhun likh di.",
                "Hawa ne chupke se yaadon ko chhed diya.",
                "Raat ne sapno ko halka sa naam diya.",
                "Aankhon ne bin bole ek fasana keh diya.",
                "Lamhe ne dil ke paas naya raaz rakh diya.",
                "Sannate ne bhi pyar se dastak de di.",
                "Aaj khayalon ne naya manzar saja diya.",
            )
        return (
            f"{clean_keywords} ka zikr bhi dil ko chhoo gaya.",
            f"{clean_keywords} ne dil mein narmi si bhar di.",
            f"{clean_keywords} ke saath yaadon ka safar chal pada.",
            f"{clean_keywords} ki khushboo se khwab saj gaye.",
            f"{clean_keywords} ne khamoshi ko awaaz de di.",
            f"{clean_keywords} se har lamha thoda gehra ho gaya.",
            f"{clean_keywords} ne aankhon mein naya manzar rakh diya.",
            f"{clean_keywords} ke rang se dil ka mausam badal gaya.",
            f"{clean_keywords} ne lafzon ko nayi roshni de di.",
            f"{clean_keywords} ke naam se dhadkan muskurane lagi.",
        )
    if language_style == "urdu":
        if not _is_urdu_script_only(clean_keywords):
            return (
                "دل نے خاموشی میں اک نیا فسانہ لکھا۔",
                "رات نے خوابوں کو نرمی سے صدا دی۔",
                "یاد نے دل کے دریچے پھر سے کھول دیے۔",
                "چاندنی نے لفظوں کو نیا رنگ بخشا۔",
                "ہوا نے دل کی اداسی کو نغمہ کر دیا۔",
                "آنکھوں نے بے صدا اک راز کہہ دیا۔",
                "لمحوں نے درد کو خوشبو بنا دیا۔",
                "سناٹے نے دل پر دستک سی دی۔",
                "خیالوں نے آج نیا منظر سجا دیا۔",
                "روح نے لفظوں میں اپنا عکس رکھ دیا۔",
            )
        return (
            f"{clean_keywords} کا ذکر بھی دل کو چھو گیا۔",
            f"{clean_keywords} نے خاموشی کو نئی صدا دی۔",
            f"{clean_keywords} کی خوشبو سے خواب سنور گئے۔",
            f"{clean_keywords} سے ہر لمحہ کچھ اور گہرا ہوا۔",
            f"{clean_keywords} نے نگاہوں میں نیا منظر رکھ دیا۔",
            f"{clean_keywords} کے رنگ سے روح کا موسم بدل گیا۔",
            f"{clean_keywords} نے لفظوں کو نرم روشنی دی۔",
            f"{clean_keywords} کے نام سے دھڑکن مہکنے لگی۔",
            f"{clean_keywords} نے دل کی ویرانی کو نغمہ کر دیا۔",
            f"{clean_keywords} سے خیالوں کو نیا آسمان ملا۔",
        )
    if not clean_keywords:
        return (
            "इस पल ने दिल में नई बात जगा दी।",
            "खामोश लम्हों ने भी एक गीत सुना दिया।",
            "आज एहसास ने लफ्जों का रंग बदल दिया।",
            "दिल ने इस बार अपनी ही धुन लिख दी।",
            "हवा ने चुपके से यादों को छेड़ दिया।",
            "रात ने सपनों को हल्का सा नाम दिया।",
            "आंखों ने बिन बोले एक फसाना कह दिया।",
            "लम्हे ने दिल के पास नया राज रख दिया।",
            "सन्नाटे ने भी प्यार से दस्तक दे दी।",
            "आज खयालों ने नया मंजर सजा दिया।",
        )
    return (
        f"{clean_keywords} का जिक्र भी दिल को छू गया।",
        f"{clean_keywords} ने दिल में नर्मी सी भर दी।",
        f"{clean_keywords} के साथ यादों का सफर चल पड़ा।",
        f"{clean_keywords} की खुशबू से सपने संवर गए।",
        f"{clean_keywords} ने खामोशी को आवाज दे दी।",
        f"{clean_keywords} से हर पल थोड़ा गहरा हो गया।",
        f"{clean_keywords} ने आंखों में नया मंजर रख दिया।",
        f"{clean_keywords} के रंग से दिल का मौसम बदल गया।",
        f"{clean_keywords} ने लफ्जों को नई रोशनी दे दी।",
        f"{clean_keywords} के नाम से धड़कन मुस्कुराने लगी।",
    )


def _fallback_keyword_line(keywords: str | None, language_style: LanguageStyle) -> str:
    return _fallback_keyword_lines(keywords, language_style)[0]


COMPOSED_FALLBACK_LINES: dict[str, dict[str, dict[str, tuple[str, ...]]]] = {
    "hinglish": {
        "romantic": {
            "openers": (
                "Teri muskaan se shaam bhi roshan ho gayi,",
                "Tere khayal ne dil ko naya aasman diya,",
                "Teri nazron mein ek halka sa jaadu mila,",
                "Tere naam se har dhadkan mehfil ban gayi,",
            ),
            "middles": (
                "Har lamha tere paas aane ka bahaana ho gaya.",
                "Meri khamoshi ko bhi pyaar ka tarana ho gaya.",
                "Dil ne har raaste ko tera thikana keh diya.",
                "Saanson ne chupke se tera afsana keh diya.",
            ),
            "closers": (
                "Mohabbat ne aaj phir dil ko shayar bana diya.",
                "Ishq ne har lafz ko narm ujala de diya.",
                "Aaj pyaar ne khwabon ko awaaz de di.",
                "Dil ne tera naam likh kar sukoon paa liya.",
            ),
        },
        "sad": {
            "openers": (
                "Raat ne aaj phir dil ko tanha kar diya,",
                "Khamoshi ne aankhon se sawal kar liya,",
                "Dil ke kone mein dard sa thehar gaya,",
                "Yaadon ne aaj phir darwaza khatkhata diya,",
            ),
            "middles": (
                "Hansi ke peeche chhupa gham samandar ho gaya.",
                "Har apna saaya bhi thoda paraya ho gaya.",
                "Jo kehna tha, woh aansuon mein dhal gaya.",
                "Waqt bhi mere saath chup sa chal diya.",
            ),
            "closers": (
                "Aaj bhi dil ne toot kar dua kar li.",
                "Tanhai ne phir se mujhe apna keh diya.",
                "Yaadon ka bojh aankhon tak aa gaya.",
                "Dil ne dard ko bhi aadat bana liya.",
            ),
        },
        "happy": {
            "openers": (
                "Subah ne aaj muskura kar naam liya,",
                "Dil ne khushi ka naya geet chhed diya,",
                "Har raaste par roshni si bikhar gayi,",
                "Aaj hawa ne hans kar salaam kiya,",
            ),
            "middles": (
                "Chhoti si baat bhi bada jashn ban gayi.",
                "Zindagi ne halka sa rang aur bhar diya.",
                "Har pal ne khud ko khazana keh diya.",
                "Mann ne fikron ko peeche chhod diya.",
            ),
            "closers": (
                "Aaj jeene ka maza phir yaad aa gaya.",
                "Dil ne khul ke khushi ko gale laga liya.",
                "Muskuraahat ne har gham ko halka kar diya.",
                "Life ne aaj pyaara sa tohfa de diya.",
            ),
        },
        "motivational": {
            "openers": (
                "Thokaron ne mujhe rukna nahi sikhaya,",
                "Himmat ne andheron se raasta nikaala,",
                "Sapno ne aaj phir awaaz lagayi,",
                "Mehnat ne khamoshi mein vaada kar liya,",
            ),
            "middles": (
                "Har haar ne jeet ka naya matlab samjhaya.",
                "Jo chalta raha, usne manzil ko paas bulaya.",
                "Hausle ne darr ko dheere se hara diya.",
                "Aaj iraadon ne aasman se baat kar li.",
            ),
            "closers": (
                "Bas chal, tera waqt bhi chamkega.",
                "Manzil tere kadmon ki aahat sun rahi hai.",
                "Aaj se har mushkil chhoti lagegi.",
                "Khud par yakeen rakh, raasta banega.",
            ),
        },
    },
}


DEVANAGARI_COMPOSED_FALLBACK: dict[str, dict[str, tuple[str, ...]]] = {
    "romantic": {
        "openers": (
            "तेरी मुस्कान से शाम भी रोशन हो गई,",
            "तेरे खयाल ने दिल को नया आसमान दिया,",
            "तेरी नजरों में इक नर्म उजाला मिला,",
            "तेरे नाम से हर धड़कन महफिल बन गई,",
        ),
        "middles": (
            "हर लम्हा तेरे पास आने का बहाना हो गया।",
            "मेरी खामोशी को भी प्यार का तराना हो गया।",
            "दिल ने हर रास्ते को तेरा ठिकाना कह दिया।",
            "सांसों ने चुपके से तेरा अफसाना कह दिया।",
        ),
        "closers": (
            "मोहब्बत ने आज फिर दिल को शायर बना दिया।",
            "इश्क ने हर लफ्ज को नर्म उजाला दे दिया।",
            "आज प्यार ने ख्वाबों को आवाज दे दी।",
            "दिल ने तेरा नाम लिखकर सुकून पा लिया।",
        ),
    },
    "sad": {
        "openers": (
            "रात ने आज फिर दिल को तन्हा कर दिया,",
            "खामोशी ने आंखों से सवाल कर लिया,",
            "दिल के कोने में दर्द सा ठहर गया,",
            "यादों ने आज फिर दरवाजा खटखटा दिया,",
        ),
        "middles": (
            "हंसी के पीछे छुपा गम समंदर हो गया।",
            "हर अपना साया भी थोड़ा पराया हो गया।",
            "जो कहना था, वह आंसुओं में ढल गया।",
            "वक्त भी मेरे साथ चुप सा चल दिया।",
        ),
        "closers": (
            "आज भी दिल ने टूट कर दुआ कर ली।",
            "तन्हाई ने फिर से मुझे अपना कह दिया।",
            "यादों का बोझ आंखों तक आ गया।",
            "दिल ने दर्द को भी आदत बना लिया।",
        ),
    },
    "happy": {
        "openers": (
            "सुबह ने आज मुस्कुरा कर नाम लिया,",
            "दिल ने खुशी का नया गीत छेड़ दिया,",
            "हर रास्ते पर रोशनी सी बिखर गई,",
            "आज हवा ने हंस कर सलाम किया,",
        ),
        "middles": (
            "छोटी सी बात भी बड़ा जश्न बन गई।",
            "जिंदगी ने हल्का सा रंग और भर दिया।",
            "हर पल ने खुद को खजाना कह दिया।",
            "मन ने फिक्रों को पीछे छोड़ दिया।",
        ),
        "closers": (
            "आज जीने का मजा फिर याद आ गया।",
            "दिल ने खुलकर खुशी को गले लगा लिया।",
            "मुस्कुराहट ने हर गम को हल्का कर दिया।",
            "जिंदगी ने आज प्यारा सा तोहफा दे दिया।",
        ),
    },
    "motivational": {
        "openers": (
            "ठोकरों ने मुझे रुकना नहीं सिखाया,",
            "हिम्मत ने अंधेरों से रास्ता निकाला,",
            "सपनों ने आज फिर आवाज लगाई,",
            "मेहनत ने खामोशी में वादा कर लिया,",
        ),
        "middles": (
            "हर हार ने जीत का नया मतलब समझाया।",
            "जो चलता रहा, उसने मंजिल को पास बुलाया।",
            "हौसले ने डर को धीरे से हरा दिया।",
            "आज इरादों ने आसमान से बात कर ली।",
        ),
        "closers": (
            "बस चल, तेरा वक्त भी चमकेगा।",
            "मंजिल तेरे कदमों की आहट सुन रही है।",
            "आज से हर मुश्किल छोटी लगेगी।",
            "खुद पर यकीन रख, रास्ता बनेगा।",
        ),
    },
}


URDU_COMPOSED_FALLBACK: dict[str, dict[str, tuple[str, ...]]] = {
    "romantic": {
        "openers": (
            "تری نگاہ سے شام میں اجالا ہوا،",
            "ترے خیال نے دل کو نیا آسماں دیا،",
            "ترے لبوں کی صدا نے سکوت توڑ دیا،",
            "ترے نام سے دھڑکن میں مہک اتر آئی،",
        ),
        "middles": (
            "ہر ایک لمحہ ترے قرب کا بہانہ ہوا۔",
            "مری خاموشی کو بھی عشق کا ترانہ ہوا۔",
            "دل نے ہر راستے کو تیرا نشاں سمجھا۔",
            "سانس نے چپکے سے تیرا فسانہ کہا۔",
        ),
        "closers": (
            "محبت نے مرے لفظوں کو روشنی بخشی۔",
            "عشق نے روح میں اک تازہ دیا روشن کیا۔",
            "دل نے ترے نام سے سکون پا لیا۔",
            "خواب نے آج ترا عکس سنبھال رکھا ہے۔",
        ),
    },
    "sad": {
        "openers": (
            "شب نے پھر دل کو تنہا سا کر دیا،",
            "خامشی نے مری آنکھ سے سوال کیا،",
            "دل کے ویرانے میں درد ٹھہر سا گیا،",
            "یاد نے آج پھر در پہ صدا دی،",
        ),
        "middles": (
            "ہنسی کے پیچھے غم کا سمندر رہا۔",
            "ہر آشنا سا سایہ بھی بیگانہ لگا۔",
            "جو کہنا تھا وہ اشکوں میں ڈھل گیا۔",
            "وقت بھی میرے ساتھ چپ چاپ چلا۔",
        ),
        "closers": (
            "تنہائی نے مجھے پھر اپنا کہہ دیا۔",
            "دل نے درد کو بھی اپنی عادت بنا لیا۔",
            "یادوں کا بوجھ پلکوں تک آ گیا۔",
            "آج بھی دل نے ٹوٹ کر دعا کی۔",
        ),
    },
    "happy": {
        "openers": (
            "صبح نے مسکرا کر مرا نام لیا،",
            "دل نے خوشی کا نیا نغمہ چھیڑ دیا،",
            "ہر سمت روشنی کا گماں پھیل گیا،",
            "ہوا نے آج ہنس کر سلام کیا،",
        ),
        "middles": (
            "چھوٹی سی بات بھی جشن میں ڈھل گئی۔",
            "زندگی نے نیا رنگ سا بھر دیا۔",
            "ہر پل نے خود کو خزانہ کہا۔",
            "دل نے فکروں کو پیچھے چھوڑ دیا۔",
        ),
        "closers": (
            "آج جینے کا مزہ پھر یاد آ گیا۔",
            "مسکراہٹ نے ہر غم کو ہلکا کر دیا۔",
            "دل نے خوشی کو کھل کر گلے لگا لیا۔",
            "زندگی نے اک پیارا تحفہ دے دیا۔",
        ),
    },
    "motivational": {
        "openers": (
            "ٹھوکروں نے مجھے رکنا نہیں سکھایا،",
            "حوصلے نے اندھیروں سے راستہ نکالا،",
            "خوابوں نے آج پھر مجھے آواز دی،",
            "محنت نے خامشی میں وعدہ کیا،",
        ),
        "middles": (
            "ہر شکست نے فتح کا مطلب سمجھایا۔",
            "جو چلتا رہا اس نے منزل کو پاس پایا۔",
            "عزم نے خوف کو آہستہ سے ہرا دیا۔",
            "ارادوں نے آسماں سے بات کر لی۔",
        ),
        "closers": (
            "یقین رکھ، ترا وقت بھی روشن ہوگا۔",
            "منزل ترے قدموں کی آہٹ سن رہی ہے۔",
            "آج سے ہر مشکل آسان لگے گی۔",
            "خود پر بھروسا رکھ، راستہ بنے گا۔",
        ),
    },
}


def _composed_line_sets(
    normalized_mood: str,
    language_style: LanguageStyle,
) -> dict[str, tuple[str, ...]]:
    if language_style == "hinglish":
        style_lines = COMPOSED_FALLBACK_LINES["hinglish"]
        return style_lines.get(normalized_mood, style_lines["motivational"])
    if language_style == "urdu":
        return URDU_COMPOSED_FALLBACK.get(
            normalized_mood,
            URDU_COMPOSED_FALLBACK["motivational"],
        )
    return DEVANAGARI_COMPOSED_FALLBACK.get(
        normalized_mood,
        DEVANAGARI_COMPOSED_FALLBACK["motivational"],
    )


def _composed_demo_candidates(
    normalized_mood: str,
    keywords: str | None,
    language_style: LanguageStyle,
) -> list[str]:
    line_sets = _composed_line_sets(normalized_mood, language_style)
    keyword_lines = _fallback_keyword_lines(keywords, language_style)
    candidates = [
        _normalize_shayari("\n".join((opener, middle, keyword_line, closer)))
        for opener in line_sets["openers"]
        for middle in line_sets["middles"]
        for keyword_line in keyword_lines
        for closer in line_sets["closers"]
    ]
    random.shuffle(candidates)
    return candidates


def _shayari_signature(shayari: str) -> tuple[str, str, str]:
    lines = _normalize_shayari(shayari).splitlines()
    if not lines:
        return ("", "", "")
    return (
        lines[0] if len(lines) > 0 else "",
        lines[1] if len(lines) > 1 else "",
        lines[-1],
    )


def _keyword_lines(keyword_parts: list[str], language_style: LanguageStyle) -> list[str]:
    if language_style == "hinglish":
        wrappers = (
            "{keyword} ne dil mein narmi si bhar di.",
            "{keyword} ke saath yaadon ka safar chal pada.",
            "{keyword} ki khushboo se khwab saj gaye.",
            "{keyword} ne pyaar ko nayi awaaz de di.",
        )
    elif language_style == "urdu":
        wrappers = (
            "{keyword} نے دل میں نرمی سی بھر دی۔",
            "{keyword} کے ساتھ یادوں کا سفر چل پڑا۔",
            "{keyword} کی خوشبو سے خواب سنور گئے۔",
            "{keyword} نے عشق کو نئی صدا دے دی۔",
        )
    else:
        wrappers = (
            "{keyword} ने दिल में नर्मी सी भर दी।",
            "{keyword} के साथ यादों का सफर चल पड़ा।",
            "{keyword} की खुशबू से सपने संवर गए।",
            "{keyword} ने प्यार को नई आवाज दे दी।",
        )

    return [
        wrappers[index % len(wrappers)].format(keyword=keyword)
        for index, keyword in enumerate(keyword_parts[:4])
    ]


def _keyword_focused_candidates(
    templates: tuple[str, ...],
    keywords: str | None,
    language_style: LanguageStyle,
) -> list[str]:
    keyword_parts = _split_keywords(keywords)
    base_candidates = [
        _normalize_shayari(template.format(keyword_line=keyword_line))
        for template in templates
        for keyword_line in _fallback_keyword_lines(keywords, language_style)
    ]

    if len(keyword_parts) <= 1:
        return base_candidates

    lines_from_keywords = _keyword_lines(keyword_parts, language_style)
    candidates: list[str] = []
    for base in base_candidates:
        base_lines = base.splitlines()
        needed_mood_lines = max(0, 4 - len(lines_from_keywords))
        candidate_lines = [*base_lines[:needed_mood_lines], *lines_from_keywords]
        candidates.append(_normalize_shayari("\n".join(candidate_lines[:4])))

    rotated_keyword_lines = [*lines_from_keywords[1:], lines_from_keywords[0]]
    for base in base_candidates:
        base_lines = base.splitlines()
        needed_mood_lines = max(0, 4 - len(rotated_keyword_lines))
        candidate_lines = [*base_lines[:needed_mood_lines], *rotated_keyword_lines]
        candidates.append(_normalize_shayari("\n".join(candidate_lines[:4])))

    return candidates


def _hinglish_dataset_candidates(
    keywords: str | None,
    previous_shayaris: list[str] | None = None,
) -> list[str]:
    corpus = _load_hinglish_corpus()
    if not corpus:
        return []

    previous = {_normalize_shayari(item) for item in previous_shayaris or []}
    keyword_lines = _fallback_keyword_lines(keywords, "hinglish")
    candidates = []
    for couplet in corpus:
        lines = couplet.splitlines()
        if len(lines) < 2:
            continue
        for keyword_line in keyword_lines:
            candidate = _normalize_shayari(
                "\n".join((lines[0], lines[1], keyword_line, random.choice(corpus).splitlines()[-1]))
            )
            if candidate not in previous:
                candidates.append(candidate)
    random.shuffle(candidates)
    return candidates


URDU_DEMO_LINE_SETS: dict[str, dict[str, tuple[str, ...]]] = {
    "sad": {
        "openers": (
            "دل کی ویرانی میں اک خاموش صدا رہ گئی،",
            "رات بھر آنکھوں میں اشکوں کی گھٹا رہ گئی،",
            "تیرے جانے کے بعد ہر سمت اداسی بولی،",
            "خواب ٹوٹے تو فقط درد کی خوشبو نکلی،",
        ),
        "middles": (
            "ہر خوشی مجھ سے بہت دور کھڑی رہ گئی۔",
            "یاد نے دل کے دریچوں پہ دستک دی پھر۔",
            "سانس چلتی رہی مگر روح تھکی رہ گئی۔",
            "خامشی نے بھی مرا حال سنا دیا آخر۔",
        ),
        "closers": (
            "آج تنہائی نے پھر دامن تھام لیا۔",
            "غم نے چپکے سے مرا نام پکارا پھر سے۔",
            "دل نے ٹوٹ کر بھی دعا کرنا نہ چھوڑا۔",
            "آنکھ نے خواب کا آخری حرف بچا رکھا ہے۔",
        ),
    },
    "romantic": {
        "openers": (
            "تیری نگاہوں سے اترتا ہے اجالا دل میں،",
            "عشق نے چاند سا اک خواب رکھا دل میں،",
            "تیری خوشبو سے مری شام مہک اٹھتی ہے،",
            "نام تیرا ہو تو لفظوں میں نرمی آتی ہے،",
        ),
        "middles": (
            "ہر دھڑکن تجھے چپکے سے صدا دیتی ہے۔",
            "روح تک پیار کا اک رنگ اتر جاتا ہے۔",
            "دل ترے ذکر سے ہر بار سنور جاتا ہے۔",
            "خامشی بھی تری آہٹ کا گماں دیتی ہے۔",
        ),
        "closers": (
            "عشق نے آج بھی دل کو غزل بنا دیا۔",
            "تیری قربت نے مری دنیا روشن کر دی۔",
            "محبت نے مری روح کو نیا موسم دیا۔",
            "دل نے تیرے لیے ہر حرف دعا کر ڈالا۔",
        ),
    },
    "happy": {
        "openers": (
            "صبح نے مسکرا کر مرا نام لیا،",
            "دل نے خوشی کا نیا نغمہ چھیڑ دیا،",
            "ہر سمت روشنی کا گماں پھیل گیا،",
            "ہوا نے آج ہنس کر سلام کیا،",
        ),
        "middles": (
            "چھوٹی سی بات بھی جشن میں ڈھل گئی۔",
            "زندگی نے نیا رنگ سا بھر دیا۔",
            "ہر پل نے خود کو خزانہ کہا۔",
            "دل نے فکروں کو پیچھے چھوڑ دیا۔",
        ),
        "closers": (
            "آج جینے کا مزہ پھر یاد آ گیا۔",
            "مسکراہٹ نے ہر غم کو ہلکا کر دیا۔",
            "دل نے خوشی کو کھل کر گلے لگا لیا۔",
            "زندگی نے اک پیارا تحفہ دے دیا۔",
        ),
    },
    "motivational": {
        "openers": (
            "ٹھوکروں نے مجھے رکنا نہیں سکھایا،",
            "حوصلے نے اندھیروں سے راستہ نکالا،",
            "خوابوں نے آج پھر مجھے آواز دی،",
            "محنت نے خامشی میں وعدہ کیا،",
        ),
        "middles": (
            "ہر شکست نے فتح کا مطلب سمجھایا۔",
            "جو چلتا رہا اس نے منزل کو پاس پایا۔",
            "عزم نے خوف کو آہستہ سے ہرا دیا۔",
            "ارادوں نے آسماں سے بات کر لی۔",
        ),
        "closers": (
            "یقین رکھ، ترا وقت بھی روشن ہوگا۔",
            "منزل ترے قدموں کی آہٹ سن رہی ہے۔",
            "آج سے ہر مشکل آسان لگے گی۔",
            "خود پر بھروسا رکھ، راستہ بنے گا۔",
        ),
    },
    "nostalgic": {
        "openers": (
            "پرانی گلیوں کی خوشبو پھر چلی آئی،",
            "یاد نے بچپن کا اک در کھول دیا،",
            "گزرے لمحوں نے مرا ہاتھ تھام لیا،",
            "دل کی کتاب میں پرانی سیاہی مسکرائی،",
        ),
        "middles": (
            "کل کی آواز آج بھی پاس سنائی دی۔",
            "ہر منظر نے کوئی بھولا نام پکارا۔",
            "آنکھوں میں وہی موسم اتر آیا پھر۔",
            "دل نے وقت کو تھوڑی دیر روک لیا۔",
        ),
        "closers": (
            "یادوں نے آج محفل سی سجا دی۔",
            "ماضی نے پھر سے دل کو اپنا بنا لیا۔",
            "ایک پرانا خواب پھر روشن ہو گیا۔",
            "کل آج بھی میرے ساتھ چلتا رہا۔",
        ),
    },
    "angry": {
        "openers": (
            "اب خامشی کو مری کمزوری نہ سمجھ،",
            "صبر کی حد سے آگے نہ آزما مجھے،",
            "دل کے طوفاں کو معمولی نہ جان،",
            "لہجے میں جو آگ ہے بے سبب نہیں،",
        ),
        "middles": (
            "ہر زخم نے مجھے بولنا سکھایا ہے۔",
            "وقت نے میرے لہجے کو جواب بنا دیا۔",
            "حق کی آواز کبھی دبتی نہیں۔",
            "آنکھوں میں اب خوف نہیں، فیصلہ ہے۔",
        ),
        "closers": (
            "اب ہر لفظ اپنا حساب مانگے گا۔",
            "جو سچ ہے وہ آخر سامنے آئے گا۔",
            "میری چپ بھی اب سوال کرے گی۔",
            "وقت جواب دے گا، میں نہیں جھکوں گا۔",
        ),
    },
    "heartbroken": {
        "openers": (
            "وفا کے بدلے میں تنہائی ملی،",
            "جسے اپنا کہا وہی دور نکل گیا،",
            "دل آئینہ تھا، خاموش بکھر گیا،",
            "محبت نے عجیب امتحان لیا،",
        ),
        "middles": (
            "ہر خواب نے آنکھوں سے کنارہ کر لیا۔",
            "یاد نے درد کو اپنا گھر بنا لیا۔",
            "روح نے چپکے سے سب کچھ سہہ لیا۔",
            "لب ہنسے مگر دل روتا رہا۔",
        ),
        "closers": (
            "اب یادیں ہی مرہم بن کر رہتی ہیں۔",
            "دل نے ٹوٹ کر بھی اسے دعا دی۔",
            "محبت کا زخم آج بھی تازہ ہے۔",
            "خاموشی نے میرا حال کہہ دیا۔",
        ),
    },
    "friendship": {
        "openers": (
            "یاری میں کوئی شرط نہیں رکھی جاتی،",
            "دوستی دل کی روشنی بن کر آتی ہے،",
            "سچا دوست ہو تو سفر آسان لگتا ہے،",
            "یار کی ہنسی میں سکون چھپا ہوتا ہے،",
        ),
        "middles": (
            "دل کی بات دل سے کہی جاتی ہے۔",
            "دوری بھی رشتے کو کم نہیں کرتی۔",
            "غم کے موسم میں کندھا بن جاتا ہے۔",
            "ہر مشکل میں ساتھ نبھاتا ہے۔",
        ),
        "closers": (
            "سچے دوست تقدیر سے ملتے ہیں۔",
            "ایسے رشتے عمر بھر دعا بنتے ہیں۔",
            "دوستی دل کا سب سے روشن گھر ہے۔",
            "یار ساتھ ہو تو راستہ خوبصورت ہے۔",
        ),
    },
}


URDU_GENERIC_KEYWORD_LINES: tuple[str, ...] = (
    "دل نے خاموشی میں اک نیا فسانہ لکھا۔",
    "رات نے خوابوں کو نرمی سے صدا دی۔",
    "یاد نے دل کے دریچے پھر سے کھول دیے۔",
    "چاندنی نے لفظوں کو نیا رنگ بخشا۔",
    "ہوا نے دل کی اداسی کو نغمہ کر دیا۔",
    "آنکھوں نے بے صدا اک راز کہہ دیا۔",
)


def _urdu_demo_keyword_lines(keywords: str | None) -> tuple[str, ...]:
    keyword_parts = [
        keyword
        for keyword in _split_keywords(keywords)
        if _is_urdu_script_only(keyword)
    ]
    if not keyword_parts:
        return URDU_GENERIC_KEYWORD_LINES

    wrappers = (
        "{keyword} کا ذکر بھی دل کو چھو گیا۔",
        "{keyword} نے خاموشی کو نئی صدا دی۔",
        "{keyword} کی خوشبو سے خواب سنور گئے۔",
        "{keyword} سے ہر لمحہ کچھ اور گہرا ہوا۔",
        "{keyword} نے نگاہوں میں نیا منظر رکھ دیا۔",
        "{keyword} نے لفظوں کو نرم روشنی دی۔",
    )
    return tuple(
        wrappers[index % len(wrappers)].format(keyword=keyword)
        for index, keyword in enumerate(keyword_parts[:4])
    )


def _urdu_demo_candidates(normalized_mood: str, keywords: str | None) -> list[str]:
    line_sets = URDU_DEMO_LINE_SETS.get(
        normalized_mood,
        URDU_DEMO_LINE_SETS["motivational"],
    )
    candidates = [
        _normalize_shayari("\n".join((opener, middle, keyword_line, closer)))
        for opener in line_sets["openers"]
        for middle in line_sets["middles"]
        for keyword_line in _urdu_demo_keyword_lines(keywords)
        for closer in line_sets["closers"]
    ]
    random.shuffle(candidates)
    return [candidate for candidate in candidates if _is_urdu_script_only(candidate)]


def _generate_urdu_demo_shayari(
    mood: str,
    keywords: str | None,
    previous_shayaris: list[str] | None = None,
) -> str:
    normalized_mood = mood.strip().lower()
    previous = {_normalize_shayari(item) for item in previous_shayaris or []}
    previous_signatures = {_shayari_signature(item) for item in previous_shayaris or []}
    candidates = _urdu_demo_candidates(normalized_mood, keywords)
    fresh_signature_candidates = [
        candidate
        for candidate in candidates
        if candidate not in previous and _shayari_signature(candidate) not in previous_signatures
    ]
    if fresh_signature_candidates:
        return random.choice(fresh_signature_candidates)

    fresh_candidates = [candidate for candidate in candidates if candidate not in previous]
    if fresh_candidates:
        return random.choice(fresh_candidates)

    return random.choice(candidates)


def generate_demo_shayari(
    mood: str,
    keywords: str | None,
    language_style: LanguageStyle,
    previous_shayaris: list[str] | None = None,
) -> str:
    normalized_mood = mood.strip().lower()
    if language_style == "urdu":
        return _generate_urdu_demo_shayari(mood, keywords, previous_shayaris)

    style_templates = FALLBACK_SHAYARIS[language_style]
    templates = style_templates.get(normalized_mood, style_templates["motivational"])
    previous = {_normalize_shayari(item) for item in previous_shayaris or []}
    previous_third_lines = {
        lines[2]
        for item in previous_shayaris or []
        if len(lines := _normalize_shayari(item).splitlines()) >= 3
    }
    previous_signatures = {_shayari_signature(item) for item in previous_shayaris or []}
    candidates = _composed_demo_candidates(normalized_mood, keywords, language_style)
    if language_style != "urdu":
        candidates = [
            *candidates,
            *_keyword_focused_candidates(templates, keywords, language_style),
        ]
    if language_style == "hinglish":
        dataset_candidates = _hinglish_dataset_candidates(keywords, previous_shayaris)
        if dataset_candidates and normalized_mood in {"sad", "heartbroken", "nostalgic"}:
            candidates = dataset_candidates
        else:
            candidates = [*candidates, *dataset_candidates]
    fresh_signature_candidates = [
        candidate
        for candidate in candidates
        if candidate not in previous and _shayari_signature(candidate) not in previous_signatures
    ]
    if fresh_signature_candidates:
        return random.choice(fresh_signature_candidates)

    fresh_third_line_candidates = [
        candidate
        for candidate in candidates
        if len(lines := candidate.splitlines()) < 3 or lines[2] not in previous_third_lines
    ]
    if fresh_third_line_candidates:
        return random.choice(fresh_third_line_candidates)

    fresh_candidates = [
        candidate for candidate in candidates if candidate not in previous
    ]
    if fresh_candidates:
        return random.choice(fresh_candidates)

    base_lines = random.choice(candidates).splitlines()
    closing_lines = {
        "hindi": (
            "आज लफ्जों ने नया रास्ता चुना।",
            "दिल ने फिर अपना अंदाज लिखा।",
            "खामोशी ने भी आज गीत सा कहा।",
            "इस एहसास ने नया रंग भर दिया।",
        ),
        "hinglish": (
            "Aaj lafzon ne ek naya raasta chuna.",
            "Dil ne phir se apna andaaz likha.",
            "Khamoshi ne bhi aaj geet sa kaha.",
            "Is ehsaas ne naya rang bhar diya.",
        ),
        "urdu": (
            "آج لفظوں نے نیا راستہ چنا۔",
            "دل نے پھر اپنا انداز لکھا۔",
            "خاموشی نے بھی آج نغمہ سا کہا۔",
            "اس احساس نے نئی رونق بھر دی۔",
        ),
    }
    for closing_line in closing_lines[language_style]:
        variant = _normalize_shayari("\n".join([*base_lines[:3], closing_line]))
        if variant not in previous:
            return variant
    return _normalize_shayari("\n".join([*base_lines[:3], random.choice(closing_lines[language_style])]))


def _normalize_shayari(shayari: str) -> str:
    return "\n".join(line.strip() for line in shayari.strip().splitlines() if line.strip())


def _add_mood_emojis(shayari: str, mood: str) -> str:
    emojis = MOOD_LINE_EMOJIS.get(mood.strip().lower(), DEFAULT_LINE_EMOJIS)
    lines = _normalize_shayari(shayari).splitlines()
    return "\n".join(
        f"{line} {emojis[index % len(emojis)]}"
        for index, line in enumerate(lines)
    )


def _language_instruction(language_style: LanguageStyle) -> str:
    instructions = {
        "hindi": "Use pure Hindi in Devanagari script.",
        "hinglish": "Use natural Hinglish with Hindi emotion and Romanized Hindi words.",
        "urdu": (
            "Use only Urdu language in Urdu Nastaliq/Arabic script. Do not use Hindi, "
            "Devanagari, Hinglish, Roman Urdu, English, or Latin-script words."
        ),
    }
    return instructions[language_style]


def build_prompt(
    mood: str,
    keywords: str | None,
    language_style: LanguageStyle,
    previous_shayaris: list[str] | None = None,
    variation_token: str | None = None,
) -> str:
    keyword_line = _prepare_keywords_for_prompt(keywords, language_style)
    previous_block = ""
    if previous_shayaris:
        previous_text = "\n---\n".join(previous_shayaris[:5])
        previous_block = (
            "\nDo not repeat or closely paraphrase any of these recent shayaris:\n"
            f"{previous_text}\n"
        )
    token = variation_token or secrets.token_hex(4)
    urdu_style_block = (
        _urdu_style_reference(previous_shayaris)
        if language_style == "urdu"
        else ""
    )
    hinglish_style_block = _hinglish_style_reference(
        previous_shayaris,
        language_style,
    )

    return f"""
Write a short, original Shayari for the mood: {mood.strip()}.

Requirements:
- Exactly 4 lines.
- Make it emotionally resonant, polished, and suitable for a public demo.
- {keyword_line}
- {_language_instruction(language_style)}
- Fresh variation token: {token}. Use it only to choose a new poetic angle; do not include it in the output.
- Make this generation noticeably different from previous outputs for the same mood, keywords, and language.
- Use a different central image, metaphor, wording, and closing line from the recent outputs.
- Do not copy known poems, lyrics, or famous couplets.
- Return ONLY the shayari text.
- No title, no explanation, no preamble, no markdown.
{previous_block}
{hinglish_style_block}
{urdu_style_block}
""".strip()


def generate_shayari(
    mood: str,
    keywords: str | None,
    language_style: LanguageStyle,
    previous_shayaris: list[str] | None = None,
) -> str:
    """Generate a random shayari using the built-in datasets and templates only.

    This intentionally makes no network or AI-provider calls. The existing
    Hindi, Hinglish, and Urdu corpus/template composer remains the generator.
    """
    shayari = generate_demo_shayari(
        mood=mood,
        keywords=keywords,
        language_style=language_style,
        previous_shayaris=previous_shayaris,
    )
    return _add_mood_emojis(shayari, mood)
