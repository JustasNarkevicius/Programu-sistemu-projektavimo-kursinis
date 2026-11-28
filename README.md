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
Užsakymų:        3 (iškrovimas 5 min / užsakymas)
Pradinis:        S -> C -> A -> B -> S                 80 min
Optimizuotas:    S -> A -> B -> C -> S                 60 min
Sutaupyta:       20 min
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

Laukiama: `34 passed`.

Testai tikrina konkrečius rezultatus (tikslūs skaičiai ir sekos), o ne tik
tai, kad klaida neiškelta:

| Failas | Ką tikrina |
|---|---|
| `tests/test_optimizer.py` | įprastas atvejis (60 min), jau optimalus maršrutas, prastesnis kandidatas, lygaus ilgio atvejis, vienodi adresai |
| `tests/test_errors.py` | nežinomas adresas, tuščias adresas, tuščias sąrašas, neteisingas pradinis maršrutas, blogas CSV |
| `tests/test_marsruto_servisas.py` | 1–3 verslo taisyklės, pavyzdiniai duomenys 80 → 60 |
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
├── client_a/          # I etapo pavyzdys
│   ├── orders.csv
│   └── travel_times.csv
└── client_b/          # antras klientas su savo matrica
    ├── orders.csv
    └── travel_times.csv
```

### `orders.csv`

```csv
order_id,address,client_id
1,C,client_a
2,A,client_a
3,B,client_a
```

Įvedimo tvarka svarbi: ji sudaro **pradinį (neoptimizuotą) maršrutą**.
`client_a` atveju `S -> C -> A -> B -> S`.

### `travel_times.csv`

```csv
from,to,minutes
S,A,10
S,B,15
S,C,20
A,B,5
A,C,25
B,C,10
```

Matrica laikoma simetriška: `A -> B` ir `B -> A` kainuoja tiek pat, todėl CSV
pateikiama tik viena kryptis. Sandėlio raktas – `S`.

### `client_a` skaičiavimas

| Maršrutas | Skaičiavimas | Laikas |
|---|---|---|
| Pradinis | S→C (20) + 5 + C→A (25) + 5 + A→B (5) + 5 + B→S (15) | **80 min** |
| Optimizuotas | S→A (10) + 5 + A→B (5) + 5 + B→C (10) + 5 + C→S (20) | **60 min** |

---

## Demonstravimo žingsniai

**1. Įprastas scenarijus (80 → 60 min):**

```bash
uv run kursinis --client client_a --data data
```

**2. Klausimų atvejis – pradinis maršrutas jau optimalus:**

```bash
uv run kursinis --client client_a --data data --initial-route A,B,C
```

Rezultatas: `improved=False`, seka nepakeista, laikas 60 min. Sistema
nepatvirtina pagerinimo, kurio nėra.

**3. Klaidos atvejis – adresas, kurio nėra matricoje:**

```bash
uv run kursinis --client client_a --data data --initial-route A,B,D
```

Išėjimas (į `stderr`, išėjimo kodas `1`):

```
Klaida: Adresas 'B' nerastas kelionės laikų matricoje – maršrutas negeneruojamas.
```

Maršrutas negeneruojamas, o ne grąžinamas dalinis rezultatas.

Kitas klaidos atvejis – pradinis maršrutas su svetimu, bet matricoje esančiu
adresu:

```bash
uv run kursinis --client client_a --data data --initial-route A,C
```

```
Klaida: Neteisingas pradinis maršrutas: adresai neatitinka užsakymų (trūksta adresų: ['B']).
```

**4. Klientų duomenų atskyrimas:**

```bash
uv run kursinis --client client_b --data data
```

`client_b` turi savo 4 užsakymus ir savo matricą: pradinis
`S -> Kaunas -> Vilnius -> Klaipeda -> Siauliai -> S` (170 min) →
optimizuotas `S -> Vilnius -> Kaunas -> Siauliai -> Klaipeda -> S` (145 min).
Rezultatai nesikerta su `client_a`, o bandymas apdoroti svetimą užsakymą
metama `CrossClientAccessError` (žr. `tests/test_klientu_atskyrimas.py`).

**5. Testai:**

```bash
uv run pytest
```

---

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
