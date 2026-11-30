import sys
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

ROME_TZ = ZoneInfo("Europe/Rome")


def log(msg):
    print(msg, flush=True)


def run_seatmap_check(origin="QSR", dest="BGY", date_out=None):
    if not date_out:
        date_out = datetime.now(ROME_TZ).strftime("%Y-%m-%d")

    url = (
        f"https://www.ryanair.com/it/it/trip/flights/select?"
        f"adults=1&teens=0&children=0&infants=0&dateOut={date_out}&dateIn="
        f"&isConnectedFlight=false&discount=0&promoCode=&isReturn=false"
        f"&originIata={origin}&destinationIata={dest}"
        f"&tpAdults=1&tpTeens=0&tpChildren=0&tpInfants=0&tpStartDate={date_out}"
        f"&tpEndDate=&tpDiscount=0&tpPromoCode=&tpOriginIata={origin}&tpDestinationIata={dest}"
    )

    log(f"[START] Apertura volo {origin}->{dest} per {date_out}")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            locale="it-IT",
            timezone_id="Europe/Rome",
            viewport={"width": 1440, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        # Intercetta eventuali risposte JSON con i posti
        seat_payloads = []
        def on_response(resp):
            try:
                if "seat" in resp.url.lower() or "graphql" in resp.url.lower():
                    ct = resp.headers.get("content-type", "")
                    if "json" in ct:
                        txt = resp.text()
                        if "seatmap" in txt.lower() or '"1a"' in txt.lower() or '"designator"' in txt.lower():
                            seat_payloads.append((resp.url, txt[:500]))
                            log(f"[NET MATCH] {resp.url} ({len(txt)} chars)")
            except Exception:
                pass

        page.on("response", on_response)

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(4000)
            log(f"[STEP 1] Pagina caricata: {page.url}")

            # 1. Accetta cookie se presente
            for sel in [
                'button[data-ref="cookie.accept-all"]',
                'button:has-text("Sì, accetto")',
                'button:has-text("Accetta tutti")',
            ]:
                btn = page.locator(sel).first
                if btn.is_visible():
                    btn.click()
                    log("[STEP 1] Cookie accettati.")
                    page.wait_for_timeout(1000)
                    break

            # 2. Seleziona il primo volo disponibile
            flight_card = page.locator('flight-card-new, [data-e2e="flight-card--outbound"]').first
            flight_card.wait_for(state="visible", timeout=20000)
            flight_card.click()
            log("[STEP 2] Volo selezionato.")
            page.wait_for_timeout(2000)

            # 3. Seleziona tariffa Basic / Value
            for sel in [
                '[data-e2e="fare-card--standard"] button',
                'button:has-text("Continua con Basic")',
                'button:has-text("Basic")',
                '[data-e2e="value"]',
            ]:
                btn = page.locator(sel).first
                if btn.is_visible():
                    btn.click()
                    log(f"[STEP 3] Tariffa selezionata ({sel}).")
                    page.wait_for_timeout(2000)
                    break

            # Eventuale popup conferma Basic
            confirm_basic = page.locator('button:has-text("Continua con Basic")').first
            if confirm_basic.is_visible():
                confirm_basic.click()
                page.wait_for_timeout(1500)

            # 4. Accedi più tardi (ospite)
            for sel in [
                'button:has-text("Accedi più tardi")',
                'span:has-text("Accedi più tardi")',
            ]:
                btn = page.locator(sel).first
                if btn.is_visible():
                    btn.click()
                    log("[STEP 4] Cliccato 'Accedi più tardi'.")
                    page.wait_for_timeout(1500)
                    break

            # 5. Compila passeggero fittizio
            title_dd = page.locator('button.dropdown__toggle').first
            if title_dd.is_visible():
                title_dd.click()
                page.wait_for_timeout(500)
                page.locator('ry-dropdown-item:has-text("Sig.")').first.click()

            page.locator('input[id*="name"]').nth(0).fill("Mario")
            page.locator('input[id*="surname"]').nth(0).fill("Rossi")
            log("[STEP 5] Passeggero fittizio inserito.")

            # 6. Continua verso i posti
            page.locator('button:has-text("Continua")').last.click()
            log("[STEP 6] Avanzamento verso la mappa posti...")
            page.wait_for_url("**/seats**", timeout=25000)
            page.wait_for_timeout(5000)
            log(f"[STEP 6] Arrivato su: {page.url}")

            # 7. Conteggio posti dal DOM
            total_seats = page.locator('button.seatmap__seat').count()
            unavailable_seats = page.locator('button.seatmap__seat--unavailable, span.seatmap__seat--unavailable').count()
            available_seats = page.locator('button.seatmap__seat:not(.seatmap__seat--unavailable)').count()

            log(f"[RISULTATO DOM] Totale rilevati={total_seats} | Non disponibili={unavailable_seats} | Disponibili={available_seats}")
            log(f"[RISULTATO NET] Payload intercettati={len(seat_payloads)}")

            page.screenshot(path="debug_seatmap.png", full_page=True)

        except PWTimeout as e:
            log(f"[TIMEOUT] Bloccato su {page.url}: {e}")
            page.screenshot(path="debug_seatmap.png", full_page=True)
        except Exception as e:
            log(f"[ERRORE] {e}")
            traceback.print_exc(file=sys.stdout)
            page.screenshot(path="debug_seatmap.png", full_page=True)
        finally:
            browser.close()


if __name__ == "__main__":
    run_seatmap_check("QSR", "BGY")
