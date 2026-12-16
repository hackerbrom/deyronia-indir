"""Son surumun indirme baglantisini Telegram'daki sabit mesaja yazar.

HEDEFLER: "sohbet_id:mesaj_id" ya da "sohbet_id:mesaj_id:konu_id" listesi, virgulle ayrilir. Bot yalnizca bu mesajlari duzenler.
"""
import html, json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

DEPO = "hackerbrom/deyronia-indir"
API = os.environ.get("TELEGRAM_API", "https://api.telegram.org")


def telegram(token, metot, **veri):
    """Telegram'i cagirir. Hata metninde token asla gorunmez."""
    for _ in range(4):
        ist = urllib.request.Request(f"{API}/bot{token}/{metot}", json.dumps(veri).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(ist, timeout=30) as c:
                return json.load(c)["result"]
        except urllib.error.HTTPError as e:
            c = json.loads(e.read() or b"{}")
            if e.code == 429:
                time.sleep(c.get("parameters", {}).get("retry_after", 5) + 1)
                continue
            raise RuntimeError(f"{metot}: {c.get('description', e.code)}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"{metot}: Telegram'a ulasilamadi ({e.reason})") from None
    raise RuntimeError(f"{metot}: Telegram cok yogun, sonra tekrar dene")


def son_surum(deneme=5):
    """En son yayinlanan surum ve calisan APK baglantisi."""
    b = {"Accept": "application/vnd.github+json", "User-Agent": "deyronia-indir"}
    if os.environ.get("GH_TOKEN"):
        b["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    for i in range(deneme):
        with urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/{DEPO}/releases/latest", headers=b), timeout=30) as c:
            s = json.load(c)
        apk = [a for a in s["assets"] if a["name"].lower().endswith(".apk") and a["state"] == "uploaded"]
        if apk:
            # Surum numarali dosya once: telefonda eski DEyronia.apk ile karismasin
            a = next((a for a in apk if a["name"] != "DEyronia.apk"), apk[0])
            url = a["browser_download_url"]
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "deyronia-indir"}), timeout=60):
                pass
            return s, url, a["size"]
        if i < deneme - 1:
            time.sleep(20)
    raise RuntimeError("Son surumde APK yok, mesaj degistirilmedi")


def icerik(s, url, boyut):
    v = html.escape(s["tag_name"].lstrip("v"))
    z = datetime.fromisoformat(s["published_at"].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=3)))
    yeni = html.escape((s.get("body") or "").strip()[:1200])
    m = (f"📱 <b>DEyronia uygulaması – v{v}</b>\n🗓 {z:%d.%m.%Y}  •  {boyut / 1048576:.1f} MB  •  Android\n\n"
         f"⬇️ <b>İndir:</b> {html.escape(url)}\n\n"
         + (f"🆕 <b>Bu sürümde</b>\n{yeni}\n\n" if yeni else "")
         + "⚠️ Sunucuya girmek için uygulama zorunludur. Atıldıysan ban yemedin, uygulaman eksik ya da kapalı.\n\n"
         "1️⃣ İndir ve yükle\n2️⃣ Oyundaki ismini birebir aynı yaz\n3️⃣ İstenen izinleri ver\n4️⃣ ARK'ı uygulamadan başlat, oynarken uygulamayı kapatma\n\n"
         "🇬🇧 Kicked? You are not banned. Install the app (Android), enter your exact in-game name, allow the permissions and start ARK from the app.")
    d = {"inline_keyboard": [[{"text": f"⬇️ İndir / Download v{v}", "url": url}]]}
    return v, m, d


def gonderi(m, d):
    return {"text": m, "parse_mode": "HTML", "link_preview_options": {"is_disabled": True}, "reply_markup": d}


def main():
    token, hedef = os.environ.get("BOT_TOKEN", "").strip(), os.environ.get("HEDEFLER", "").strip()
    if not token or not hedef:
        sys.exit("Kurulum eksik: KURULUM.bat dosyasini calistir")
    s, url, boyut = son_surum()
    v, m, d = icerik(s, url, boyut)
    hata = 0
    for h in hedef.split(","):
        sohbet, mesaj, *konu = h.strip().split(":")
        ek = {"message_thread_id": int(konu[0])} if konu else {}
        try:
            telegram(token, "editMessageText", chat_id=sohbet, message_id=int(mesaj), **gonderi(m, d))
            print("Guncellendi: v" + v)
        except RuntimeError as e:
            if "not modified" in str(e):
                print("Zaten guncel: v" + v)
            else:
                print("HATA", e)
                hata = 1
                continue
        if os.environ.get("DUYURU") == "1":
            try:
                telegram(token, "sendMessage", chat_id=sohbet, **ek, **gonderi(f"🚀 <b>DEyronia v{v} çıktı!</b> Lütfen uygulamanı güncelle.\n🇬🇧 New version is out, please update.", d))
                print("Duyuru atildi")
            except RuntimeError as e:
                print("HATA", e)
                hata = 1
    sys.exit(hata)


if __name__ == "__main__":
    main()
