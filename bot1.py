import asyncio
import random
from playwright.async_api import async_playwright
import winsound

URL_PAGE = "https://billetterie.psg.fr/fr/second/match-foot-masculin-paris-vs-lens-6"

async def detect_and_handle_captcha(page):
    """Détecte le captcha avec le texte exact et le gère proprement"""
    try:
        print("🔍 Vérification de la présence du captcha...")
        
        # Recherche du texte exact du captcha
        captcha_element = page.locator('span:has-text("Vérification de sécurité requise")')
        
        # Vérification si l'élément est visible avec un timeout court
        is_captcha_present = await captcha_element.is_visible(timeout=2000)
        
        if is_captcha_present:
            print("🚨 Captcha détecté ! Attente de 3-4 secondes pour le chargement...")
            
            # Attendre que le captcha se charge complètement
            await asyncio.sleep(random.uniform(3.0, 4.0))
            
            # Clic aux coordonnées spécifiées
            await page.mouse.click(68, 542)
            print("✅ Clic sur captcha effectué aux coordonnées (68, 542)")
            
            # Attendre encore 3-4 secondes après le clic
            print("⏳ Attente post-clic...")
            await asyncio.sleep(random.uniform(3.0, 4.0))
            
            return True
        else:
            print("✅ Pas de captcha détecté, continuez...")
            return False
            
    except Exception as e:
        print(f"❌ Erreur lors de la détection du captcha : {e}")
        return False

async def alert_user():
    """Fait un beep pour signaler à l'utilisateur"""
    try:
        winsound.Beep(1000, 600)
    except RuntimeError:
        winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)

async def open_page():
    async with async_playwright() as p:
        # Lance Chrome avec ton profil et protections anti-bot
        browser = await p.chromium.launch_persistent_context(
            user_data_dir="/root/bot_psg/user_data/profile_1",
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-infobars"
            ]
        )

        page = await browser.new_page()
        
        # Boucle pour gérer les captchas qui peuvent apparaître à tout moment
        while True:
            print("\n🔄 Chargement de la page...")
            await page.goto(URL_PAGE)
            
            # 🔒 Vérification captcha après CHAQUE chargement
            captcha_handled = await detect_and_handle_captcha(page)
            
            if captcha_handled:
                print("🔄 Captcha géré, rechargement de la page...")
                continue  # Recharge la page après avoir géré le captcha
            
            # Si pas de captcha, on sort de la boucle
            break
        
        print("Page ouverte ✅ Tu peux te connecter manuellement")
        await alert_user()

        # On garde la page ouverte indéfiniment
        print("🎯 Page prête ! Restant ouvert indéfiniment...")
        while True:
            await asyncio.sleep(60)

if __name__ == "__main__":
    asyncio.run(open_page())