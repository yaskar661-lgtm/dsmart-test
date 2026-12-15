#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
MIRTI68 - DSAMRT v10.8

- 8 ulusal kanal
- TEVE2 çalışan adresi korunur
- Sayfadan M3U8 yakalama (403/404 loglama + oynatıcı tetikleme)
- Kanal adına göre URL önceliklendirme
- Referer / Origin / User-Agent + opsiyonel M3U8 Proxy URL sarma
- Eski URL koruma ve yedek URL sistemi
- Ana M3U yalnızca 8 kanal tamamlanınca güncellenir
"""

import os
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

CIKTI_M3U = Path("dsamrt.m3u")
TEST_M3U = Path("dsamrt_test.m3u")

# Temiz test yapmak için ortam değişkeni ile ESKI_YUKLE=0 verebilirsin
ESKI_YUKLE = os.environ.get("ESKI_YUKLE", "1") == "1"

# Örnek: export PROXY_BASE_URL="http://192.168.1.50:8080/proxy"
# Boş bırakılırsa doğrudan orijinal .m3u8 URL yazılır.
PROXY_BASE_URL = os.environ.get("PROXY_BASE_URL", "").strip()

GRUP_ADI = "🟨◆ ULUSALᴴᴰ ⭕"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

REFERER = "https://www.dsmartgo.com.tr/"
ORIGIN = "https://www.dsmartgo.com.tr"

MEVCUT_EPG_URL = (
    "https://raw.githubusercontent.com/ipmirti68/epg/main/epg.xml"
)


def norm(ad):
    return " ".join(str(ad).strip().split()).upper()


def orijinal_url_coz(url):
    """Daha önce proxy ile sarılmış bir URL varsa içindeki gerçek hedef URL'yi çıkarır."""
    if not url:
        return url
    parsed = urlparse(url)
    if parsed.path.endswith("/proxy"):
        qs = parse_qs(parsed.query)
        raw = qs.get("url", [None])[0]
        if raw:
            return unquote(raw)
    return url


def proxy_url_olustur(target_url):
    """PROXY_BASE_URL tanımlıysa URL'yi proxy adresine sarar, değilse aynen döndürür."""
    clean_target = orijinal_url_coz(target_url)
    if not PROXY_BASE_URL:
        return clean_target

    base = PROXY_BASE_URL.rstrip("/")
    if not base.endswith("/proxy"):
        base = f"{base}/proxy"

    return f"{base}?url={quote(clean_target, safe='')}"


TVG_ID_BY_KEY = {
    "kanald": "kanald",
    "teve2": "teve2",
    "showtv": "showtv",
    "atv": "atv",
    "trt1": "trt1",
    "startv": "star",
    "nowtv": "now",
    "tv8": "tv8",
}

URL_KELIMELERI = {
    "kanald": ["kanald"],
    "teve2": ["teve2", "tv2"],
    "showtv": ["showtv"],
    "atv": ["atv"],
    "trt1": ["trt1"],
    "startv": ["startv", "star"],
    "nowtv": ["nowtv", "now"],
    "tv8": ["tv8"],
}

CALISAN_URLLER = {
    "KANAL D": (
        "https://demiroren.daioncdn.net/kanald-uydu/kanald-uydu_1080p.m3u8"
        "?e=1797267204&rid=2699187c3827000f23c4fba46a214f9f"
        "&st=uSCS0bqdA_noRaNGnV55fQ&userid=ed0&sid=902exfe6zdjz"
        "&app=42d62312-b0b1-4817-bf36-da17d99cffa2&ce=2"
    ),
    "TEVE2": (
        "https://demiroren.daioncdn.net/teve2/teve2_1080p.m3u8"
        "?e=1797267850&rid=4f872d6fea49d43f7c040a730ef99ddc"
        "&st=pNojqXj-aPeqUz0Cp7qvRQ&userid=ed0&sid=902fw0dnlkel"
        "&app=1490e3ae-2a5d-47a7-8960-289fb7734bb3&ce=2"
    ),
    "SHOW TV": (
        "https://demiroren.daioncdn.net/showtv/showtv_1080p.m3u8"
        "?e=1797267854&rid=84aa379ef0a9ebce25a03403520ef73a"
        "&st=_qhrH5F2kRjQSeo5OUwqnA&userid=ed0&sid=902fw7sfr5wh"
        "&app=86adf4a3-489b-43ac-80eb-ad4317e0c27c&ce=2"
    ),
    "ATV": (
        "https://dsmartgo.daioncdn.net/atv/atv_1080p.m3u8"
        "?e=1797271721&ppid=5a2fbbe9ab6cb31b486fa9e03dab9bb5"
        "&rid=a65f4f1403e0aebb7f3300c6151124fa&st=2ywq2OKnWwkm5w87Ur5INw"
        "&user_p=ad=true&userid=ed0&sid=902ln5yc7xs0"
        "&app=02cd485d-3ea0-41c3-a88c-30b72792fff1&ce=2"
    ),
    "TRT 1": (
        "https://dsmart-new-live.ercdn.net/trt1/trt11080p_2.m3u8"
        "?dvr=10m&userid=ed0&rid=a029ba794b8091b7ac4b570250b3c6cd"
        "&st=z36qjV9Q2DXB1iLfQG0Izg&e=1797271884&"
    ),
    "STAR TV": (
        "https://dsmartgo.daioncdn.net/startv/startv_720p.m3u8"
        "?e=1797272097&ppid=5a2fbbe9ab6cb31b486fa9e03dab9bb5"
        "&rid=8b96ab9d7653679cef723f6c67092ead&st=EO_ZjLifxGF8BmwwNR8IjQ"
        "&user_p=ad=true&userid=ed0&sid=902m7al9swf6"
        "&app=26c97f7b-3d7d-4c8a-b9d7-e8e3eb7723e0&ce=2"
    ),
    "NOW": (
        "https://dsmart-new-live.ercdn.net/nowtv/nowtv1080p_2.m3u8"
        "?dvr=20m&userid=ed0&rid=0a04d786eaa6a757f05c417ba473af08"
        "&st=7smn2askxAneSSSXxcE_BQ&e=1797272154&"
    ),
    "TV8": (
        "https://dsmart-new-live.ercdn.net/tv8/tv81080p_1.m3u8"
        "?dvr=10m&userid=ed0&rid=828233b52138a195b9e08a48af88cdac"
        "&st=8dKo7-GVTGyHd39C54s8Rg&e=1797272224&"
    ),
}

CALISAN_URLLER = {norm(k): v for k, v in CALISAN_URLLER.items()}

KANAL_KAYNAKLARI = [
    (
        "KANAL D",
        "kanald",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/kanal-d/245931?list=344403&name=tv-kanallari"
        ],
        "https://upload.wikimedia.org/wikipedia/commons/thumb/5/5c/Kanal_D_logo.svg/512px-Kanal_D_logo.svg.png",
    ),
    (
        "TEVE2",
        "teve2",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/tv2/245991?list=344403&name=tv-kanallari"
        ],
        "https://raw.githubusercontent.com/ipmirti68/Logo/main/teve2.png",
    ),
    (
        "SHOW TV",
        "showtv",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/show-tv/245949?list=344403&name=tv-kanallari"
        ],
        "https://raw.githubusercontent.com/ipmirti68/Logo/main/showtv.png",
    ),
    (
        "ATV",
        "atv",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/atv/246030?list=344403&name=tv-kanallari"
        ],
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/7e/ATV_logo.svg/512px-ATV_logo.svg.png",
    ),
    (
        "TRT 1",
        "trt1",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/trt-1/245943?list=344403&name=tv-kanallari"
        ],
        "https://raw.githubusercontent.com/ipmirti68/Logo/main/trt1.png",
    ),
    (
        "STAR TV",
        "startv",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/star/245994?list=344403&name=tv-kanallari"
        ],
        "https://raw.githubusercontent.com/ipmirti68/Logo/main/startv.png",
    ),
    (
        "NOW",
        "nowtv",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/now/245997?list=344403&name=tv-kanallari",
            "https://www.nowtv.com.tr/canli-yayin",
        ],
        "https://raw.githubusercontent.com/ipmirti68/Logo/main/now.png",
    ),
    (
        "TV8",
        "tv8",
        [
            "https://www.dsmartgo.com.tr/tr/tv-izle/tv8/246132?list=344403&name=tv-kanallari"
        ],
        "https://raw.githubusercontent.com/ipmirti68/Logo/main/tv8.png",
    ),
]


def kalite(url):
    u = url.lower()
    if "1080p" in u:
        return 5
    if "720p" in u:
        return 4
    if "480p" in u:
        return 3
    if "360p" in u:
        return 2
    if ".m3u8" in u:
        return 1
    return 0


def mevcut_yukle():
    if not ESKI_YUKLE:
        return {}

    kayitlar = {}

    for dosya in [CIKTI_M3U, TEST_M3U]:
        if not dosya.exists():
            continue

        try:
            icerik = dosya.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        bloklar = re.split(r"(?m)^#EXTINF:", icerik)[1:]

        for blok in bloklar:
            satirlar = [x.strip() for x in blok.splitlines() if x.strip()]
            if not satirlar:
                continue

            m = re.search(r",([^,]+)$", "#EXTINF:" + satirlar[0])
            if not m:
                continue

            url = next(
                (
                    x
                    for x in reversed(satirlar)
                    if x.startswith("http") and ".m3u8" in x.lower()
                ),
                None,
            )
            if not url:
                continue

            ad = norm(m.group(1))
            if ad not in kayitlar:
                kayitlar[ad] = {"url": orijinal_url_coz(url)}

    return kayitlar


def oynatici_tetikle(page):
    """Sayfadaki olası oynat butonlarına veya video alanına tıklar."""
    seciciler = [
        "button[aria-label*='play' i]",
        "button[aria-label*='oynat' i]",
        ".vjs-big-play-button",
        ".jw-icon-display",
        "video",
    ]

    for secici in seciciler:
        try:
            loc = page.locator(secici).first
            if loc.count() > 0:
                loc.click(timeout=1500, force=True)
                page.wait_for_timeout(1000)
                return
        except Exception:
            continue

    try:
        page.mouse.click(683, 384)
    except Exception:
        pass


def sayfadan_yakala(page, sayfa_url, anahtar):
    adaylar = []
    kelimeler = URL_KELIMELERI.get(anahtar, [])
    baslangic = time.monotonic()

    def dinle(response):
        try:
            url = response.url
            if ".m3u8" not in url.lower():
                return

            if response.status >= 400:
                print(f"   ! HTTP {response.status} M3U8: {url[:140]}")
                return

            if url not in adaylar:
                adaylar.append(url)
        except Exception:
            pass

    page.on("response", dinle)

    try:
        print(f"   > Sayfa açılıyor: {sayfa_url}")
        page.goto(sayfa_url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(3000)

        oynatici_tetikle(page)
        page.wait_for_timeout(5000)

        if not adaylar:
            oynatici_tetikle(page)
            page.wait_for_timeout(4000)

    except Exception as hata:
        print(f"   ! Sayfa hatası: {hata}")

    finally:
        try:
            page.remove_listener("response", dinle)
        except Exception:
            pass

    gecen = time.monotonic() - baslangic
    print(f"   > Süre: {gecen:.1f}s | M3U8 sayısı: {len(adaylar)}")

    if not adaylar:
        return None

    def puan(url):
        u = url.lower()
        kanal_puani = 100 if any(k in u for k in kelimeler) else 0
        return (kanal_puani, kalite(url))

    adaylar = sorted(adaylar, key=puan, reverse=True)

    for url in adaylar[:5]:
        print(f"     - {url}")

    secilen = adaylar[0]
    print(f"   > Seçilen: {secilen}")
    return secilen


def m3u_yaz(kayitlar, hedef):
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    mod_etiketi = "PROXY AKTİF" if PROXY_BASE_URL else "DİREKT"

    satirlar = [
        f'#EXTM3U url-tvg="{MEVCUT_EPG_URL}" x-tvg-url="{MEVCUT_EPG_URL}"',
        f"# Güncelleme: {ts} | MIRTI68 DSAMRT v10.8 ({mod_etiketi})",
    ]

    yazilan = set()

    for ad, anahtar, _, logo in KANAL_KAYNAKLARI:
        ad = norm(ad)
        if ad in yazilan or ad not in kayitlar:
            continue

        yazilan.add(ad)
        raw_url = orijinal_url_coz(kayitlar[ad]["url"])
        cikti_url = proxy_url_olustur(raw_url)
        tvg_id = TVG_ID_BY_KEY.get(anahtar, anahtar)

        satirlar.append(
            f'#EXTINF:-1 tvg-id="{tvg_id}" '
            f'tvg-name="{ad}" '
            f'tvg-logo="{logo}" '
            f'group-title="{GRUP_ADI}",{ad}'
        )
        satirlar.append(f"#EXTVLCOPT:http-referrer={REFERER}")
        satirlar.append(f"#EXTVLCOPT:http-origin={ORIGIN}")
        satirlar.append(f"#EXTVLCOPT:http-user-agent={USER_AGENT}")
        satirlar.append(cikti_url)

    hedef.write_text("\n".join(satirlar) + "\n", encoding="utf-8")


def main():
    genel_baslangic = time.monotonic()
    print("=" * 55)
    print(" MIRTI68 - DSAMRT v10.8")
    print(f" Proxy Modu: {'AÇIK (' + PROXY_BASE_URL + ')' if PROXY_BASE_URL else 'KAPALI (Direkt)'}")
    print("=" * 55)

    kayitlar = mevcut_yukle()
    izinli = {norm(ad) for ad, _, _, _ in KANAL_KAYNAKLARI}
    kayitlar = {k: v for k, v in kayitlar.items() if k in izinli}

    sayfadan = 0
    korunan = 0
    yedekten = 0

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--autoplay-policy=no-user-gesture-required"],
        )

        ctx = browser.new_context(
            user_agent=USER_AGENT,
            locale="tr-TR",
            viewport={"width": 1366, "height": 768},
            extra_http_headers={
                "Referer": REFERER,
                "Origin": ORIGIN,
            },
        )

        for ad, anahtar, url_listesi, logo in KANAL_KAYNAKLARI:
            ad = norm(ad)

            print("\n" + "-" * 45)
            print(f"[*] {ad}")

            yeni = None

            for sayfa_url in url_listesi:
                page = ctx.new_page()
                try:
                    yeni = sayfadan_yakala(page, sayfa_url, anahtar)
                finally:
                    page.close()

                if yeni:
                    break

                print("   > Kaynak boş, diğer kaynak deneniyor.")

            if yeni:
                kayitlar[ad] = {"url": orijinal_url_coz(yeni)}
                sayfadan += 1
                print("  + Yeni yayın adresi bulundu.")
            elif ad in kayitlar:
                korunan += 1
                print("  = Eski URL korundu.")
            elif ad in CALISAN_URLLER:
                kayitlar[ad] = {"url": orijinal_url_coz(CALISAN_URLLER[ad])}
                yedekten += 1
                print("  + Yedek URL eklendi.")
            else:
                print("  ! URL bulunamadı.")

        browser.close()

    m3u_yaz(kayitlar, TEST_M3U)

    toplam_sure = time.monotonic() - genel_baslangic
    print("\n" + "=" * 55)
    print(
        f"Sayfadan: {sayfadan} | "
        f"Korunan: {korunan} | "
        f"Yedek: {yedekten} | "
        f"Toplam: {len(kayitlar)}/8 | "
        f"Süre: {toplam_sure:.1f}s"
    )

    if len(kayitlar) == 8:
        shutil.copyfile(TEST_M3U, CIKTI_M3U)
        print("\nTAMAMLANDI!")
        print(f"Ana dosya: {CIKTI_M3U}")
    else:
        print("\nDURDURULDU!")
        print("Ana M3U dosyası değiştirilmedi.")
        print(f"Test dosyası: {TEST_M3U}")

    print("=" * 55)


if __name__ == "__main__":
    main()
