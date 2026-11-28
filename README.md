# Užsakymų pristatymų maršrutų optimizavimas

Kursinio darbo (Programų sistemų projektavimas) II etapo prototipas: sistema
iš nepriskirtų užsakymų ir kelionės laikų matricos sugeneruoja optimaliausią
pristatymo maršrutą, kuris prasideda ir pasibaigia sandėlyje.

Pagrindinis modulis – **maršruto generavimas** artimiausio kaimyno (nearest
neighbour) algoritmu. Pagalbinės funkcijos: maršruto koregavimas (pradinio
maršruto palyginimas) ir maršrutų peržiūra (CLI išvestis).

---

## Reikalavimai

| Įrankis | Versija |
|---|---|
| Python | 3.14 (žr. `.python-version`) |
| uv | 0.13.10 |
| pytest | ≥ 8.3 (įdiegiama automatiškai `uv sync` metu) |

Išorinių paslaugų ar API raktų nereikia – sistema veikia visiškai vietoje ir
nesinaudoja AI.

---

## Įdiegimas

```bash
uv sync
```

Komanda sukuria `.venv`, įdiegia `pytest` ir projektą redaguojamu (`editable`)
režimu.

---

## Paleidimas (viena komanda)

```bash
uv run kursinis --client client_a --data data
```

Laukiama išvestis:

```
Klientas:        client_a
Užsakymų:        20 (iškrovimas 5 min / užsakymas)
Pradinis:        S -> Seimyniskiu g. 3 -> ... -> S                     679 min
Optimizuotas:    S -> Basanaviciaus g. 30 -> ... -> S                  446 min
Sutaupyta:       233 min
```

### Parametrai

| Parametras | Reikšmė | Numatytasis |
|---|---|---|
| `--client` | kliento identifikatorius (privalomas) | – |
| `--data` | katalogas su klientų duomenimis | `data` |
| `--unload` | iškrovimo trukmė vienam užsakymui, min | `5` |
| `--initial-route` | pradinė seka, pvz. `C,A,B` | užsakymų įvedimo tvarka |
| `--json` | rezultatas JSON formatu | išjungta |

---

## Grafinė sąsaja (Streamlit)

```bash
uv run streamlit run src/kursinis/web/app.py
```

Atidaroma `http://localhost:8501`. Sąsajoje:

| Elementas | Veiksmas |
|---|---|
| Šoninis meniu → **Klientas** | pasirenkamas `client_a` arba `client_b` |
| **Iškrovimo trukmė** | keičiama min / užsakymas (numatyta 5) |
| **Pradinis maršrutas** | palyginimo bazė, iš anksto užpildyta užsakymų tvarka |
| **Optimizuoti maršrutą** | parodo tris metrikas, rezultatą ir stočių lentelę |

Klaidos atvejis demonstruojamas įvedus pradiniame maršrute adresą, kurio nėra
matricoje arba užsakymuose – sąsaja parodys raudoną `Klaida: ...` pranešimą ir
maršruto negeneruos.

Sąsaja turi `src/` `sys.path` atsarginį variantą, todėl veikia ir be
`uv sync` įdiegto paketo. Verslo logikos joje nėra – ji kviečia
`RoutingService` ir `ClientScopedRepository`, kaip ir CLI.

---

## Testai

```bash
uv run pytest
```

Laukiama: `36 passed`.

Testai tikrina konkrečius rezultatus (tikslūs skaičiai ir sekos), o ne tik
tai, kad klaida neiškelta:

| Failas | Ką tikrina |
|---|---|
| `tests/test_optimizer.py` | įprastas atvejis (60 min), jau optimalus maršrutas, prastesnis kandidatas, lygaus ilgio atvejis, vienodi adresai |
| `tests/test_errors.py` | nežinomas adresas, tuščias adresas, tuščias sąrašas, neteisingas pradinis maršrutas, blogas CSV |
| `tests/test_verslo_taisykles.py` | 1–3 verslo taisyklės, I etapo pavyzdys 80 → 60, pavyzdinių duomenų dydžiai |
| `tests/test_klientu_atskyrimas.py` | klientų duomenų atskyrimas (6 testai) |
| `tests/test_performance.py` | našumo kriterijus: 500 adresų < 5 s |
| `tests/test_web_sasaja.py` | Streamlit sąsajos pagalbinės funkcijos (4 testai) |

**Klientų izoliacijos testas** (`test_cross_client_order_is_rejected_by_service`)
parodo, kad `client_b` užsakymo optimizuoti `client_a` kontekste neįmanoma –
metama `CrossClientAccessError`. Atskyrimą užtikrina logika, o ne sąsajos
paslėpimas.

---

## Pavyzdiniai duomenys

```
data/
├── client_a/          # 20 Vilniaus miesto adresų, 210 matricos eilučių
│   ├── orders.csv
│   └── travel_times.csv
└── client_b/          # 12 Lietuvos miestų, 78 matricos eilučių
    ├── orders.csv
    └── travel_times.csv
```

### `orders.csv`

```csv
order_id,address,client_id
1,Seimyniskiu g. 3,client_a
2,Pylimo g. 18,client_a
3,Zirmunu g. 70,client_a
...
```

Įvedimo tvarka svarbi: ji sudaro **pradinį (neoptimizuotą) maršrutą**. Todėl
`client_a` užsakymai CSV faile išdėstyti sąmoningai neoptimalia tvarka –
optimizavimas turi ką pagerinti.

### `travel_times.csv`

```csv
from,to,minutes
S,Gedimino pr. 1,26
S,Konstitucijos pr. 5,15
Gedimino pr. 1,Konstitucijos pr. 5,7
...
Gedimino pr. 1,Pilies g. 12,6
```

Matrica laikoma simetriška: `A -> B` ir `B -> A` kainuoja tiek pat, todėl CSV
pateikiama tik viena kryptis. Sandėlio raktas – `S`.

**Kaip generuoti duomenys.** `client_a` laikai sugeneruoti atsitiktinai, bet
išlaikant trikampio nelygybę (kelias tarp dviejų taškų niekada ilgesnis už
kelią per sandėlį) – todėl skaičiai atrodo realistiškai. `client_b` laikai
apskaičiuoti pagal realias miestų koordinates (Haversine × 1,25 kelio
vingiavimui, 70 km/h).

### Rezultatai su pavyzdiniais duomenimis

| Klientas | Užsakymų | Pradinis | Optimizuotas | Sutaupyta |
|---|---|---|---|---|
| `client_a` | 20 | 679 min | 446 min | **233 min** |
| `client_b` | 12 | 2172 min | 1012 min | **1160 min** |

---

## Demonstravimo žingsniai

**1. Įprastas scenarijus – 20 užsakymų, 679 → 446 min:**

```bash
uv run kursinis --client client_a --data data
```

```
Klientas:        client_a
Užsakymų:        20 (iškrovimas 5 min / užsakymas)
Pradinis:        S -> Seimyniskiu g. 3 -> Pylimo g. 18 -> ... -> S   679 min
Optimizuotas:    S -> Basanaviciaus g. 30 -> Vokieciu g. 22 -> ... -> S  446 min
Sutaupyta:       233 min
```

Tas pats per Streamlit: `uv run streamlit run src/kursinis/web/app.py`.

**2. Ribinis atvejis – pradinis maršrutas jau optimalus:**

Sąsajoje įvedus optimizuotą seką kaip pradinę, `improved=False` ir laikas
nekinta: sistema nepatvirtina pagerinimo, kurio nėra.

**3. Klaidos atvejis – adresas, kurio nėra matricoje:**

```bash
uv run kursinis --client client_a --data data --initial-route "Seimyniskiu g. 3,Nera tokio"
```

Išėjimas (į `stderr`, išėjimo kodas `1`):

```
Klaida: Adresas 'Seimyniskiu g. 3' nerastas kelionės laikų matricoje – maršrutas negeneruojamas.
```

Maršrutas negeneruojamas, o ne grąžinamas dalinis rezultatas.

**4. Klaidos atvejis – pradiniame maršrute trūksta adresų:**

```bash
uv run kursinis --client client_a --data data --initial-route "Seimyniskiu g. 3,Pylimo g. 18"
```

```
Klaida: Neteisingas pradinis maršrutas: adresai neatitinka užsakymų (trūksta adresų (18): ['Antakalnio g. 45', 'Basanaviciaus g. 30', 'Dominikonu g. 15'] ir kiti).
```

Ilgi sąrašai sutrumpinami iki trijų adresų, kad pranešimas liktų įskaitomas.

**5. Klientų duomenų atskyrimas:**

```bash
uv run kursinis --client client_b --data data
```

`client_b` turi savo 12 miestų ir savo matricą: 2172 min → 1012 min. Rezultatai
nesikerta su `client_a`, o bandymas apdoroti svetimą užsakymą meta
`CrossClientAccessError` (žr. `tests/test_klientu_atskyrimas.py`).

**6. Testai:**

```bash
uv run pytest
```

## Kodo struktūra

```
src/kursinis/
├── domain/            # gryna logika, jokio I/O
│   ├── models.py      # Order, Route, DistanceMatrix
│   ├── errors.py      # verslo klaidų hierarchija
│   └── optimizer.py   # artimiausias kaimynas, laiko skaičiavimas
├── application/
│   └── marsruto_servisas.py    # verslo taisyklės ir validacija
├── infrastructure/
│   ├── csv_duomenys.py         # CSV nuskaitymas
│   └── kliento_duomenys.py     # kliento kontekstas (multitenancy)
├── cli/app.py         # argparse, išvestis
├── web/app.py         # Streamlit sąsaja
└── __init__.py        # main() įėjimo taškas
```

Sąsaja (`cli/`) nežino apie algoritmą, algoritmas (`domain/`) nežino apie
failus, o duomenų sluoksnis (`infrastructure/`) neturi verslo taisyklių.

### Verslo taisyklės ir kur jos realizuotos

| # | Taisyklė | Vieta |
|---|---|---|
| 1 | Maršrutas prasideda ir baigiasi sandėlyje `S` | `domain/optimizer.py` |
| 2 | Rezultatas ne ilgesnis už pradinį maršrutą | `domain/optimizer.py: select_route` |
| 3 | Kiekvienas adresas aplankomas vieną kartą | `domain/optimizer.py: validate_initial_route` |
| 4 | Vienodi adresai apdorojami kaip esantys greta | `application/marsruto_servisas.py` |

---

## Pagrindimai

**Kodėl artimiausias kaimynas?** I etape įvardytas kaip sprendimas, o
4 skyriaus našumo kriterijus (500 adresų per 5 s) pasiekiamas – algoritmas
O(n²), t. y. apie 250 000 palyginimų, kas vykdoma per dešimtis milisekundžių.

**Kodėl grąžinamas pradinis maršrutas, kai rezultatas ne geresnis?**
Artimiausias kaimynas negarantuoja globalaus optimumo. Priimti prastesnį
arba tokio pat ilgio rezultatą reikštų prarasti informaciją, todėl
`select_route` grąžina pradinę seką ir `improved=False`:

* rezultatas **trumpesnis** → grąžinama heuristikos seka, `improved=True`;
* rezultatas **ilgesnis arba tokio pat ilgio** → grąžinama pradinė seka,
  `improved=False`.

**Kodėl vienodi adresai?** Du užsakymai tuo pačiu adresu – vienas aplankymas
sekoje, bet iškrovimas skaičiuojamas už kiekvieną užsakymą. Pavyzdžiui,
`A, B, B, C` → seka `S -> A -> B -> C -> S` su kelione 45 min ir
iškrovimu `5 + 10 + 5 = 20` min, iš viso **65 min**. Tai suderinta su vieno
aplankymo taisykle ir užrakinta testais
`test_duplicate_addresses_kept_adjacent_and_unloaded_per_order` bei
`test_duplicate_addresses_route_visits_address_once`.

**Kodėl atsisakyta Streamlit?** Reikalavimai leidžia komandinę eilutę, o
domeno logika nuo sąsajos atskirta, todėl grafinę sąsają galima pridėti III
etape nekeičiant branduolio.

**Kodėl ne AI?** I etape nurodyta, kad AI nėra sistemos funkcionalumo dalis,
todėl jokių išorinių paslaugų kviesti nereikia.

---

## Ką daryti toliau (III etapui)

Kokybės atributo (našumo) matavimas, prisijungimas ir rolės, klientui skirta
konfigūracija, konteinerizuotas paleidimas.
