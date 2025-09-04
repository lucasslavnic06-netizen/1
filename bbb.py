import asyncio
import random
import os
from playwright.async_api import async_playwright
import winsound
import aiohttp  # ✅ NEW: pour l’envoi au webhook Discord

try:
    from win10toast import ToastNotifier
    toaster = ToastNotifier()
except ImportError:
    toaster = None

URL_PAGE = "https://billetterie.psg.fr/fr/second/match-foot-masculin-paris-vs-lens-6"
BLOCK_IDS = ["xamkabqovq", "dweoyzjkxv", "nlzopbnobe"]  # nlzopbnobe AUTEUIL
PROXY_FILE = "proxys.txt"
USE_PROXY_LIST = True
current_proxy_index = 0
PROXY_LIST = []
RAW_PROXY_LINES = []
captcha_streak = 0

# 🔥 Optimisations vitesse
REFRESH_INTERVAL_MIN = 1.2
REFRESH_INTERVAL_MAX = 1.7
BLOCK_CHECK_TIMEOUT = 50
BUY_CLICK_MIN = 0.03
BUY_CLICK_MAX = 0.08

# ------------------- NEW: Discord -------------------
DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/1412917197940064360/TduQDVC8p1Bwsl2qbgI7LOx1inM1C5V-0YHJ6FVok5D-hUHQKGd-Dn1GQnnK2SNNM8_X"  # ⚠️ Colle ici ton webhook (ex: "https://discord.com/api/webhooks/....")

async def alert_discord(final_url: str):
    """Envoie une notification Discord avec l’URL finale."""
    if not DISCORD_WEBHOOK_URL:
        print("⚠️ Webhook Discord non configuré (DISCORD_WEBHOOK_URL vide)")
        return
    payload = {
        "content": f"🚨 Une place a été ajoutée au panier !\n🔗 URL finale : {final_url}"
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(DISCORD_WEBHOOK_URL, json=payload) as resp:
                if resp.status == 204:
                    print("✅ Notification Discord envoyée")
                else:
                    print(f"⚠️ Erreur en envoyant la notification Discord: HTTP {resp.status}")
    except Exception as e:
        print(f"❌ Exception Discord webhook: {e}")
# ----------------------------------------------------

# ------------------- Proxy -------------------
def load_proxys_from_file():
    global PROXY_LIST, RAW_PROXY_LINES
    if not os.path.exists(PROXY_FILE):
        print(f"⚠️ Fichier {PROXY_FILE} non trouvé !")
        return False
    try:
        PROXY_LIST = []
        RAW_PROXY_LINES = []
        with open(PROXY_FILE, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        for line in lines:
            RAW_PROXY_LINES.append(line.rstrip("\n"))
            clean_line = line.strip()
            if not clean_line or clean_line.startswith('#') or "#BLOCKED" in clean_line:
                continue
            if clean_line.lower() == "direct":
                PROXY_LIST.append(None)
                continue
            if ':' in clean_line and clean_line.count(':') >= 3:
                parts = clean_line.split(':')
                server, port = parts[0], parts[1]
                username = ':'.join(parts[2:-1])
                password = parts[-1]
                PROXY_LIST.append({"server": f"http://{server}:{port}", "username": username, "password": password, "raw": clean_line})
            elif '|' in clean_line:
                parts = clean_line.split('|')
                server_port, username, password = parts[0], parts[1], parts[2]
                PROXY_LIST.append({"server": f"http://{server_port}", "username": username, "password": password, "raw": clean_line})
            elif '@' in clean_line:
                auth_part, server_part = clean_line.split('@', 1)
                username, password = auth_part.split(':', 1)
                PROXY_LIST.append({"server": f"http://{server_part}", "username": username, "password": password, "raw": clean_line})
            else:
                PROXY_LIST.append({"server": f"http://{clean_line}", "raw": clean_line})
        print(f"✅ {len(PROXY_LIST)} proxys utilisables (hors #BLOCKED)")
        return True
    except Exception as e:
        print(f"❌ Erreur lors du chargement des proxys : {e}")
        return False

def mark_proxy_as_blocked(proxy_raw):
    global RAW_PROXY_LINES
    try:
        updated_lines = []
        for line in RAW_PROXY_LINES:
            if line.strip() == proxy_raw:
                updated_lines.append(line + " #BLOCKED")
            else:
                updated_lines.append(line)
        with open(PROXY_FILE, 'w', encoding='utf-8') as f:
            f.write("\n".join(updated_lines))
        print(f"🚫 Proxy bloqué : {proxy_raw}")
    except Exception as e:
        print(f"❌ Impossible de marquer le proxy bloqué : {e}")

async def get_next_proxy():
    global current_proxy_index
    if not PROXY_LIST:
        print("⚠️ Aucun proxy configuré")
        return None
    proxy = PROXY_LIST[current_proxy_index]
    current_proxy_index = (current_proxy_index + 1) % len(PROXY_LIST)
    if proxy is None:
        print("🌐 Proxy direct")
    else:
        print(f"🌐 Proxy actuel: {proxy.get('server','')}")
    return proxy

# ------------------- Captcha & alertes -------------------
async def detect_and_handle_captcha(page, proxy=None):
    global captcha_streak
    try:
        captcha_element = page.locator('span:has-text("Vérification de sécurité requise")')
        if await captcha_element.is_visible(timeout=4000):
            captcha_streak += 1
            print(f"🚨 Captcha détecté ! Streak={captcha_streak}")
            await asyncio.sleep(random.uniform(8.0,9.0))
            await page.mouse.click(68,542)
            await asyncio.sleep(random.uniform(8.0,9.0))
            if captcha_streak >=3 and USE_PROXY_LIST and proxy and "raw" in proxy:
                mark_proxy_as_blocked(proxy["raw"])
                return "CAPTCHA_LIMIT"
            return True
        captcha_streak=0
        return False
    except:
        return False

async def alert_user(page):
    try: winsound.Beep(1000,600)
    except: winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
    await page.evaluate('() => { alert("🚨 Une place a été ajoutée au panier ! Dépêche-toi !"); }')
    if toaster:
        toaster.show_toast("PSG Billetterie","🚨 Une place a été ajoutée au panier !",duration=8,threaded=True)

async def alert_access_restricted():
    try:
        for _ in range(3):
            winsound.Beep(400,800)
            await asyncio.sleep(0.2)
    except: winsound.PlaySound("SystemHand", winsound.SND_ALIAS)

# ------------------- File & restriction -------------------
async def detect_access_restriction(page):
    try: return await page.locator('span:has-text("Accès restreint")').is_visible(timeout=2000)
    except: return False

async def detect_queue(page):
    try: return await page.locator('#lbHeaderH2:has-text("FILE D’ATTENTE")').is_visible(timeout=2000)
    except: return False

# ------------------- Bloc & panier -------------------
async def select_block(page):
    for block_id in BLOCK_IDS:
        try:
            elem = page.locator(f'polygon[data-block-id="{block_id}"]')
            await elem.wait_for(state="visible", timeout=BLOCK_CHECK_TIMEOUT)
            box = await elem.bounding_box()
            if box:
                await page.mouse.click(box["x"]+box["width"]/2, box["y"]+box["height"]/2)
                print(f"Bloc sélectionné ⚡ {block_id}")
                return True
        except: continue
    return False

# ------------------- Nouveau: Actions panier -------------------
async def handle_cart_steps(page):
    try:
        # 1️⃣ Voir mon panier
        panier_btn = page.locator('span.ctaFullLabel:has-text("Voir mon panier")').first
        await panier_btn.scroll_into_view_if_needed()
        await panier_btn.click(force=True)
        print("➡️ Cliqué sur 'Voir mon panier'")
        await asyncio.sleep(3)  # laisser le panier se charger

        # 2️⃣ Bouton Continuer via JSPath
        await page.evaluate("""
        () => {
            const btn = document.querySelector("body > main > div.section.section--light.section--start > div > div > div:nth-child(2) > div > div.checkoutSummaryToolbar > div > div > button");
            if(btn) btn.click();
        }
        """)
        print("➡️ Cliqué sur 'Continuer' via JSPath")
        await asyncio.sleep(2)  # laisser le DOM se stabiliser

        # 3️⃣ Checkbox via JSPath
        await page.evaluate("""
        () => {
            const checkbox = document.querySelector("body > main > div.section.section--light.section--start > div > div > div:nth-child(1) > div > div.cardBox.tos > div > div > div > label > span.absolute.customCheckbox");
            if(checkbox) checkbox.click();
        }
        """)
        print("➡️ Checkbox cliquée via JSPath")
        await asyncio.sleep(1.0)

        # 4️⃣ Bouton Payer via JSPath
        await page.evaluate("""
        () => {
            const payerBtn = document.querySelector("body > main > div.section.section--light.section--start > div > div > div:nth-child(2) > div > div.checkoutSummaryToolbar > div > div > button > span > span");
            if(payerBtn) payerBtn.click();
        }
        """)
        print("➡️ Bouton Payer cliqué via JSPath")

        # Attendre que la navigation/redirection vers /payment/ se fasse
        try:
            await page.wait_for_url("**/payment/**", timeout=10000)
        except:
            pass  # si timeout, on continue quand même

        # 5️⃣ URL finale complète
        final_url = page.url
        print(f"🔗 URL finale complète : {final_url}")

        # ✅ NEW: Envoi Discord avec l’URL finale
        await alert_discord(final_url)

        # 6️⃣ Laisser la main à l'utilisateur
        print("🛑 Script terminé, vous pouvez prendre la main manuellement.")
        while True:
            await asyncio.sleep(60)

    except Exception as e:
        print(f"❌ Erreur pendant les étapes panier : {e}")
        print("🛑 Script arrêté, intervention manuelle requise.")
        while True:
            await asyncio.sleep(60)

# ------------------- Bot principal -------------------
async def run_bot_with_proxy(proxy=None):
    global captcha_streak
    browser_args = ["--disable-blink-features=AutomationControlled","--disable-infobars","--disable-plugins","--disable-extensions","--no-sandbox"]
    browser_config={"user_data_dir":"C:/Users/lucas/AppData/Local/Google/Chrome/User Data/Default","headless":False,"args":browser_args,"timeout":60000}
    if proxy: browser_config["proxy"]=proxy

    async with async_playwright() as p:
        browser = await p.chromium.launch_persistent_context(**browser_config)
        page = await browser.new_page()

        while True:
            print("\n🔄 Chargement page match...")
            await page.goto(URL_PAGE, wait_until="domcontentloaded")

            # File d'attente
            for _ in range(3):
                if await detect_queue(page):
                    print("⏳ File d'attente détectée → attente 60s")
                    while await detect_queue(page): await asyncio.sleep(60)
                    print("✅ File d'attente terminée")
                else: break

            # Captcha
            status = await detect_and_handle_captcha(page, proxy)
            if status=="CAPTCHA_LIMIT": return "CAPTCHA_LIMIT"
            elif status: continue

            # Restriction
            if await detect_access_restriction(page):
                await alert_access_restricted()
                return "RESTRICTED"

            # Bloc
            if not await select_block(page):
                print("Aucun bloc dispo → refresh")
                await asyncio.sleep(random.uniform(REFRESH_INTERVAL_MIN,REFRESH_INTERVAL_MAX))
                continue

            # Tentative d'achat
            try:
                await asyncio.sleep(random.uniform(BUY_CLICK_MIN,BUY_CLICK_MAX))
                item_toggle = page.locator('button[data-component="DropdownToggle"]').first
                await item_toggle.click()
                dropdown = page.locator('div.bookingResaleCtnt').first
                await dropdown.wait_for(state="visible", timeout=BLOCK_CHECK_TIMEOUT)
                buy_btn = dropdown.locator("button.bookingResaleCartBtn").first
                await buy_btn.click()
                print("✅ Clic sur 'Acheter'")
                await alert_user(page)

                # Étapes panier
                await handle_cart_steps(page)

            except Exception as e:
                print(f"Bloc vide ou erreur → refresh ({e})")
                await asyncio.sleep(random.uniform(REFRESH_INTERVAL_MIN,REFRESH_INTERVAL_MAX))
                continue

async def run_bot():
    global captcha_streak
    captcha_streak=0
    if USE_PROXY_LIST:
        if not load_proxys_from_file(): return
        print("🚀 Bot avec rotation proxys...")
    else:
        print("🚀 Bot VPN direct...")

    while True:
        proxy = await get_next_proxy() if USE_PROXY_LIST else None
        captcha_streak=0
        try:
            result = await run_bot_with_proxy(proxy)
            if result=="RESTRICTED":
                if USE_PROXY_LIST: continue
                else: break
            elif result=="CAPTCHA_LIMIT":
                if USE_PROXY_LIST:
                    print("🔄 Trop de captchas → changement proxy")
                    continue
                else:
                    print("🛑 Trop de captchas VPN direct → arrêt")
                    break
        except Exception as e:
            print(f"❌ Erreur: {e}")
            if not USE_PROXY_LIST: break
            continue

if __name__=="__main__":
    asyncio.run(run_bot())
