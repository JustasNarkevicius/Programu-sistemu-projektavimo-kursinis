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

Laukiama: `37 passed`.

Testai tikrina konkrečius rezultatus (tikslūs skaičiai ir sekos), o ne tik
tai, kad klaida neiškelta:

| Failas | Ką tikrina |
|---|---|
| `tests/test_optimizer.py` | įprastas atvejis (60 min), jau optimalus maršrutas, prastesnis kandidatas, lygaus ilgio atvejis, vienodi adresai |
| `tests/test_errors.py` | nežinomas adresas, tuščias adresas, tuščias sąrašas, neteisingas pradinis maršrutas, blogas CSV, klaidos pranešime įvardytas tikrasis nežinomas adresas |
| `tests/test_verslo_taisykles.py` | 1–3 verslo taisyklės, I etapo pavyzdys 80 → 60, pavyzdinių duomenų dydžiai |
| `tests/test_klientu_atskyrimas.py` | klientų duomenų atskyrimas (8 testai), bendros matricos naudojimas |
| `tests/test_performance.py` | našumo kriterijus: 500 adresų < 5 s |
| `tests/test_web_sasaja.py` | Streamlit sąsajos pagalbinės funkcijos (4 testai) |

**Klientų izoliacijos testas** (`test_cross_client_order_is_rejected_by_service`)
parodo, kad `client_b` užsakymo optimizuoti `client_a` kontekste neįmanoma –
metama `CrossClientAccessError`. Atskyrimą užtikrina logika, o ne sąsajos
paslėpimas.

Kadangi kelionės laikų matrica yra bendra, atskyrimas remiasi ne duomenų
slėpimu, o užsakymų priklausomybe klientui. Tai patikrinama dviem kryptimis:
`test_matrix_is_shared_between_clients` parodo, kad abi repozitorijos naudoja
tą patį matricų failą ir mato tuos pačius adresus, o
`test_shared_matrix_does_not_bypass_client_scope` – kad net tada, kai svetimo
kliento adresas matricoje yra, svetimas užsakymas atmetamas
(`CrossClientAccessError`).

Atskyrimas tikrinamas ir skaitymo, ir keitimo požiūriu: repozitorija
`load_orders()` atmeta bet kurį įrašą, kurio `client_id` nesutampa su
kontekstu (`_assert_owned`), o prototipas apskritai neturi rašymo operacijų –
duomenys tik skaitomi. Todėl „pakeisti kito kliento duomenis“ čia neįmanoma
ne tik dėl patikros, bet ir todėl, kad keitimo kelio kode nėra; jei III etape
atsiras rašymas, jis turi eiti per tą pačią repozitoriją, kad `_assert_owned`
galiotų ir įrašymui.

---

## Pavyzdiniai duomenys

```
data/
├── travel_times.csv   # VIENA bendra matrica: 32 adresai, 528 poros
├── client_a/
│   └── orders.csv     # 20 Vilniaus miesto adresų
└── client_b/
    └── orders.csv     # 12 Lietuvos miestų
```

Kelionės laikų matrica yra **viena ir bendra abiem klientams** – tai fizinė
kelių tinklo savybė, o ne kliento duomenys. Klientui priklauso tik užsakymai:
juos suriša `client_id` stulpelis, o repozitorija (`ClientScopedRepository`)
krauna tik savo kliento `orders.csv` ir atmeta svetimus įrašus. Matricoje
esančių kito kliento adresų matomumas atskyrimo nelaužo – žr.
`test_shared_matrix_does_not_bypass_client_scope`.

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
optimizavimas turi ką pagerinti. Adresų rinkiniai tarp klientų nesikerta:
`client_a` naudoja Vilniaus gatves, `client_b` – kitus Lietuvos miestus.

### `travel_times.csv`

```csv
from,to,minutes
S,Gedimino pr. 1,26
S,Konstitucijos pr. 5,15
S,Klaipeda,288
Gedimino pr. 1,Konstitucijos pr. 5,7
...
Gedimino pr. 1,Pilies g. 12,6
```

Matrica laikoma simetriška: `A -> B` ir `B -> A` kainuoja tiek pat, todėl CSV
pateikiama tik viena kryptis. Sandėlio raktas – `S`. Failas yra pilnas: jame
yra visos 32 adresų poros, įskaitant poras tarp skirtingų klientų tinklų.

**Kaip generuoti duomenys.** Matrica sudaryta sujungus abiejų klientų laikus
(`tools/build_shared_matrix.py`). `client_a` laikai sugeneruoti atsitiktinai,
laikantis **kelio per sandėlį** taisyklės (`t(A, B) <= t(A, S) + t(S, B)`).
`client_b` laikai apskaičiuoti pagal realias miestų koordinates
(Haversine × 1,25 kelio vingiavimui, 70 km/h). Poros, kurių nebuvo nė viename
kliento faile (t. y. Vilniaus gatvė ↔ kitas miestas), užpildytos keliu per
sandėlį: `t(A, B) = t(A, S) + t(S, B)` – 240 tokių porų. Tokia reikšmė
tenkina kelio per sandėlį taisyklę, o klientų vidiniai laikai nekeisti –
todėl rezultatai išlieka tokie patys kaip anksčiau.

Matricos patikra (pilnumas + kelio per sandėlį taisyklė + informacinis pilnos
trikampio nelygybės pažeidimų skaičius):

```bash
uv run python tools/build_shared_matrix.py --check
```

Pilna trikampio nelygybė (`t(A, C) <= t(A, B) + t(B, C)`) pavyzdiniuose
duomenyse negarantuojama – artimiausio kaimyno algoritmui ji nereikalinga,
todėl įrankis ją tik suskaičiuoja ir parodo.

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

Kad dokumentacija liktų įskaitoma, maršruto eilutės čia sutrumpintos `...`.
CLI realiai atspausdina visą seką vienoje eilutėje, o lietuviški simboliai
(ą, č, ę, ė, į, š, ų, ū, ž) išvedami UTF-8 koduote.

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
Klaida: Adresas 'Nera tokio' nerastas kelionės laikų matricoje – maršrutas negeneruojamas.
```

Pranešimas įvardija būtent tą tašką, kurio matricoje nėra (`test_errors.py::test_unknown_address_error_names_the_missing_address`).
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

`client_b` turi savo 12 miestų užsakymų (2172 min → 1012 min), nors kelionės
laikų matrica yra ta pati bendra. Rezultatai nesikerta su `client_a`, o
bandymas apdoroti svetimą užsakymą meta `CrossClientAccessError` (žr.
`tests/test_klientu_atskyrimas.py`).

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
│   └── kliento_duomenys.py     # kliento kontekstas (multitenancy) + bendra matrica
├── cli/app.py         # argparse, išvestis
├── web/app.py         # Streamlit sąsaja
└── __init__.py        # main() įėjimo taškas
tools/
└── build_shared_matrix.py      # abiejų klientų matricų sujungimas į data/travel_times.csv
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

**Kodėl tokios technologijos?** Pagrindas – I etape pasirinktas Python 3.14
ir CSV formato matrica. Python pasirinktas dėl to, kad visas branduolys
(artimiausias kaimynas, laiko skaičiavimas, validacija) telpa į ~150 eilučių
grynos logikos be jokių priklausomybių, o `from __future__ import
annotations`, `dataclass(frozen=True)` ir `dict`/`set` leidžia domeną
aprašyti nekintamai ir be papildomų bibliotekų. Pagrindiniam moduliui
pakanka stdlib (`csv`, `argparse`, `pathlib`), todėl nėra ką diegti ir nėra
ko „sulaužyti“ atsiskaitymo metu.

| Įrankis | Kodėl | Alternatyva atmesta, nes |
|---|---|---|
| Python 3.14 | greitas prototipas, tipų anotacijos, stdlib CSV | — |
| stdlib `csv` + `argparse` | matrica ir komandinė eilutė be priklausomybių | pandas perteklinis 210 eilučių matricai |
| `pytest` | fixtures, `pytest.raises`, aiškios klaidos | `unittest` daugiau boilerplate |
| `uv` | `uv.lock` užtikrina pakartojamą aplinką | pip/venv rankinis valdymas |
| Streamlit | greita vizuali sąsaja demonstravimui | React/Flask reikalautų atskiro frontendo |

Streamlit pridėtas tik kaip papildoma sąsaja (reikalavimai leidžia komandinę
eilutę), o verslo logikos jame nėra: `web/app.py` kviečia tą patį
`RoutingService` ir `ClientScopedRepository` kaip ir CLI. Jei `streamlit`
nebūtų įdiegtas, CLI ir visi testai veikia be jo (`test_web_sasaja.py`
naudoja `importorskip`).

**Kodėl ne AI?** I etape nurodyta, kad AI nėra sistemos funkcionalumo dalis,
todėl jokių išorinių paslaugų kviesti nereikia.

---

## Ką daryti toliau (III etapui)

Kokybės atributo (našumo) matavimas, prisijungimas ir rolės, klientui skirta
konfigūracija, konteinerizuotas paleidimas.
