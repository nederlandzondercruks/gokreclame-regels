"""Controleert de tijdlijn van Nederlandse regels voor gokreclame tegen de officiële bronnen.

Elke regel in data/regels.json heeft een bron_url en een controle_zin: een zin die op die pagina moet staan. Het programma
leest elke bronpagina, zoekt de zin en schrijft het resultaat naar data/status.json. Het wijzigt data/regels.json nooit:
een mens leest de nieuwe publicatie, schrijft de regel in eigen woorden en zet er bron, datum en controle_zin bij.

Gebruik:
  python -I scripts/bijwerken.py --valideer                 controleer de opbouw van data/regels.json (geen netwerk)
  python -I scripts/bijwerken.py --controleer               lees alle bronpagina's en schrijf data/status.json
  python -I scripts/bijwerken.py --controleer --map <map>   lees opgeslagen pagina's (map met _log.tsv) in plaats van het web
  python -I scripts/bijwerken.py --csv                      maak data/regels.csv opnieuw uit de JSON

Alleen de standaardbibliotheek. Hoogstens 1 verzoek per seconde, een User-Agent die dit project noemt, robots.txt wordt
gevolgd. Staat ALL_PROXY op een socks-adres, dan loopt het verkeer via curl.
"""
import argparse
import csv
import datetime as dt
import html
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
USER_AGENT = "ocz-gokreclame-regels/1.0 (open timeline of Dutch gambling advertising rules; https://onlinecasinozondercruks.io/)"
MIN_INTERVAL = 1.05
TOEGESTANE_HOSTS = {"zoek.officielebekendmakingen.nl", "www.rijksoverheid.nl", "www.tweedekamer.nl"}
TYPES = {"regel", "uitleg", "aankondiging"}
VELDEN = ["id", "type", "ingangsdatum", "besluitdatum", "gepubliceerd_op", "onderwerp", "regel", "geldt_voor", "bron_titel",
          "bron_kenmerk", "bron_url", "aanvullende_bronnen", "controle_zin", "gelezen_op", "opmerking"]


# ---------- opbouw controleren (zonder netwerk, getest) ----------

def is_datum(s):
    try:
        dt.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def valideer(rijen):
    """Geeft een lijst met fouten; leeg betekent in orde."""
    fouten, ids = [], set()
    for r in rijen:
        rid = r.get("id", "?")
        for v in VELDEN:
            if v not in r:
                fouten.append(f"{rid}: veld {v} ontbreekt")
        if rid in ids:
            fouten.append(f"{rid}: dubbel id")
        ids.add(rid)
        if r.get("type") not in TYPES:
            fouten.append(f"{rid}: onbekend type {r.get('type')!r}")
        for v in ("besluitdatum", "gepubliceerd_op", "gelezen_op"):
            if not is_datum(r.get(v, "")):
                fouten.append(f"{rid}: {v} is geen datum")
        if r.get("ingangsdatum") and not is_datum(r["ingangsdatum"]):
            fouten.append(f"{rid}: ingangsdatum is geen datum")
        if r.get("type") == "regel" and not r.get("ingangsdatum"):
            fouten.append(f"{rid}: een regel heeft een ingangsdatum nodig")
        urls = [r.get("bron_url", "")] + [a.get("url", "") for a in r.get("aanvullende_bronnen", [])]
        for u in urls:
            p = urllib.parse.urlparse(u)
            if p.scheme != "https" or p.netloc not in TOEGESTANE_HOSTS:
                fouten.append(f"{rid}: bron buiten de toegestane hosts: {u}")
        if not r.get("controle_zin"):
            fouten.append(f"{rid}: controle_zin ontbreekt")
    return fouten


def normaal(tekst):
    t = html.unescape(tekst).replace("’", "'").replace("‘", "'").replace(" ", " ")
    return " ".join(re.sub(r"<[^>]+>", " ", t).split()).lower()


def zichtbare_tekst(raw):
    return normaal(re.sub(r"(?is)<(script|style|noscript|template)\b.*?</\1>", " ", raw))


def controleer_rij(rij, lees):
    """lees(url) -> (status, tekst). Geeft een dict met het resultaat voor deze rij."""
    uit = {"id": rij["id"], "bron_url": rij["bron_url"]}
    status, tekst = lees(rij["bron_url"])
    uit["http"] = status
    if status != 200:
        uit["zin_gevonden"] = False
        uit["probleem"] = "bron niet bereikbaar"
        return uit
    uit["zin_gevonden"] = normaal(rij["controle_zin"]) in zichtbare_tekst(tekst)
    if not uit["zin_gevonden"]:
        uit["probleem"] = "controle_zin staat niet meer op de pagina: lees de bron opnieuw"
    extra = []
    for a in rij.get("aanvullende_bronnen", []):
        s, _ = lees(a["url"])
        extra.append({"url": a["url"], "http": s})
    if extra:
        uit["aanvullende_bronnen"] = extra
    return uit


# ---------- gegevens ----------

def lees_json(pad, standaard):
    p = pathlib.Path(pad)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else standaard


def schrijf_json(pad, waarde):
    pathlib.Path(pad).write_text(json.dumps(waarde, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def csv_waarde(r, v):
    w = r[v]
    if v == "onderwerp":
        return ";".join(w)
    if v == "aanvullende_bronnen":
        return ";".join(a["url"] for a in w)
    return w


def schrijf_csv(rijen, pad):
    with open(pad, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n", quoting=csv.QUOTE_ALL)
        w.writerow(VELDEN)
        for r in sorted(rijen, key=lambda r: (r["ingangsdatum"] or r["besluitdatum"], r["id"])):
            w.writerow([csv_waarde(r, v) for v in VELDEN])


# ---------- netwerk ----------

class Lezer:
    """Haalt pagina's op: 1 verzoek per seconde, robots.txt gevolgd, desnoods via curl en een socks-proxy."""

    def __init__(self, map_=None):
        self.laatste = 0.0
        proxy = os.environ.get("ALL_PROXY") or os.environ.get("all_proxy") or ""
        self.via_curl = proxy.lower().startswith("socks")
        self.robots = {}
        self.map = None
        if map_:
            self.map = {}
            for regel in (pathlib.Path(map_) / "_log.tsv").read_text(encoding="utf-8").splitlines():
                url, status, _grootte, naam, _dag = regel.split("\t")
                self.map[url] = (int(status), (pathlib.Path(map_) / naam).read_text(encoding="utf-8", errors="replace"))

    def _wacht(self):
        rest = MIN_INTERVAL - (time.monotonic() - self.laatste)
        if rest > 0:
            time.sleep(rest)
        self.laatste = time.monotonic()

    def _ophalen(self, url):
        self._wacht()
        if self.via_curl:
            r = subprocess.run(["curl", "-s", "-L", "--compressed", "-m", "40", "-A", USER_AGENT, "-w", "\n%{http_code}", url],
                               capture_output=True)
            tekst = r.stdout.decode("utf-8", "replace")
            kop, _, status = tekst.rpartition("\n")
            return int(status or 0), kop
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, ""
        except OSError as e:
            return 0, str(e)

    def _mag(self, url):
        p = urllib.parse.urlparse(url)
        host = p.scheme + "://" + p.netloc
        if host not in self.robots:
            status, tekst = self._ophalen(host + "/robots.txt")
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(tekst.splitlines() if status == 200 else [])
            self.robots[host] = rp if status < 500 and status != 0 else None
        rp = self.robots[host]
        return rp is not None and rp.can_fetch(USER_AGENT, url)

    def get(self, url):
        if self.map is not None:
            return self.map.get(url, (0, "niet opgeslagen"))
        if not self._mag(url):
            return 403, "robots.txt verbiedt of geeft een serverfout"
        return self._ophalen(url)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--valideer", action="store_true")
    ap.add_argument("--controleer", action="store_true")
    ap.add_argument("--map")
    ap.add_argument("--csv", action="store_true")
    a = ap.parse_args(argv)
    rijen = lees_json(DATA / "regels.json", [])
    if a.csv:
        schrijf_csv(rijen, DATA / "regels.csv")
        return 0
    if a.valideer:
        fouten = valideer(rijen)
        for f in fouten:
            print(f)
        print("%d regels, %d fouten" % (len(rijen), len(fouten)))
        return 1 if fouten else 0
    if a.controleer:
        lezer = Lezer(a.map)
        res = [controleer_rij(r, lezer.get) for r in rijen]
        slecht = [r for r in res if not r["zin_gevonden"]]
        schrijf_json(DATA / "status.json", {"gecontroleerd_op": dt.date.today().isoformat(), "regels": len(res),
                                            "in_orde": len(res) - len(slecht), "resultaat": res})
        print("%d van %d regels: controle_zin op de bronpagina gevonden" % (len(res) - len(slecht), len(res)))
        for r in slecht:
            print("  controleren:", r["id"], r.get("probleem", ""))
        return 1 if slecht else 0
    ap.error("kies --valideer, --controleer of --csv")


if __name__ == "__main__":
    sys.exit(main())
