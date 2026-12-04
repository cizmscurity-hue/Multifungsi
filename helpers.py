import re
import json
import hashlib
import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from config import OWNER_ID

_scraper_registry: list = []
_panel_tasks: dict = {}
_bot_app = None

PREMIUM_PHONE_EMOJI = "6190473420426191462"

E_THUNDER    = ("5224607267797606837", "⚡")
E_PHONE      = ("5258337316715373336", "📱")
E_BUBBLE     = ("5260535596941582167", "💬")
E_REFRESH    = ("5244758760429213978", "🔄")
E_GET_NUM    = ("5258389041006518073", "📲")
E_GET_FILE   = ("6203886371363364022", "📥")
E_INFO       = ("5458603043203327669", "ℹ️")
E_OTP_GROUP  = ("5253742260054409879", "💬")
E_MANAGE     = ("5231200819986047254", "⚙️")
E_OWNER      = ("5217822164362739968", "👑")
E_ADMIN_BTN  = ("5330237710655306682", "📱")
E_SPARKLE    = ("6134191301396012694", "✨")
E_NEW        = ("5886306834410640699", "🆕")
E_STAR       = ("5956148757899776734", "⭐")
E_CANCEL     = ("5210952531676504517", "❌")
E_ADD        = ("5258108352008823107", "➕")
E_ADM_ADD    = ("5274008024585871702", "➕")
E_BACK       = ("5258236805890710909", "🔙")
E_TRASH      = ("5258130763148172425", "🗑")
E_DONE       = ("5276032951342088188", "✅")
E_UP         = ("5415655814079723871", "⬆️")
E_SIREN      = ("5395695537687123235", "🚨")
E_CALENDAR   = ("5413879192267805083", "📅")
E_EXPLODE    = ("5276032951342088188", "💥")
E_COPY_OTP   = ("5258476306152038031", "🔑")
E_NUMBER_BOT = ("6204108584381322968", "📱")
E_OTHERS     = ("5341715473882955310", "📦")
E_FLAG       = ("5816769540066906278", "🌐")
E_ON         = ("5416081784641168838", "🟢")
E_OFF        = ("5411225014148014586", "🔴")
E_EDIT       = ("5258331647358540449", "✏️")
E_PANEL_ICO  = ("5416081784641168838", "🖥️")


def e(emoji_id: str, fallback: str, use_prem: bool = True) -> str:
    if use_prem and emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
    return fallback


PREFIXES = {
        "1242":["BAHAMA","🇧🇸","5294031587321600012"],"1246":["BARBADOS","🇧🇧","5294526187165471742"],
    "1268":["ANTIGUA DAN BARBUDA","🇦🇬","5294005972136647964"],"1284":["BRITISH VIRGIN ISLANDS","🇻🇬",""],
    "1473":["GRENADA","🇬🇩","5976327201451153966"],
    "1758":["SAINT LUCIA","🇱🇨","5976475772959857175"],"1767":["DOMINIKA","🇩🇲","5294485513825178032"],
    "1784":["SAINT VINCENT DAN GRENADINE","🇻🇨","5976353941917538351"],"1809":["REPUBLIK DOMINIKA","🇩🇴","5294522197140857947"],
    "1868":["TRINIDAD DAN TOBAGO","🇹🇹","5294362935458548705"],"1869":["SAINT KITTS DAN NEVIS","🇰🇳","5976520505044244501"],
    "1876":["JAMAIKA","🇯🇲","5294505107465982830"],
    "211":["SUDAN SELATAN","🇸🇸","5976604952691218010"],"212":["MAROKO","🇲🇦","5292108962391414885"],
    "213":["ALJAZAIR","🇩🇿","5294048127240655242"],"216":["TUNISIA","🇹🇳","5294484680601521871"],
    "218":["LIBYA","🇱🇾","5291858711826946840"],"220":["GAMBIA","🇬🇲","5294399820637688352"],
    "221":["SENEGAL","🇸🇳","5292087023698466689"],"222":["MAURITANIA","🇲🇷","5294429743674840973"],
    "223":["MALI","🇲🇱","5292086972158858331"],"224":["GUINEA","🇬🇳","5291892096607739008"],
    "225":["IVORY COAST","🇨🇮","5293991322003200135"],"226":["BURKINA FASO","🇧🇫","5294153164960848949"],
    "227":["NIGER","🇳🇪","5291809418487290691"],"228":["TOGO","🇹🇬","5294097669688415562"],
    "229":["BENIN","🇧🇯","5293984969746566866"],"230":["MAURITIUS","🇲🇺","5294127824653797277"],
    "231":["LIBERIA","🇱🇷","5291793810576137439"],"232":["SIERRA LEONE","🇸🇱","5294494314213167952"],
    "233":["GHANA","🇬🇭","5294347396266873249"],"234":["NIGERIA","🇳🇬","5294456308047563965"],
    "235":["CHAD","🇹🇩","5291780728105753403"],"236":["REPUBLIK AFRIKA TENGAH","🇨🇫","5294210571493724819"],
    "237":["KAMERUN","🇨🇲","5291997306126626950"],"238":["TANJUNG VERDE","🇨🇻","5292203503211535593"],
    "239":["SAO TOME DAN PRINCIPE","🇸🇹","5292183188016222701"],"240":["GUINEA KHATULISTIWA","🇬🇶","5292170045416297012"],
    "241":["GABON","🇬🇦","5294321325815389139"],"242":["REPUBLIK KONGO","🇨🇬","5294035229453865597"],
    "243":["REPUBLIK DEMOKRATIK KONGO","🇨🇩","5976337234494757335"],"244":["ANGOLA","🇦🇴","5294516785482062829"],
    "245":["GUINEABISSAU","🇬🇼","5294409819321550432"],"248":["SEYCHELLES","🇸🇨","5291891186074672309"],
    "249":["SUDAN","🇸🇩","5294177148058228060"],"250":["RWANDA","🇷🇼","5294191265615729158"],
    "251":["ETIOPIA","🇪🇹","5292245976143124155"],"252":["SOMALIA","🇸🇴","5294058817414255960"],
    "254":["KENYA","🇰🇪","5292111852904416801"],"255":["TANZANIA","🇹🇿","5292146096678658977"],
    "256":["UGANDA","🇺🇬","5294192317882716626"],"257":["BURUNDI","🇧🇮","5294051631933967760"],
    "258":["MOZAMBIK","🇲🇿","5294086708931874940"],"260":["ZAMBIA","🇿🇲","5294100109229838880"],
    "261":["MADAGASKAR","🇲🇬","5291991568050312348"],"263":["ZIMBABWE","🇿🇼","5294422158762592930"],
    "264":["NAMIBIA","🇳🇦","5292021761670404922"],"265":["MALAWI","🇲🇼","5294241881805312589"],
    "266":["LESOTHO","🇱🇸","5292040693886247604"],"267":["BOTSWANA","🇧🇼","5294026179957772585"],
    "268":["ESWATINI","🇸🇿","5294312482477724867"],"269":["KOMORO","🇰🇲","5294351381996521508"],
    "291":["ERITREA","🇪🇷","5291922054004625949"],
    "351":["PORTUGAL","🇵🇹","5294436555492973610"],"352":["LUKSEMBURG","🇱🇺","5294423709245787718"],
    "353":["IRLANDIA","🇮🇪","5294471971793293647"],"354":["ISLANDIA","🇮🇸","5294354358408859664"],
    "355":["ALBANIA","🇦🇱","5294202819077756005"],"356":["MALTA","🇲🇹","5294532213004588353"],
    "357":["SIPRUS","🇨🇾","5294062721539526918"],"358":["FINLANDIA","🇫🇮","5294049961191690629"],
    "359":["BULGARIA","🇧🇬","5294308947719640437"],"370":["LITUANIA","🇱🇹","5294343084119708700"],
    "371":["LATVIA","🇱🇻","5292236016113966127"],"372":["ESTONIA","🇪🇪","5291951143818123103"],
    "373":["MOLDOVA","🇲🇩","5294158486425325375"],"374":["ARMENIA","🇦🇲","5291978717508164018"],
    "375":["BELARUS","🇧🇾","5294134426018536120"],"376":["ANDORRA","🇦🇩","5294215205763434181"],
    "377":["MONAKO","🇲🇨","5294378161117614233"],"378":["SAN MARINO","🇸🇲","5292147350809106831"],
    "379":["VATIKAN","🇻🇦","5976413624783083695"],"380":["UKRAINA","🇺🇦","5294263837678131580"],
    "381":["SERBIA","🇷🇸","5294458584380230360"],"382":["MONTENEGRO","🇲🇪","5976333948844776590"],
    "383":["KOSOVO","🇽🇰","5976633286590470030"],"385":["KROASIA","🇭🇷","5291999676948569127"],
    "386":["SLOVENIA","🇸🇮","5294279359689938006"],"387":["BOSNIA DAN HERZEGOVINA","🇧🇦","5976670657100913091"],
    "389":["MAKEDONIA UTARA","🇲🇰","5976441816948417573"],"420":["CEKO","🇨🇿","5294242852467923382"],
    "421":["SLOWAKIA","🇸🇰","5294538440707166931"],"423":["LIECHTENSTEIN","🇱🇮","5976793342841725198"],
    "501":["BELIZE","🇧🇿","5294171848068584842"],"502":["GUATEMALA","🇬🇹","5976766731224358097"],
    "503":["EL SALVADOR","🇸🇻","5294337307388695687"],"504":["HONDURAS","🇭🇳","5291901034434682297"],
    "505":["NIKARAGUA","🇳🇮","5294240825243358100"],"506":["KOSTA RIKA","🇨🇷","5292063805105263554"],
    "507":["PANAMA","🇵🇦","5976690366705834196"],"509":["HAITI","🇭🇹","5292045130587462814"],
    "591":["BOLIVIA","🇧🇴","5294201479047957700"],"592":["GUYANA","🇬🇾","5292062692708736193"],
    "593":["EKUADOR","🇪🇨","5292083733753517221"],"595":["PARAGUAY","🇵🇾","5294525611639852679"],
    "597":["SURINAME","🇸🇷","5294396668131692138"],"598":["URUGUAY","🇺🇾","5291928449210932974"],
    "670":["TIMOR LESTE","🇹🇱","5976365791732310085"],"673":["BRUNEI DARUSSALAM","🇧🇳","5292098293692650297"],
    "674":["NAURU","🇳🇷","5294463274484521342"],"675":["PAPUA NUGINI","🇵🇬","5291917995260533077"],
    "676":["TONGA","🇹🇴","5294283689016973348"],"677":["KEPULAUAN SOLOMON","🇸🇧","5294283890880433237"],
    "678":["VANUATU","🇻🇺","5294448585696368047"],"679":["FIJI","🇫🇯","5978868701103920957"],
    "680":["PALAU","🇵🇼","5976497857681693092"],"685":["SAMOA","🇼🇸","5976637886500444833"],
    "686":["KIRIBATI","🇰🇮","5976401719133739607"],"691":["MIKRONESIA","🇫🇲","5291838156113470124"],
    "692":["KEPULAUAN MARSHALL","🇲🇭","5294180730060954484"],
    "850":["KOREA UTARA","🇰🇵","5294193812531333564"],"855":["KAMBOJA","🇰🇭","5294225191562400452"],
    "856":["LAOS","🇱🇦","5291981530711746037"],"880":["BANGLADESH","🇧🇩","5291824687096027834"],
    "960":["MALADEWA","🇲🇻","5292004203844097218"],"961":["LEBANON","🇱🇧","5294193108156699621"],
    "962":["YORDANIA","🇯🇴","5291988613112814801"],"963":["SURIAH","🇸🇾","5294013428199869487"],
    "964":["IRAK","🇮🇶","5294325010897327367"],"965":["KUWAIT","🇰🇼","5292066437920218075"],
    "966":["ARAB SAUDI","🇸🇦","5294163983983463099"],"967":["YAMAN","🇾🇪","5294058972033076492"],
    "968":["OMAN","🇴🇲","5291813666209946812"],"970":["PALESTINA","🇵🇸","5294289826525238172"],
    "971":["UNI EMIRAT ARAB","🇦🇪","5294314831824835370"],"972":["ISRAEL","🇮🇱","5294069056616289553"],
    "973":["BAHRAIN","🇧🇭","5294108398516720753"],"974":["QATAR","🇶🇦","5292166360334357676"],
    "975":["BHUTAN","🇧🇹","5294121983498277263"],"976":["MONGOLIA","🇲🇳","5294316532631883496"],
    "977":["NEPAL","🇳🇵","5294458756178924088"],"992":["TAJIKISTAN","🇹🇯","5294120269806328883"],
    "993":["TURKMENISTAN","🇹🇲","5294098958178603764"],"994":["AZERBAIJAN","🇦🇿","5294323533428579078"],
    "995":["GEORGIA","🇬🇪","5294349389131697267"],"996":["KIRGISTAN","🇰🇬","5292091954320922577"],
    "998":["UZBEKISTAN","🇺🇿","5294217645304864345"],"1":["AMERIKA SERIKAT","🇺🇸","5294244076533600593"],"20":["MESIR","🇪🇬","5293992082212409502"],
    "27":["AFRIKA SELATAN","🇿🇦","5294325281480266304"],"30":["YUNANI","🇬🇷","5291948395039054764"],
    "31":["BELANDA","🇳🇱","5291917797692042265"],"32":["BELGIA","🇧🇪","5291774466043435275"],
    "33":["PRANCIS","🇫🇷","5291817660529533837"],"34":["SPANYOL","🇪🇸","5294513087515216901"],
    "36":["HUNGARIA","🇭🇺","5294229581018975260"],"39":["ITALIA","🇮🇹","5291826830284709120"],
    "40":["RUMANIA","🇷🇴","5294107724206856227"],"41":["SWISS","🇨🇭","5291791748991835084"],
    "43":["AUSTRIA","🇦🇹","5291975174160145850"],"44":["BRITANIA RAYA","🇬🇧","5293993521026453119"],
    "45":["DENMARK","🇩🇰","5294531860817268837"],"46":["SWEDIA","🇸🇪","5291737091238026321"],
    "47":["NORWEGIA","🇳🇴","5291761718580502030"],"48":["POLANDIA","🇵🇱","5292190970496963836"],
    "49":["JERMAN","🇩🇪","5292013274815028523"],"51":["PERU","🇵🇪","5292099427564018941"],
    "52":["MEKSIKO","🇲🇽","5294535073452809778"],"53":["KUBA","🇨🇺","5291963947115631526"],
    "54":["ARGENTINA","🇦🇷","5292208210495689627"],"55":["BRASIL","🇧🇷","5291892229751723900"],
    "56":["CHILI","🇨🇱","5294231037012888049"],"57":["KOLOMBIA","🇨🇴","5294010206974397371"],
    "58":["VENEZUELA","🇻🇪","5294476442854247878"],"60":["MALAYSIA","🇲🇾","5291858351049696702"],
    "61":["AUSTRALIA","🇦🇺","5294444247779399477"],"62":["INDONESIA","🇮🇩","5294378161117614233"],
    "63":["FILIPINA","🇵🇭","5291798075478661634"],"64":["SELANDIA BARU","🇳🇿","5294189019347833274"],
    "65":["SINGAPURA","🇸🇬","5294451304410663668"],"66":["THAILAND","🇹🇭","5293994384314882755"],
    "7":["RUSIA","🇷🇺","5294335323113807278"],"81":["JEPANG","🇯🇵","5291799063321139445"],
    "82":["KOREA SELATAN","🇰🇷","5294408281723262763"],"84":["VIETNAM","🇻🇳","5294235963340379688"],
    "86":["TIONGKOK","🇨🇳","5294068833277990704"],"90":["TURKI","🇹🇷","5293993400767367408"],
    "91":["INDIA","🇮🇳","5291933173674957761"],"92":["PAKISTAN","🇵🇰","5291825606219029010"],
    "93":["AFGHANISTAN","🇦🇫","5291937511591925566"],"94":["SRI LANKA","🇱🇰","5292102670264328257"],
    "95":["MYANMAR","🇲🇲","5294254478944393569"],"98":["IRAN","🇮🇷","5294220170745630736"], 
}

country_data: Dict[str, Dict] = {
    code: {"name": info[0], "flag": info[1], "custom_emoji_id": info[2]}
    for code, info in PREFIXES.items()
}


SERVICES = [
    {"keys":["whatsapp","واتساب","wtsapp","wa"],                    "tag":"WHATSAPP",    "fallback":"📱", "id":"5334998226636390258"},
    {"keys":["telegram","تيليجرام","tg"],                           "tag":"TELEGRAM",    "fallback":"✈️", "id":"5330237710655306682"},
    {"keys":["instagram","ig","انستقرام"],                          "tag":"INSTAGRAM",   "fallback":"📸", "id":"5319160079465857105"},
    {"keys":["facebook","fb","meta","فيسبوك"],                      "tag":"FACEBOOK",    "fallback":"📘", "id":"5323261730283863478"},
    {"keys":["tiktok"],                                             "tag":"TIKTOK",      "fallback":"🎵", "id":"5327982530702359565"},
    {"keys":["twitter","x.com"],                                    "tag":"TWITTER",     "fallback":"🐦", "id":"5330337435500951363"},
    {"keys":["youtube"],                                            "tag":"YOUTUBE",     "fallback":"▶️", "id":"5334681713316479679"},
    {"keys":["discord"],                                            "tag":"DISCORD",     "fallback":"🎮", "id":"5325612636467903082"},
    {"keys":["tinder"],                                             "tag":"TINDER",      "fallback":"🔥", "id":"5328029650788563621"},
    {"keys":["bumble"],                                             "tag":"BUMBLE",      "fallback":"🐝", "id":"5323764984486837459"},
    {"keys":["line"],                                               "tag":"LINE",        "fallback":"💬", "id":"5323608076446613036"},
    {"keys":["wechat"],                                             "tag":"WECHAT",      "fallback":"💬", "id":"5330081305126255700"},
    {"keys":["snapchat"],                                           "tag":"SNAPCHAT",    "fallback":"👻", "id":"5330248916224983855"},
    {"keys":["kakao","kakaotalk"],                                  "tag":"KAKAOTALK",   "fallback":"🟡", "id":"5334933574493683027"},
    {"keys":["viber"],                                              "tag":"VIBER",       "fallback":"📞", "id":"5332449498553663205"},
    {"keys":["skype"],                                              "tag":"SKYPE",       "fallback":"☁️", "id":"5328175271654736902"},
    {"keys":["signal"],                                             "tag":"SIGNAL",      "fallback":"🔵", "id":"5328050550099427291"},
    {"keys":["linkedin"],                                           "tag":"LINKEDIN",    "fallback":"💼", "id":"5346024520081751155"},
    {"keys":["twitch"],                                             "tag":"TWITCH",      "fallback":"🟣", "id":"5334678011054669335"},
    {"keys":["reddit"],                                             "tag":"REDDIT",      "fallback":"👽", "id":"5330321861949539755"},
    {"keys":["pinterest"],                                          "tag":"PINTEREST",   "fallback":"📌", "id":"5346103513120258857"},
    {"keys":["vk","vkontakte"],                                     "tag":"VK",          "fallback":"🔵", "id":"5334853932915114338"},
    {"keys":["qq"],                                                 "tag":"QQ",          "fallback":"🐧", "id":"5328064671951896068"},
    {"keys":["weibo"],                                              "tag":"WEIBO",       "fallback":"👁️", "id":"5332823323917173335"},
    {"keys":["gmail"],                                              "tag":"GMAIL",       "fallback":"📧", "id":"5373246052868571826"},
    {"keys":["google"],                                             "tag":"GOOGLE",      "fallback":"🌐", "id":"5359758030198031389"},
    {"keys":["apple","icloud"],                                     "tag":"APPLE",       "fallback":"🍏", "id":"5334955749409834455"},
    {"keys":["microsoft","outlook","hotmail","live"],               "tag":"MICROSOFT",   "fallback":"🪟", "id":"5370857634440170316"},
    {"keys":["amazon","aws"],                                       "tag":"AMAZON",      "fallback":"🛒", "id":"5346056560537779652"},
    {"keys":["github"],                                             "tag":"GITHUB",      "fallback":"🐱", "id":"5346181118884331907"},
    {"keys":["chatgpt","openai"],                                   "tag":"CHATGPT",     "fallback":"🤖", "id":"5359726582447487916"},
    {"keys":["slack"],                                              "tag":"SLACK",       "fallback":"💬", "id":"5363899233369868662"},
    {"keys":["notion"],                                             "tag":"NOTION",      "fallback":"📓", "id":"5364199932620194408"},
    {"keys":["zoom"],                                               "tag":"ZOOM",        "fallback":"📹", "id":"5334932883003949665"},
    {"keys":["netflix"],                                            "tag":"NETFLIX",     "fallback":"🎬", "id":"5318911503938634641"},
    {"keys":["spotify"],                                            "tag":"SPOTIFY",     "fallback":"🎧", "id":"5346074681004801565"},
    {"keys":["disney"],                                             "tag":"DISNEY",      "fallback":"🏰", "id":"5332394707655869572"},
    {"keys":["hulu"],                                               "tag":"HULU",        "fallback":"📺", "id":"5346024142124633117"},
    {"keys":["steam"],                                              "tag":"STEAM",       "fallback":"💨", "id":"5373144051690258848"},
    {"keys":["playstation","sony"],                                 "tag":"PLAYSTATION", "fallback":"🎮", "id":"5373306783706137993"},
    {"keys":["xbox"],                                               "tag":"XBOX",        "fallback":"🎮", "id":"5373019729566908647"},
    {"keys":["capcut"],                                             "tag":"CAPCUT",      "fallback":"✂️", "id":"5364339557712020484"},
    {"keys":["shopee"],                                             "tag":"SHOPEE",      "fallback":"🛍️", "id":"5373265917092316632"},
    {"keys":["paypal"],                                             "tag":"PAYPAL",      "fallback":"💳", "id":"5364111181415996352"},
    {"keys":["binance"],                                            "tag":"BINANCE",     "fallback":"💱", "id":"5359584650958226302"},
    {"keys":["tether","usdt"],                                      "tag":"TETHER",      "fallback":"🪙", "id":"5359437015752401733"},
    {"keys":["ethereum","eth"],                                     "tag":"ETHEREUM",    "fallback":"🪙", "id":"5359321266383766546"},
    {"keys":["mastercard"],                                         "tag":"MASTERCARD",  "fallback":"💳", "id":"5364036341610858181"},
    {"keys":["visa"],                                               "tag":"VISA",        "fallback":"💳", "id":"5364075889669718872"},
    {"keys":["stripe"],                                             "tag":"STRIPE",      "fallback":"💳", "id":"5346259862814734771"},
    {"keys":["douyin"],                                             "tag":"DOUYIN",      "fallback":"🎵", "id":"5327982530702359565"},
    {"keys":["kwai"],                                               "tag":"KWAI",        "fallback":"📹", "id":"5334932883003949665"},
    {"keys":["likee"],                                              "tag":"LIKEE",       "fallback":"❤️", "id":"5334932883003949665"},
    {"keys":["bigo","bigolive"],                                    "tag":"BIGO LIVE",   "fallback":"🎙️", "id":"5332449498553663205"},
    {"keys":["airbnb"],                                             "tag":"AIRBNB",      "fallback":"🏠", "id":"5334932883003949665"},
    {"keys":["booking"],                                            "tag":"BOOKING",     "fallback":"🏨", "id":"5334932883003949665"},
    {"keys":["dropbox"],                                            "tag":"DROPBOX",     "fallback":"📦", "id":"5334932883003949665"},
    {"keys":["figma"],                                              "tag":"FIGMA",       "fallback":"🎨", "id":"5364199932620194408"},
    {"keys":["upwork"],                                             "tag":"UPWORK",      "fallback":"💼", "id":"5346024520081751155"},
    {"keys":["patreon"],                                            "tag":"PATREON",     "fallback":"🎗️", "id":"5334932883003949665"},
]

DOMAIN_MAP = [
    (["wa.me","whatsapp.com","whatsapp.net"],           "WHATSAPP"),
    (["t.me","telegram.me","telegram.org"],             "TELEGRAM"),
    (["instagram.com","ig.me"],                         "INSTAGRAM"),
    (["facebook.com","fb.com","messenger.com"],         "FACEBOOK"),
    (["tiktok.com","vm.tiktok.com"],                    "TIKTOK"),
    (["twitter.com","x.com"],                           "TWITTER"),
    (["youtube.com","youtu.be"],                        "YOUTUBE"),
    (["discord.com","discord.gg"],                      "DISCORD"),
    (["gmail.com"],                                     "GMAIL"),
    (["google.com","accounts.google"],                  "GOOGLE"),
    (["apple.com","icloud.com"],                        "APPLE"),
    (["microsoft.com","live.com","outlook.com","hotmail.com"], "MICROSOFT"),
    (["amazon.com"],                                    "AMAZON"),
    (["paypal.com"],                                    "PAYPAL"),
    (["binance.com"],                                   "BINANCE"),
    (["netflix.com"],                                   "NETFLIX"),
    (["spotify.com"],                                   "SPOTIFY"),
    (["linkedin.com"],                                  "LINKEDIN"),
    (["snapchat.com"],                                  "SNAPCHAT"),
    (["line.me"],                                       "LINE"),
    (["shopee.co","shopee.com"],                        "SHOPEE"),
    (["tinder.com"],                                    "TINDER"),
    (["zoom.us"],                                       "ZOOM"),
    (["github.com"],                                    "GITHUB"),
    (["reddit.com"],                                    "REDDIT"),
    (["vk.com"],                                        "VK"),
    (["capcut.com"],                                    "CAPCUT"),
    (["bigolive.com","bigo.tv"],                        "BIGO LIVE"),
    (["notion.so","notion.com"],                        "NOTION"),
    (["steam"],                                         "STEAM"),
]

def get_country_info(phone: str) -> dict:
    p = re.sub(r'\D', '', phone)
    for length in (4, 3, 2, 1):
        prefix = p[:length]
        if prefix in PREFIXES:
            name, flag, eid = PREFIXES[prefix]
            iso = flag_to_iso(flag)
            return {"code": name, "flag": flag, "emoji_id": eid, "dial": prefix, "iso": iso}
    return {"code": "UNKNOWN", "flag": "🌎", "emoji_id": "5436113877181941026", "dial": "", "iso": "UN"}


def flag_to_iso(flag: str) -> str:
    try:
        chars = [c for c in flag if ord(c) >= 0x1F1E6]
        return "".join(chr(ord(c) - 0x1F1E6 + 65) for c in chars[:2])
    except Exception:
        return "UN"


def short_lang(text: str) -> str:
    if not text:
        return 'UN'
    if re.search(r'[\u0600-\u06FF]', text):              return 'AR'
    if re.search(r'[\u0400-\u04FF]', text):              return 'RU'
    if re.search(r'[\u4e00-\u9fff]', text):              return 'ZH'
    if re.search(r'[\u0900-\u097F]', text):              return 'HI'
    if re.search(r'[\u0e00-\u0e7f]', text):              return 'TH'
    if re.search(r'[\u1100-\u11FF\uAC00-\uD7AF]', text): return 'KO'
    if re.search(r'[\u3040-\u30FF]', text):              return 'JA'
    t = text.lower()
    if re.search(r'\b(votre|partagez|compte|enregistr|ne partagez)\b', t):          return 'FR'
    if re.search(r'\b(seu|c[oó]digo|conta|compartilhe|n[aã]o)\b', t):              return 'PT'
    if re.search(r'\b(kode|jangan|bagikan|sedang|perangkat|akun|didaftarkan)\b', t): return 'ID'
    if re.search(r"\b(your|code|account|share|device|don't|verification)\b", t):    return 'EN'
    return 'UN'


def detect_lang(text: str) -> str:
    return short_lang(text)


detect_language = detect_lang


def get_service_info(text: str) -> dict:
    def build_emoji(eid, fb):
        return f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>' if eid else fb

    tl = text.lower() if text else ""
    for svc in SERVICES:
        for kw in svc["keys"]:
            if len(kw) < 3 and not re.search(r'[\u0600-\u06FF]', kw):
                if re.search(r'\b' + re.escape(kw) + r'\b', tl):
                    return {"icon": build_emoji(svc["id"], svc["fallback"]), "tag": svc["tag"]}
            else:
                if kw.lower() in tl:
                    return {"icon": build_emoji(svc["id"], svc["fallback"]), "tag": svc["tag"]}

    for domains, tag in DOMAIN_MAP:
        if any(d in tl for d in domains):
            svc = next((s for s in SERVICES if s["tag"] == tag), None)
            if svc:
                return {"icon": build_emoji(svc["id"], svc["fallback"]), "tag": tag}

    return {"icon": '<tg-emoji emoji-id=""></tg-emoji>', "tag": "UN"}


def extract_otp(msg: str) -> str:
    if not msg:
        return "N/A"
    safe = re.sub(r'\b20\d{2}[-/]\d{2}[-/]\d{2}\b', '', msg)
    safe = re.sub(r'\b\d{2}:\d{2}:\d{2}\b', '', safe)
    safe = re.sub(r'\b202\d\b', '', safe)

    wa_match = re.search(r'\d{3}[-\s]\d{3}', safe)
    if wa_match:
        return wa_match.group(0)

    digits = re.findall(r'(?<!\d)\d{4,8}(?!\d)', safe)
    if digits:
        valid = [n for n in digits if not (n.startswith('106') and len(n) >= 8)]
        return valid[-1] if valid else digits[0]

    only_nums = re.sub(r'\D', '', safe)
    return only_nums[:8] if len(only_nums) >= 4 else "N/A"


def make_sms_id(phone: str, message: str, tag: str = "") -> str:
    raw = f"{phone}|{message}"
    return hashlib.md5(raw.encode()).hexdigest()


def mask_phone(phone: str, emoji_id: str = PREMIUM_PHONE_EMOJI) -> str:
    digits = re.sub(r'\D', '', phone)
    if len(digits) <= 4:
        masked = phone
    else:
        masked = f"{digits[-4:]}"

    if emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}"></tg-emoji> {masked}'
    return masked


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


SMALL_CAPS = {
    'A':'ᴀ','B':'ʙ','C':'ᴄ','D':'ᴅ','E':'ᴇ','F':'ғ','G':'ɢ','H':'ʜ','I':'ɪ',
    'J':'ᴊ','K':'ᴋ','L':'ʟ','M':'ᴍ','N':'ɴ','O':'ᴏ','P':'ᴘ','Q':'ǫ','R':'ʀ',
    'S':'s','T':'ᴛ','U':'ᴄ','V':'ᴠ','W':'ᴡ','X':'x','Y':'ʏ','Z':'ᴢ',
    'a':'ᴀ','b':'ʙ','c':'ᴄ','d':'ᴅ','e':'ᴇ','f':'ғ','g':'ɢ','h':'ʜ','i':'ɪ',
    'j':'ᴊ','k':'ᴋ','l':'ʟ','m':'ᴍ','n':'ɴ','o':'ᴏ','p':'ᴘ','q':'ǫ','r':'ʀ',
    's':'s','t':'ᴛ','u':'ᴜ','v':'ᴠ','w':'ᴡ','x':'x','y':'ʏ','z':'ᴢ',
}


def cool_font(text: str) -> str:
    return "".join(SMALL_CAPS.get(c, c) for c in str(text))


_R  = '\x1b[0m'; _B  = '\x1b[1m'; _D  = '\x1b[2m'
_W  = '\x1b[97m'; _GR = '\x1b[92m'; _RE = '\x1b[91m'
_YL = '\x1b[93m'; _CY = '\x1b[96m'; _OR = '\x1b[38;5;214m'
_DR = '\x1b[38;5;203m'; _MG = '\x1b[95m'
_TAG_W = 16


_warn_cache: dict = {}
_err_cache:  dict = {}


def _ts() -> str:
    return f'{_D}[{datetime.now().strftime("%H:%M:%S")}]{_R}'


def _fmt(sym, sym_color, tag, tag_color, msg) -> str:
    tag_col = f'{tag_color}{_B}{str(tag).upper().ljust(_TAG_W)}{_R}'
    sep     = f'{_D}│{_R}'
    return f'{_ts()}  {sym_color}{sym}{_R}  {tag_col}  {sep}  {_W}{msg}{_R}'


def log_ok(tag, msg=''):
    print(_fmt('✓', _GR, tag, _GR, msg))


def log_fail(tag, msg=''):
    print(_fmt('✗', _RE, tag, _RE, msg))


def log_otp(tag, msg=''):
    print(_fmt('◆', _YL, tag, _YL, msg))


def log_send(tag, msg=''):
    print(_fmt('➤', _CY, tag, _CY, msg))


def log_info(tag, msg=''):
    print(_fmt('ℹ', _CY, tag, _CY, msg))


def log_warn(tag, msg=''):
    key = f'{tag}|{msg}'
    now_s = datetime.now().timestamp()
    if _warn_cache.get(key, 0) + 300 > now_s:
        return
    _warn_cache[key] = now_s
    print(_fmt('⏱', _OR, tag, _OR, msg))


def log_err(tag, msg=''):
    key = f'{tag}|{msg}'
    now_s = datetime.now().timestamp()
    if _err_cache.get(key, 0) + 120 > now_s:
        return
    _err_cache[key] = now_s
    print(_fmt('⚠', _DR, tag, _DR, msg))


def log_start(msg):
    inner  = f'  ✦  {msg}  '
    width  = max(len(inner) + 2, 44)
    border = '═' * width
    print(f'\n{_MG}{_B}  ╔{border}╗\n  ║{inner.ljust(width)}║\n  ╚{border}╝{_R}\n')


def log_sms(tag, masked, otp):
    log_send(tag, f'{masked}  ←  {otp}')


BASE_DIR      = Path(__file__).resolve().parent.parent
DATABASE_DIR  = BASE_DIR / "database"
NUMBERS_DIR   = BASE_DIR / "numbers"
DATABASE_DIR.mkdir(exist_ok=True)
NUMBERS_DIR.mkdir(exist_ok=True)

USERS_FILE      = DATABASE_DIR / "users.json"
NUMBERS_MAP_FILE= DATABASE_DIR / "numbers.json"
VERIF_FILE      = DATABASE_DIR / "verif.json"
ADMIN_FILE      = DATABASE_DIR / "admin_list.json"


def load_json(file_path: Path) -> dict:
    if file_path.exists():
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_json(file_path: Path, data):
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def load_admin_list() -> list:
    if ADMIN_FILE.exists():
        with open(ADMIN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_admin_list(lst: list):
    with open(ADMIN_FILE, "w", encoding="utf-8") as f:
        json.dump(lst, f, indent=4)


verif_data:   dict = load_json(VERIF_FILE)
users_db:     dict = load_json(USERS_FILE)
numbers_list: list = load_json(NUMBERS_MAP_FILE)
if not isinstance(numbers_list, list):
    numbers_list = []
admin_list: list = load_admin_list()


OWNER_FILE = DATABASE_DIR / "owner_list.json"


def load_owner_list() -> list:
    try:
        if OWNER_FILE.exists():
            return json.loads(OWNER_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return []


_owner_list: list = load_owner_list()


def is_owner(user_id: int) -> bool:
    return user_id == OWNER_ID or user_id in _owner_list


def save_owner_list() -> None:
    OWNER_FILE.write_text(json.dumps(_owner_list, indent=2, ensure_ascii=False), encoding="utf-8")


def is_admin(user_id: int) -> bool:
    if is_owner(user_id):
        return True
    return user_id in admin_list


def save_users():
    save_json(USERS_FILE, users_db)


def save_numbers_list():
    save_json(NUMBERS_MAP_FILE, numbers_list)


# =========================
# MULTI LANGUAGE SUPPORT
# =========================
DEFAULT_LANG = "id"

LANG_OPTIONS = {
    "id": "🇮🇩 Indonesia",
    "en": "🇬🇧 English",
    "hi": "🇮🇳 India",
    "ur": "🇵🇰 Urdu",
    "ar": "🇸🇦 Arabic",
    "bn": "🇧🇩 Bangladesh",
}

UI_TEXT = {
    "welcome": {
        "id": "SELAMAT DATANG DI BOT @LuanyiOTP!\n━━━━━━━━━━━━━━━━━━━━\nUntuk Pemesanan Script Bot All Panel,\nBisa Hubungi: @khanzaAura",
        "en": "WELCOME TO THE BOT @LuanyiOTP!\n━━━━━━━━━━━━━━━━━━━━\nFor ordering the All Panel Bot Script,\nPlease contact: @khanzaAura",
        "hi": "बॉट @LuanyiOTP में आपका स्वागत है!\n━━━━━━━━━━━━━━━━━━━━\nऑल पैनल बॉट स्क्रिप्ट के लिए,\nसंपर्क करें: @khanzaAura",
        "ur": "بوٹ @LuanyiOTP میں خوش آمدید!\n━━━━━━━━━━━━━━━━━━━━\nAll Panel Bot Script کے لیے آرڈر کرنے کے لیے,\nرابطہ کریں: @khanzaAura",
        "ar": "مرحبًا بك في البوت @LuanyiOTP!\n━━━━━━━━━━━━━━━━━━━━\nلطلب Script Bot All Panel،\nيمكنك التواصل عبر: @khanzaAura",
        "bn": "বট @LuanyiOTP-এ স্বাগতম!\n━━━━━━━━━━━━━━━━━━━━\nAll Panel Bot Script অর্ডার করতে,\nযোগাযোগ করুন: @khanzaAura",
    },
    "choose_lang": {
        "id": "Pilih bahasa utama Anda:",
        "en": "Choose your main language:",
        "hi": "अपनी मुख्य भाषा चुनें:",
        "ur": "اپنی بنیادی زبان منتخب کریں:",
        "ar": "اختر لغتك الرئيسية:",
        "bn": "আপনার প্রধান ভাষা নির্বাচন করুন:",
    },
    "get_number": {
        "id": "Dapatkan Nomor",
        "en": "Get Number",
        "hi": "नंबर लें",
        "ur": "نمبر حاصل کریں",
        "ar": "الحصول على رقم",
        "bn": "নম্বর নিন",
    },
    "get_file": {
        "id": "Dapatkan File",
        "en": "Get File",
        "hi": "फ़ाइल प्राप्त करें",
        "ur": "فائل حاصل کریں",
        "ar": "الحصول على ملف",
        "bn": "ফাইল নিন",
    },
    "check_otp": {
        "id": "Cek OTP",
        "en": "Check OTP",
        "hi": "OTP देखें",
        "ur": "OTP چیک کریں",
        "ar": "تحقق من OTP",
        "bn": "OTP চেক করুন",
    },
    "live_traffic": {
        "id": "Live Traffic",
        "en": "Live Traffic",
        "hi": "लाइव ट्रैफ़िक",
        "ur": "لائیو ٹریفک",
        "ar": "حركة المرور المباشرة",
        "bn": "লাইভ ট্রাফিক",
    },
    "manage_numbers": {
        "id": "Kelola Nomor",
        "en": "Manage Numbers",
        "hi": "नंबर प्रबंधित करें",
        "ur": "نمبرز کا انتظام کریں",
        "ar": "إدارة الأرقام",
        "bn": "নম্বর ম্যানেজ করুন",
    },
    "owner_menu": {
        "id": "Menu Owner",
        "en": "Owner Menu",
        "hi": "ओनर मेनू",
        "ur": "آفسٹر مینو",
        "ar": "قائمة المالك",
        "bn": "ওনার মেনু",
    },
    "language_saved": {
        "id": "✅ Bahasa berhasil disimpan.",
        "en": "✅ Language saved successfully.",
        "hi": "✅ भाषा सफलतापूर्वक सेव हो गई।",
        "ur": "✅ زبان کامیابی کے ساتھ محفوظ ہو گئی۔",
        "ar": "✅ تم حفظ اللغة بنجاح.",
        "bn": "✅ ভাষা সফলভাবে সংরক্ষিত হয়েছে।",
    },
    "verify_join": {
        "id": "⚠️ Silakan join semua channel/group di bawah ini untuk memakai bot:",
        "en": "⚠️ Please join all channels/groups below to use this bot:",
        "hi": "⚠️ कृपया इस बॉट का उपयोग करने के लिए नीचे दिए गए सभी चैनलों/ग्रुप में शामिल हों:",
        "ur": "⚠️ براہ کرم بوٹ استعمال کرنے کے لیے نیچے دیے گئے تمام چینلز/گروپس میں شامل ہوں:",
        "ar": "⚠️ يرجى الانضمام إلى جميع القنوات/المجموعات أدناه لاستخدام هذا البوت:",
        "bn": "⚠️ এই বট ব্যবহার করতে নিচের সব চ্যানেল/গ্রুপে যোগ দিন:",
    },
    "check_verification": {
        "id": "Cek Verifikasi",
        "en": "Check Verification",
        "hi": "सत्यापन देखें",
        "ur": "تصدیق چیک کریں",
        "ar": "تحقق من التحقق",
        "bn": "ভেরিফিকেশন চেক করুন",
    },
    "verified_ok": {
        "id": "✅ Terkonfirmasi! Gunakan /start untuk mulai.",
        "en": "✅ Verified! Use /start to begin.",
        "hi": "✅ सत्यापित! शुरू करने के लिए /start का उपयोग करें।",
        "ur": "✅ تصدیق شدہ! شروع کرنے کے لیے /start استعمال کریں۔",
        "ar": "✅ تم التحقق! استخدم /start للبدء.",
        "bn": "✅ ভেরিফাইড! শুরু করতে /start ব্যবহার করুন।",
    },
    "not_verified": {
        "id": "❌ Kamu belum join semua channel.",
        "en": "❌ You haven't joined all channels yet.",
        "hi": "❌ आपने अभी तक सभी चैनल में Join नहीं किया है।",
        "ur": "❌ آپ نے ابھی تک تمام چینلز میں شمولیت نہیں کی ہے۔",
        "ar": "❌ لم تنضم بعد إلى جميع القنوات.",
        "bn": "❌ আপনি এখনও সব চ্যানেলে যোগ দেননি।",
    },
    "language_prompt": {
        "id": "Silakan pilih bahasa untuk melanjutkan.",
        "en": "Please choose a language to continue.",
        "hi": "जारी रखने के लिए भाषा चुनें।",
        "ur": "برائے کرم جاری رکھنے کے لیے زبان منتخب کریں۔",
        "ar": "يرجى اختيار اللغة للمتابعة.",
        "bn": "চালিয়ে যেতে ভাষা নির্বাচন করুন।",
    },
    "select_service": {
        "id": "Pilih Service",
        "en": "Select Service",
        "hi": "सेवा चुनें",
        "ur": "سروس منتخب کریں",
        "ar": "اختر الخدمة",
        "bn": "সার্ভিস নির্বাচন করুন",
    },
    "select_country": {
        "id": "Pilih Negara",
        "en": "Select Country",
        "hi": "देश चुनें",
        "ur": "ملک منتخب کریں",
        "ar": "اختر الدولة",
        "bn": "দেশ নির্বাচন করুন",
    },
    "search_country": {
        "id": "Cari Negara",
        "en": "Search Country",
        "hi": "देश खोजें",
        "ur": "ملک تلاش کریں",
        "ar": "البحث عن الدولة",
        "bn": "দেশ খুঁজুন",
    },
    "back": {
        "id": "Kembali",
        "en": "Back",
        "hi": "वापस",
        "ur": "واپس",
        "ar": "رجوع",
        "bn": "ফিরে যান",
    },
    "cancel": {
        "id": "Batal",
        "en": "Cancel",
        "hi": "रद्द करें",
        "ur": "منسوخ کریں",
        "ar": "إلغاء",
        "bn": "বাতিল",
    },
    "change_number": {
        "id": "Ganti Nomor",
        "en": "Change Number",
        "hi": "नंबर बदलें",
        "ur": "نمبر تبدیل کریں",
        "ar": "تغيير الرقم",
        "bn": "নম্বর বদল করুন",
    },
    "change_country": {
        "id": "Ganti Negara",
        "en": "Change Country",
        "hi": "देश बदलें",
        "ur": "ملک تبدیل کریں",
        "ar": "تغيير الدولة",
        "bn": "দেশ বদল করুন",
    },
    "copy_all": {
        "id": "SALIN SEMUA NOMOR",
        "en": "COPY ALL NUMBERS",
        "hi": "सभी नंबर कॉपी करें",
        "ur": "تمام نمبر کاپی کریں",
        "ar": "نسخ كل الأرقام",
        "bn": "সব নম্বর কপি করুন",
    },
    "refresh": {
        "id": "Refresh",
        "en": "Refresh",
        "hi": "रिफ्रेश",
        "ur": "ریفریش",
        "ar": "تحديث",
        "bn": "রিফ্রেশ",
    },
    "waiting_otp": {
        "id": "Menunggu OTP masuk...",
        "en": "Waiting for OTP...",
        "hi": "OTP का इंतज़ार है...",
        "ur": "OTP کا انتظار ہے...",
        "ar": "في انتظار OTP...",
        "bn": "OTP আসার অপেক্ষায়...",
    },
    "no_numbers_available": {
        "id": "⚠️ Tidak ada nomor tersedia.",
        "en": "⚠️ No numbers available.",
        "hi": "⚠️ कोई नंबर उपलब्ध नहीं है।",
        "ur": "⚠️ کوئی نمبر دستیاب نہیں ہے۔",
        "ar": "⚠️ لا توجد أرقام متاحة.",
        "bn": "⚠️ কোনো নম্বর নেই।",
    },
    "must_join": {
        "id": "Kamu harus join channel terlebih dahulu!",
        "en": "You must join the channel first!",
        "hi": "आपको पहले चैनल में Join करना होगा!",
        "ur": "آپ کو پہلے چینل میں شامل ہونا ہوگا!",
        "ar": "يجب عليك الانضمام إلى القناة أولاً!",
        "bn": "আপনাকে প্রথমে চ্যানেলে যোগ দিতে হবে!",
    },
    "cold_search_prompt": {
        "id": "Ketik nama negara yang ingin dicari:",
        "en": "Type the country name you want to search:",
        "hi": "उस देश का नाम लिखें जिसे आप ढूंढना चाहते हैं:",
        "ur": "وہ ملک کا نام لکھیں جو آپ تلاش کرنا چاہتے ہیں:",
        "ar": "اكتب اسم الدولة التي تريد البحث عنها:",
        "bn": "আপনি যে দেশটি খুঁজতে চান তার নাম লিখুন:",
    },
    "no_country_match": {
        "id": "⚠️ Tidak ada negara cocok dengan nama yang Anda cari.",
        "en": "⚠️ No country matches the name you entered.",
        "hi": "⚠️ आपके द्वारा दर्ज नाम से कोई देश नहीं मिला।",
        "ur": "⚠️ آپ کے درج کردہ نام سے کوئی ملک نہیں ملا۔",
        "ar": "⚠️ لا توجد دولة تطابق الاسم الذي أدخلته.",
        "bn": "⚠️ আপনার লেখা নামের সাথে কোনো দেশ মেলেনি।",
    },
    "results_for": {
        "id": "Hasil cari:",
        "en": "Search results:",
        "hi": "खोज परिणाम:",
        "ur": "تلاش کے نتائج:",
        "ar": "نتائج البحث:",
        "bn": "খোঁজের ফলাফল:",
    },
    "service_not_available": {
        "id": "⚠️ Tidak ada nomor tersedia untuk",
        "en": "⚠️ No numbers available for",
        "hi": "⚠️ इसके लिए कोई नंबर उपलब्ध नहीं है:",
        "ur": "⚠️ اس کے لیے کوئی نمبر دستیاب نہیں ہے:",
        "ar": "⚠️ لا توجد أرقام متاحة لـ",
        "bn": "⚠️ এই সার্ভিসের জন্য কোনো নম্বর নেই:",
    },
    "wrong_phone_format": {
        "id": "Format salah. Harap kirimkan angka nomor HP.",
        "en": "Format is wrong. Please send the phone number digits.",
        "hi": "फॉर्मेट गलत है। कृपया मोबाइल नंबर की संख्या भेजें।",
        "ur": "فارمیٹ غلط ہے۔ براہ کرم موبائل نمبر کی اعداد درج کریں۔",
        "ar": "التنسيق غير صحيح. يرجى إرسال أرقام رقم الهاتف.",
        "bn": "ফরম্যাট ভুল। অনুগ্রহ করে ফোন নম্বরের অঙ্ক দিন।",
    },
    "retry_otp": {
        "id": "CARI OTP LAGI",
        "en": "CHECK OTP AGAIN",
        "hi": "OTP फिर से देखें",
        "ur": "OTP دوبارہ چیک کریں",
        "ar": "تحقق مرة أخرى من OTP",
        "bn": "আবার OTP চেক করুন",
    },
    "service_label": {
        "id": "Service",
        "en": "Service",
        "hi": "सेवा",
        "ur": "سروس",
        "ar": "الخدمة",
        "bn": "সার্ভিস",
    },
    "cek_otp_prompt": {
        "id": "KIRIM NOMORNYA DAN SAYA AKAN MENCARI OTP TERAKHIR",
        "en": "SEND THE NUMBER AND I WILL FIND THE LAST OTP",
        "hi": "नंबर भेजें और मैं आखिरी OTP ढूंढ दूँगा",
        "ur": "نمبر بھیجیں اور میں آخری OTP تلاش کروں گا",
        "ar": "أرسل الرقم وسأبحث عن آخر OTP",
        "bn": "নম্বর পাঠান, আমি শেষ OTP খুঁজে দেব",
    },
    "cek_otp_no_otp_prefix": {
        "id": "Sayang sekali, tidak ada OTP untuk nomor",
        "en": "Unfortunately, there is no OTP for the number",
        "hi": "दुर्भाग्य से, इस नंबर के लिए कोई OTP नहीं है",
        "ur": "افسوس، اس نمبر کے لیے کوئی OTP موجود نہیں ہے",
        "ar": "لسوء الحظ، لا يوجد أي OTP لهذا الرقم",
        "bn": "দুর্ভাগ্যবশত, এই নম্বরের জন্য কোনো OTP নেই",
    },
    "cek_otp_found": {
        "id": "{count} OTP DITEMUKAN DALAM 5 MENIT TERAKHIR",
        "en": "{count} OTP FOUND IN THE LAST 5 MINUTES",
        "hi": "{count} OTP पिछले 5 मिनट में मिले",
        "ur": "{count} OTP گزشتہ 5 منٹ میں ملے",
        "ar": "تم العثور على {count} OTP خلال آخر 5 دقائق",
        "bn": "শেষ 5 মিনিটে {count}টি OTP পাওয়া গেছে",
    },
}

def get_user_language(user_id: int) -> str:
    user_key = str(user_id)
    data = users_db.get(user_key, {})
    lang = data.get("lang", DEFAULT_LANG)
    return lang if lang in LANG_OPTIONS else DEFAULT_LANG


def set_user_language(user_id: int, lang: str) -> str:
    user_key = str(user_id)
    if user_key not in users_db:
        users_db[user_key] = {}
    lang = lang if lang in LANG_OPTIONS else DEFAULT_LANG
    users_db[user_key]["lang"] = lang
    save_users()
    return lang


def tr(user_id: int, key: str, fallback: str = "") -> str:
    mapping = UI_TEXT.get(key, {})
    lang = get_user_language(user_id)
    if lang in mapping:
        return mapping[lang]
    if DEFAULT_LANG in mapping:
        return mapping[DEFAULT_LANG]
    return fallback or key


_user_assignments: Dict[str, Tuple[int, float]] = {}
_ASSIGNMENT_TTL = 1800

BROADCAST_SEMAPHORE = asyncio.Semaphore(30)


def _assign_numbers_to_user(user_id: int, numbers: List[str]):
    now = datetime.now().timestamp()
    for num in numbers:
        clean = re.sub(r'\D', '', num)
        if clean:
            _user_assignments[clean] = (user_id, now)


def _cleanup_expired_assignments():
    now = datetime.now().timestamp()
    expired = [k for k, (_, ts) in _user_assignments.items() if now - ts > _ASSIGNMENT_TTL]
    for k in expired:
        _user_assignments.pop(k, None)


class Helper:
    @staticmethod
    def get_service_emoji(service: str) -> str:
        service_lower = service.lower()
        for svc in SERVICES:
            for kw in svc["keys"]:
                if kw.lower() in service_lower:
                    return svc["id"]
        return E_FLAG[0]

    @staticmethod
    def extract_numbers_from_file(file_content: str) -> List[str]:
        numbers = []
        for line in file_content.split('\n'):
            line = line.strip()
            if not line:
                continue
            clean_line = re.sub(r'[\s\-\(\)\.]', '', line)
            phone_matches = re.findall(r'\+?\d{10,15}', clean_line)
            for phone in phone_matches:
                if phone.startswith('+'):
                    phone = phone[1:]
                if len(phone) >= 10:
                    numbers.append(phone)
        return list(set(numbers))

    @staticmethod
    def detect_country(phone: str) -> Optional[Tuple[str, Dict]]:
        for length in range(5, 1, -1):
            code = phone[:length]
            if code in PREFIXES:
                name, flag, eid = PREFIXES[code]
                return code, {"name": name, "flag": flag, "custom_emoji_id": eid}
        return None, None


ADD_NEW_STATE      = 1
AWAIT_SERVICE_PICK = 2
AWAIT_DONE_CONFIRM = 3
SVC_PAGE_SIZE      = 8

AKUN_AWAIT_KIND  = 10
AKUN_AWAIT_URL   = 11
AKUN_AWAIT_CREDS = 12
AKUN_AWAIT_NAME  = 13
AKUN_EDIT_CHOICE = 14
AKUN_EDIT_FIELD  = 15
AKUN_EDIT_VALUE  = 16


def build_addnum_service_kb(page: int = 0) -> InlineKeyboardMarkup:
    total_pages = max(1, (len(SERVICES) + SVC_PAGE_SIZE - 1) // SVC_PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    chunk = SERVICES[page * SVC_PAGE_SIZE:(page + 1) * SVC_PAGE_SIZE]
    keyboard = []
    for i in range(0, len(chunk), 2):
        row = []
        for svc in chunk[i:i + 2]:
            row.append(InlineKeyboardButton(
                text=svc["tag"],
                callback_data=f"addnum_svc_{svc['tag']}",
                api_kwargs={"icon_custom_emoji_id": svc["id"], "style": "primary"}
            ))
        keyboard.append(row)
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(
            text="◀️ Prev", callback_data=f"addnum_svc_page_{page - 1}",
            api_kwargs={"style": "primary"}
        ))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(
            text="Next ▶️", callback_data=f"addnum_svc_page_{page + 1}",
            api_kwargs={"style": "primary"}
        ))
    if nav:
        keyboard.append(nav)
    keyboard.append([InlineKeyboardButton(
        text="𝙲𝙰𝙽𝙲𝙻𝙴", callback_data="ranges_menu",
        api_kwargs={"icon_custom_emoji_id": E_CANCEL[0], "style": "danger"}
    )])
    return InlineKeyboardMarkup(keyboard)


_user_state: dict = {}

def _init_user_state():
    from database import load_user_states
    loaded = load_user_states()
    _user_state.update(loaded)


def set_user_state(user_id: int, val: dict):
    from database import save_user_state
    _user_state[user_id] = val
    try:
        save_user_state(user_id, val)
    except Exception:
        pass


def del_user_state(user_id: int):
    from database import delete_user_state
    _user_state.pop(user_id, None)
    try:
        delete_user_state(user_id)
    except Exception:
        pass


_skip_next_panels: set = set()


def _mark_skip_next(key: str):
    _skip_next_panels.add(key)
    for scraper in _scraper_registry:
        if getattr(scraper, "panel", "").lower() == key.lower():
            scraper.seeded = False
    import threading

    def _clear():
        import time as _t; _t.sleep(60)
        _skip_next_panels.discard(key)

    threading.Thread(target=_clear, daemon=True).start()


def _should_skip_and_clear(key: str) -> bool:
    if key in _skip_next_panels:
        _skip_next_panels.discard(key)
        return True
    return False


def _reset_panel_sessions(key: str, from_idx: int = 0):
    for scraper in _scraper_registry:
        panel_name = getattr(scraper, 'panel', '') or ''
        if panel_name.lower() != key.lower():
            continue
        account = getattr(scraper, 'account', 'Akun 1') or 'Akun 1'
        try:
            idx = int(account.split()[-1]) - 1
        except (ValueError, IndexError):
            idx = 0
        if idx >= from_idx:
            for attr in ('cookies', '_cookies', 'session_cookies'):
                if hasattr(scraper, attr):
                    setattr(scraper, attr, {})
            for attr in ('logged_in', '_logged_in', 'is_logged_in'):
                if hasattr(scraper, attr):
                    setattr(scraper, attr, False)
            log_warn("PANEL", f"Session direset: {key} [Akun {idx + 1}]")

def trigger_panel_immediate_run(key: str):
    _reset_panel_sessions(key, 0)
    has_scraper = any(
        getattr(s, 'panel', '').lower() == key.lower()
        for s in _scraper_registry
    )
    if not has_scraper:
        asyncio.ensure_future(_spawn_panel_scrapers(key))
    else:
        log_info("PANEL", f"Trigger immediate run: {key}")


_login_notify: dict = {}


def set_login_notify(panel_key: str, chat_id: int, msg_id: int) -> None:
    _login_notify[panel_key.lower()] = (chat_id, msg_id)


def pop_login_notify(panel_key: str):
    return _login_notify.pop(panel_key.lower(), None)


async def _spawn_panel_scrapers(panel_key: str) -> None:
    from config import PANELS, _PANEL_META
    if panel_key not in PANELS:
        return
    pcfg = PANELS[panel_key]

    accts = []
    main_user = pcfg.get("user", "") or pcfg.get("email", "")
    main_key  = pcfg.get("apiKey", "")
    main_pass = pcfg.get("pass", "")
    if main_user or main_key:
        accts.append(({"user": main_user, "email": pcfg.get("email", ""),
                       "pass": main_pass, "apiKey": main_key}, "Akun 1"))
    for i, a in enumerate(pcfg.get("accounts", [])):
        u = a.get("user", "") or a.get("email", "")
        k = a.get("apiKey", "")
        if u or k:
            accts.append(({"user": u, "email": a.get("email", ""),
                           "pass": a.get("pass", ""), "apiKey": k}, f"Akun {i + 2}"))

    for acct, label in accts:
        await start_panel_scraper(panel_key, acct, label)


async def start_panel_scraper(panel_key: str, acct: dict, account_label: str = "Akun 1") -> bool:
    global _bot_app, _scraper_registry, _panel_tasks
    if not _bot_app:
        log_warn("PANEL", f"start_panel_scraper: _bot_app belum siap untuk {panel_key}")
        return False
    from panel import get_scraper_class
    from config import PANELS, _PANEL_META
    if panel_key not in PANELS:
        return False

    pcfg = PANELS[panel_key]
    meta = _PANEL_META.get(panel_key, {})
    kind = meta.get("kind", "generic")
    url  = (pcfg.get("url") or "").rstrip("/")

    cfg = {
        "panel":       panel_key.upper(),
        "account":     account_label,
        "type":        kind,
        "base":        url,
        "prefix":      "",
        "user":        acct.get("user", "") or acct.get("email", ""),
        "password":    acct.get("pass", ""),
        "api_key":     acct.get("apiKey", ""),
        "atype":       "",
        "login_path":  meta.get("login_path",  "/login"),
        "signin_path": meta.get("signin_path", "/signin"),
        "data_prefix": meta.get("data_prefix", ""),
        "cols":        meta.get("cols", 7),
        "warmup":      meta.get("warmup", False),
    }

    ScraperClass = get_scraper_class(kind)
    scraper      = ScraperClass(cfg, _bot_app)

    notify = pop_login_notify(panel_key)
    if notify:
        scraper._notify_chat_id, scraper._notify_msg_id = notify

    _scraper_registry.append(scraper)
    task      = asyncio.ensure_future(scraper.run())
    task_key  = f"{panel_key.lower()}_{account_label.lower().replace(' ', '_')}"
    _panel_tasks[task_key] = (scraper, task)
    log_ok("PANEL", f"Scraper baru: {panel_key.upper()} [{account_label}]")
    return True


def stop_scrapers_for_panel(key: str, from_idx: int = 0) -> int:
    global _panel_tasks

    to_stop = []
    for scraper in list(_scraper_registry):
        panel_name = getattr(scraper, 'panel', '') or ''
        if panel_name.lower() != key.lower():
            continue
        account = getattr(scraper, 'account', 'Akun 1') or 'Akun 1'
        try:
            idx = int(account.split()[-1]) - 1
        except (ValueError, IndexError):
            idx = 0
        if idx >= from_idx:
            to_stop.append(scraper)

    for scraper in to_stop:
        try:
            scraper.stop()
        except Exception:
            pass
        try:
            _scraper_registry.remove(scraper)
        except ValueError:
            pass

    dead_task_keys = [k for k, (s, _) in list(_panel_tasks.items()) if s in to_stop]
    for k in dead_task_keys:
        try:
            _, t = _panel_tasks.pop(k)
            t.cancel()
        except Exception:
            _panel_tasks.pop(k, None)

    if to_stop:
        log_warn("PANEL", f"Scraper dihentikan: {key.upper()} ({len(to_stop)} akun, dari idx {from_idx})")
    return len(to_stop)


def get_panel_statuses() -> dict:
    from config import PANELS
    result = {}
    _PLACEHOLDERS = {'ISI_USERNAME', 'ISI_PASSWORD', 'ISI_EMAIL', 'ISI_API_KEY', ''}

    def _has_creds(panel_cfg: dict) -> bool:
        u = panel_cfg.get('user', '')
        p = panel_cfg.get('pass', '')
        em = panel_cfg.get('email', '')
        ak = panel_cfg.get('apiKey', '')
        if ak and ak not in _PLACEHOLDERS:
            return True
        if em and em not in _PLACEHOLDERS:
            return True
        if u and u not in _PLACEHOLDERS and p and p not in _PLACEHOLDERS:
            return True
        accounts = panel_cfg.get('accounts', [])
        if accounts:
            return True
        return False

    for key, cfg in PANELS.items():
        result[key] = 'empty' if not _has_creds(cfg) else 'fail'

    for scraper in _scraper_registry:
        panel_name = getattr(scraper, 'panel', '') or ''
        key_lower = panel_name.lower()
        for k in result:
            if k.lower() == key_lower:
                auto_type = getattr(scraper, '_auto_type', '') or ''
                ptype = getattr(scraper, 'ptype', '') or ''
                if auto_type or ptype:
                    result[k] = 'ok'
                break
    return result


def get_emoji_setting() -> bool:
    try:
        from database import get_emoji_setting as _db_get
        return _db_get()
    except Exception:
        return True


def makeBtnKw(style: str = "", eid: str = "", use_prem: bool = True) -> dict:
    kw: dict = {}
    if style:
        kw["style"] = style
    if eid and use_prem:
        kw["icon_custom_emoji_id"] = eid
    return kw


def iBtn(text: str, cb: str, extra_kw: dict = None) -> InlineKeyboardButton:
    kw = extra_kw or {}
    return InlineKeyboardButton(text, callback_data=cb, api_kwargs=kw if kw else None)


FLAG_EMOJI_PREMIUM: dict = {
    flag_to_iso(info[1]): info[2]
    for info in PREFIXES.values()
}

_E_PREV_PAGE   = "5258236805890710909"
_E_NEXT_PAGE   = "5260450573768990626"
_E_CO_SEARCH   = "5429571366384842791"
_E_BACK_MENU   = E_BACK[0]
_E_BATAL_CO    = E_CANCEL[0]

_COUNTRY_PAGE_SIZE = 8


def build_country_kb(
    countries: list,
    service: str,
    page: int,
    use_prem: bool,
    flow: str = "gn",
    back_cb: str = "user_menu",
    user_id: int = None,
) -> "InlineKeyboardMarkup":
    total_pages = max(1, (len(countries) + _COUNTRY_PAGE_SIZE - 1) // _COUNTRY_PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    chunk = countries[page * _COUNTRY_PAGE_SIZE:(page + 1) * _COUNTRY_PAGE_SIZE]

    svc_upper = service.upper()
    kb = []
    for c in chunk:
        iso = (c.get("country_iso") or "").split("-")[0]
        eid = FLAG_EMOJI_PREMIUM.get(iso, "")
        count = c.get("count", 0)
        name = c.get("country_name") or iso
        cb = (
            f"getnums_{c['country_iso']}_{svc_upper}"
            if flow == "gn"
            else f"menugf_co_{c['country_iso']}_{svc_upper}"
        )
        kb.append([iBtn(f"{name} ({count})", cb, makeBtnKw("primary", eid, use_prem))])

    nav = []
    if page > 0:
        nav.append(iBtn(" ", f"cop_{flow}_{page - 1}_{svc_upper}", makeBtnKw("primary", _E_PREV_PAGE, use_prem)))
    nav.append(iBtn(f"📄 {page + 1}/{total_pages}", "noop_co"))
    if page < total_pages - 1:
        nav.append(iBtn(" ", f"cop_{flow}_{page + 1}_{svc_upper}", makeBtnKw("primary", _E_NEXT_PAGE, use_prem)))

    if total_pages > 1:
        kb.append(nav)

    if user_id is not None:
        search_text = tr(user_id, "search_country")
        back_text = tr(user_id, "back")
    else:
        search_text = "Cari Negara"
        back_text = "Kembali"

    kb.append([iBtn(search_text, f"cos_{flow}_{svc_upper}", makeBtnKw("primary", _E_CO_SEARCH, use_prem))])
    kb.append([iBtn(back_text, back_cb, makeBtnKw("danger", _E_BACK_MENU, use_prem))])
    return InlineKeyboardMarkup(kb)


async def stop_panel_scraper(key: str) -> None:
    global _panel_tasks
    if not isinstance(_panel_tasks, dict):
        _panel_tasks = {}

    stopped = 0
    for task_key, (scraper, task) in list(_panel_tasks.items()):
        if (getattr(scraper, "panel", "") or "").lower() != key.lower():
            continue

        try:
            scraper.stop()
        except Exception:
            pass

        try:
            task.cancel()
        except Exception:
            pass

        _panel_tasks.pop(task_key, None)
        stopped += 1

        try:
            _scraper_registry.remove(scraper)
        except ValueError:
            pass

    if stopped:
        log_warn("PANEL", f"Scraper {key} dihentikan. ({stopped} task)")