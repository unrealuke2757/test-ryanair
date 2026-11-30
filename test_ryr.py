import sys
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo
import requests

ROME_TZ = ZoneInfo("Europe/Rome")

BASE_HEADERS = {
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "accept": "application/json, text/plain, */*",
    "accept-language": "it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7",
    "client": "desktop",
    "client-version": "4.202.0",
    "origin": "https://www.ryanair.com",
    "referer": "https://www.ryanair.com/it/it",
}

RYR_ROUTES = [
    ("QSR", "BGY"),
    ("BGY", "QSR"),
]


def log(msg):
    print(msg, flush=True)


def init_session():
    s = requests.Session()
    s.headers.update(BASE_HEADERS)
    try:
        r = s.get(
            "https://www.ryanair.com/it/it",
            headers={"accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"},
            timeout=20,
        )
        log(f"[INIT] Homepage HTTP {r.status_code} | cookies={list(s.cookies.keys())}")
    except Exception as e:
        log(f"[WARN] Init session fallito: {e}")
    return s


def check_ryanair_availability(session, origin, dest, date_out):
    url = "https://www.ryanair.com/api/booking/v4/it-it/availability"
    params = {
        "ADT": 1,
        "TEEN": 0,
        "CHD": 0,
        "INF": 0,
        "Origin": origin,
        "Destination": dest,
        "DateOut": date_out,
        "DateIn": "",
        "FlexDaysBeforeOut": 0,
        "FlexDaysOut": 0,
        "FlexDaysBeforeIn": 0,
        "FlexDaysIn": 0,
        "RoundTrip": "false",
        "ToUs": "AGREED",
    }
    r = session.get(url, params=params, timeout=20)
    log(f"[AVAIL] {origin}->{dest} {date_out} | HTTP {r.status_code}")
    if r.status_code != 200:
        log(f"[BODY] {r.text[:300]}")
        return None
    return r.json()


def parse_flights(data):
    flights = []
    if not isinstance(data, dict):
        return flights

    for trip in data.get("trips") or []:
        for date_item in trip.get("dates") or []:
            for fl in date_item.get("flights") or []:
                flights.append({
                    "flightNumber": fl.get("flightNumber"),
                    "time": fl.get("time"),
                    "faresLeft": fl.get("faresLeft"),
                    "infantsLeft": fl.get("infantsLeft"),
                })
    return flights


def main():
    today_str = datetime.now(ROME_TZ).strftime("%Y-%m-%d")
    log(f"[START] Test disponibilita Ryanair QSR per oggi {today_str}...")
    session = init_session()

    for o, d in RYR_ROUTES:
        data = check_ryanair_availability(session, o, d, today_str)
        flights = parse_flights(data)
        log(f"[OK] {o}->{d} {today_str}: trovati {len(flights)} voli")
        for f in flights:
            log(f"  - Volo {f['flightNumber']} | {f['time']} | faresLeft={f['faresLeft']}")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("[FATAL ERROR]")
        traceback.print_exc(file=sys.stdout)
        sys.stdout.flush()
        sys.exit(1)
