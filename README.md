# Užsakymų pristatymų maršrutų optimizavimas

Kursinio darbo (Programų sistemų projektavimas) II etapo prototipas: sistema
iš nepriskirtų užsakymų ir kelionės laikų matricos sugeneruoja optimaliausią
pristatymo maršrutą, kuris prasideda ir pasibaigia sandėlyje.

Pagrindinis modulis – **maršruto generavimas** artimiausio kaimyno (nearest
neighbour) algoritmu su keliais atsitiktiniais paleidimais ir 2-opt
pagerinimu. Maršrutas generuojamas **iš naujo kiekvieną kartą**: pradinė
(palyginimo) seka imama atsitiktinai, o kandidatai renkami atsitiktinai
kokybės ribose, todėl pasikartoję paleidimai duoda skirtingus sprendinius.

Užsakymai taip pat gali būti generuojami atsitiktinai iš **didelės
bibliotekos** (`data/orders_library.csv`, 541 užsakymas 120 adresų).
Generavimą galima kviesti kiek nori kartų – tiek CLI (`--generate N`), tiek
Streamlit sąsajoje (mygtukas „🎲 Generuoti naujus užsakymus“) – ir **prieš**
maršruto optimizavimą. Taisyklę „kiekvienas generavimas duoda naują imtį“
užtikrina aplikacijos sluoksnis (`OrderGenerator.generate_new`), o ne sąsaja.

Maršrutą galima matyti ir atkarpa po atkarpos: `--steps` (CLI) ir stotelių
lentelė (sąsaja) rodo kelionę iki stotelės, iškrovimą joje ir kaupiamąjį
laiką, todėl matoma, iš ko susideda bendra trukmė.

---

## Reikalavimai

| Įrankis | Versija |
|---|---|
| Python | 3.14 (žr. `.python-version`) |
| uv | 0.13.10 |
| pandas | ≥ 2.2 (įdiegiama automatiškai `uv sync` metu) |
| pytest | ≥ 8.3 (dev grupė, įdiegiama `uv sync` metu) |
| ruff | ≥ 0.14 (dev grupė, tik kodo patikrai) |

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
uv run kursinis --client client_a --data data --seed 0
```

Laukiama išvestis (be `--seed` skaičiai kas kartą kiti – generavimas
atsitiktinis):

```
Klientas:        client_a
Užsakymų:        20 (iškrovimas 5 min / užsakymas)
Pradinis:        S -> Stikliu g. 6 -> ... -> S                         681 min
Optimizuotas:    S -> Basanaviciaus g. 30 -> ... -> S                  381 min
Sutaupyta:       300 min
```

Atsitiktiniai užsakymai iš bibliotekos (generuoti galima kiek nori kartų):

```bash
uv run kursinis --client client_a --data data --generate 12 --seed 4
```

### Parametrai

| Parametras | Reikšmė | Numatytasis |
|---|---|---|
| `--client` | kliento identifikatorius (privalomas; leidžiamos raidės, skaitmenys, `_`, `-`) | – |
| `--data` | katalogas su matrica, biblioteka ir klientų užsakymais | `data` |
| `--unload` | iškrovimo trukmė vienam užsakymui, min | `5` |
| `--initial-route` | pradinė seka, pvz. `C,A,B` | – |
| `--initial-order` | kaip sudaryti pradinę seką, kai `--initial-route` nenurodytas: `random` arba `csv` (užsakymų įvedimo tvarka) | `random` |
| `--final-route` | rankiniu būdu suredaguotas galutinis maršrutas | algoritmo rezultatas |
| `--generate N` | generuoti N atsitiktinių užsakymų iš bibliotekos | naudojamas `orders.csv` |
| `--seed` | atsitiktinumo sėkla (atkartoja generavimą) | nėra – kas kartą nauja |
| `--json` | rezultatas JSON formatu (įskaitant `steps` suskaidymą) | išjungta |
| `--steps` | papildomai atspausdinti maršruto suskaidymą (kelionė + iškrovimas) | išjungta |

`--initial-order csv` skirtas lyginimo bazinei linijai atkartoti: tada
pradinė seka yra tokia, kaip užsakymai įrašyti `orders.csv`, todėl rezultatai
sutampa su žemiau pateikta lentele. Be jo (numatytasis `random`) pradinė seka
kas kartą atsitiktinė.

### Maršruto suskaidymas

```bash
uv run kursinis --client client_a --data data --seed 0 --initial-order csv --steps
```

```
Sutaupyta:       298 min

Nr.  Stotelė                           Kelionė  Iškrovimas  Iš viso
  1  Basanaviciaus g. 30 (1 užs.)            8           5       13
  2  Vokieciu g. 22 (1 užs.)                 3           5       21
...
 21  SANDĖLIS                               10           0      381
```

Paskutinė eilutė visada sutampa su bendra maršruto trukme
(`tests/test_optimizer.py::test_suskaidymas_rodo_kiekvienos_atkarpos_laika`).
Vienodo adreso atveju matosi vienas aplankymas ir keli iškrovimai, pvz.
`A, B, B, C` → `S -> A -> B -> C -> S`, iškrovimas B stotelėje 10 min, iš
viso 65 min.

---

## Grafinė sąsaja (Streamlit)

```bash
uv run streamlit run src/kursinis/web/app.py
```

Atidaroma `http://localhost:8501`. Sąsajoje:

Eiga: **užsakymai → pradinis maršrutas → generavimas → galutinė seka**.

| Elementas | Veiksmas |
|---|---|
| Šoninis meniu → **Klientas** | pasirenkamas `client_a` arba `client_b` |
| **Iškrovimo trukmė** | keičiama min / užsakymas (numatyta 5) |
| **Užsakymų skaičius generavimui** | kiek užsakymų imti iš bibliotekos (numatyta 12) |
| **🎲 Generuoti naujus užsakymus** | kiekvienas paspaudimas duoda **naują atsitiktinę imtį** iš bibliotekos |
| **Pavyzdiniai užsakymai (CSV)** | grąžina pradinius kliento užsakymus |
| **Pradinis maršrutas** | atsitiktinė tvarka, redaguojama lentelėje arba `Aukštyn` / `Žemyn` / `Atstatyti` |
| **Optimizuoti maršrutą** | generuoja maršrutą iš rodomų užsakymų ir pradinės sekos |
| **🎲 Generuoti iš naujo** | nauja atsitiktinė bazė ir **kitas** maršrutas (ne toks pat) |
| **Galutinis maršrutas** | redaguojamas po generavimo; rodoma `Galutinis maršrutas`, `Skirtumas nuo algoritmo` ir įspėjimas, jei seka ilgesnė už pradinę |
| **Stotelės** | lentelė su kelione iki stotelės, iškrovimu (už kiekvieną to adreso užsakymą) ir kaupiamuoju laiku |
| **Maršrutų peržiūra** | paskutiniai 20 generavimų: sėkla, pradinis ir optimizuotas laikas, sutaupyta – naujausias viršuje |

**Ką reiškia „Skirtumas nuo algoritmo“.** Lyginama **su algoritmo maršrutu**
(ne su pradine seka), todėl iškart po generavimo jis visada `+0 min` – galutinė
seka dar niekaip nepakeista. Tai ne klaida: pakeitus eilutes lentelėje ar
paspaudus `Aukštyn` / `Žemyn` skirtumas perskaičiuojamas iš karto (pvz.
`+17 min`), o šalia atsiranda paaiškinimas („pailgino“ / „sutrumpino“).
Lentelės redagavimas įsimenamas `st.session_state`, todėl jo nenumes joks
kitas perpiešimas; pradinės sekos redagavimas keičia `Pradinis maršrutas` ir
reikalauja maršrutą generuoti iš naujo.

**Maršrutų peržiūra** rodo paskutinius generavimus (`st.session_state`, 20
įrašų): kiekvienas „Optimizuoti maršrutą“ ir „🎲 Generuoti iš naujo“
paspaudimas prideda po eilutę su sėkla, todėl ankstesnį sprendinį galima
atkartoti. Pakeitus klientą sąrašas išvalomas – jis niekada nemaišo klientų.

Generavimą galima kviesti kiek nori kartų: kiekvienas „🎲 Generuoti naujus
užsakymus“ paspaudimas pakeičia užsakymus, o ankstesnis maršrutas nebegalioja –
sąsaja prašo generuoti jį iš naujo. Pakeitus pradinę seką ar iškrovimo trukmę
po generavimo, rezultatas taip pat negrąžinamas tyliai: parodomas pranešimas
„generuokite maršrutą iš naujo“.

Klaidos atvejis demonstruojamas įvedus pradinėje sekoje adresą, kurio nėra
matricoje arba užsakymuose – sąsaja parodys raudoną `Klaida: ...` pranešimą ir
maršruto negeneruos.

Sąsaja turi `src/` `sys.path` atsarginį variantą, todėl veikia ir be
`uv sync` įdiegto paketo. Verslo logikos joje nėra – ji kviečia
`RoutingService` ir `ClientScopedRepository`, kaip ir CLI.

---

## Testai

```bash
uv run pytest                 # visi testai
uv run pytest -m "not slow"   # be našumo (laiko) testo
```

Laukiama: `140 passed`.

Kodo patikra (ne privaloma paleidimui):

```bash
uv run ruff check .
```

Testai tikrina konkrečius rezultatus (tikslūs skaičiai ir sekos), o ne tik
tai, kad klaida neiškelta:

| Failas | Testų | Ką tikrina |
|---|---|---|
| `tests/test_optimizer.py` | 14 | įprastas atvejis (60 min), jau optimalus maršrutas, prastesnis kandidatas, lygaus ilgio atvejis, vienodi adresai, maršruto suskaidymas (kelionė + iškrovimas + kaupiamasis laikas), `select_best_route` su keliais kandidatais ir `avoid_sequence` |
| `tests/test_errors.py` | 9 | nežinomas adresas, tuščias adresas, tuščias sąrašas, neteisingas pradinis maršrutas, blogas CSV, klaidos pranešime įvardytas tikrasis nežinomas adresas |
| `tests/test_verslo_taisykles.py` | 7 | 1–3 verslo taisyklės, I etapo pavyzdys 80 → 60, pavyzdinių duomenų dydžiai |
| `tests/test_klientu_atskyrimas.py` | 14 | klientų duomenų atskyrimas, bendros matricos naudojimas, kliento ID formos patikra (`--client ../..` atmetamas) |
| `tests/test_performance.py` | 1 | našumo kriterijus: 500 adresų < 5 s (žymimas `slow`) |
| `tests/test_atsitiktinis_generavimas.py` | 13 | generavimas iš naujo: ta pati sėkla atkartoja maršrutą, skirtingos – skirtingus, kiekvienas rezultatas laikosi taisyklių |
| `tests/test_redagavimas.py` | 25 | maršruto redagavimas prieš ir po generavimo (`move_stop`, `manual_route`, CLI `--initial-route` / `--initial-order` / `--final-route` / `--steps` / `--json`) |
| `tests/test_uzsakymu_generavimas.py` | 27 | didelė užsakymų biblioteka, `generate_new` (imtis niekada nesikartoja), sėklos atkartojamumas, generavimas sąsajoje prieš optimizavimą |
| `tests/test_web_sasaja.py` | 8 | Streamlit pagalbinės funkcijos: formato, stotelių lentelė su suskaidymu, maršrutų peržiūros sąrašas, klientų sąrašas |
| `tests/test_web_redagavimas.py` | 22 | Streamlit sąsaja per `AppTest`: atsitiktinis generavimas, „Generuoti iš naujo“, redagavimas prieš ir po generavimo, maršrutų peržiūra, stotelių lentelė |

**Klientų izoliacijos testas** (`test_servisas_atmeta_kito_kliento_uzsakyma`)
parodo, kad `client_b` užsakymo optimizuoti `client_a` kontekste neįmanoma –
metama `CrossClientAccessError`. Atskyrimą užtikrina logika, o ne sąsajos
paslėpimas.

Kadangi kelionės laikų matrica yra bendra, atskyrimas remiasi ne duomenų
slėpimu, o užsakymų priklausomybe klientui. Abi kryptys patikrinamos tame pačiame izoliacijos faile:
`test_keliones_laiku_matrica_yra_bendra_abiem_klientams` parodo, kad abi
repozitorijos naudoja tą patį matricų failą ir mato tuos pačius adresus, o
`test_servisas_atmeta_kito_kliento_uzsakyma` – kad net tada, kai svetimo
kliento adresas matricoje yra, svetimas užsakymas atmetamas
(`CrossClientAccessError`).

Atskyrimas tikrinamas ir skaitymo, ir keitimo požiūriu: repozitorija
`load_orders()` atmeta bet kurį įrašą, kurio `client_id` nesutampa su
kontekstu (`_assert_owned`), o prototipas apskritai neturi rašymo operacijų –
duomenys tik skaitomi. Todėl „pakeisti kito kliento duomenis“ čia neįmanoma
ne tik dėl patikros, bet ir todėl, kad keitimo kelio kode nėra; jei III etape
atsiras rašymas, jis turi eiti per tą pačią repozitoriją, kad `_assert_owned`
galiotų ir įrašymui.

Atskyrimo negalima apeiti ir per įvestį: kliento identifikatorius tampa
katalogo vardu, todėl `ClientScopedRepository` tikrina jo formą
(`CLIENT_ID_PATTERN` – raidės, skaitmenys, `_`, `-`). Be šios patikros
`--client ../..` išeitų už duomenų katalogo ribų
(`tests/test_klientu_atskyrimas.py::test_netinkamas_kliento_id_atmetamas`).

---

## Pavyzdiniai duomenys

```
data/
├── travel_times.csv    # VIENA bendra matrica: 120 adresų, 7 260 porų
├── orders_library.csv  # VIENA bendra užsakymų biblioteka: 541 užsakymas
├── client_a/
│   └── orders.csv      # 20 pavyzdinių Vilniaus miesto adresų
└── client_b/
    └── orders.csv      # 12 pavyzdinių Lietuvos miestų
```

Kelionės laikų matrica yra **viena ir bendra abiem klientams** – tai fizinė
kelių tinklo savybė, o ne kliento duomenys. Klientui priklauso tik užsakymai:
juos suriša `client_id` stulpelis, o repozitorija (`ClientScopedRepository`)
krauna tik savo kliento `orders.csv` ir atmeta svetimus įrašus. Matricoje
esančių kito kliento adresų matomumas atskyrimo nelaužo – žr.
`test_servisas_atmeta_kito_kliento_uzsakyma`.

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

### `orders_library.csv`

```csv
order_id,address
B-0001,Aguonu g. 5
B-0002,Aguonu g. 5
B-0003,Aguonu g. 5
...
B-0541,Zveryno g. 3
```

Biblioteka yra **bendras neužpildytų užsakymų sąrašas**: joje yra tik
užsakymo numeris ir adresas, kliento stulpelio nėra. Klientas priskiriamas
generavimo metu (`OrderGenerator`), todėl ta pati biblioteka tinka ir
`client_a`, ir `client_b`, o atskyrimas lieka užtikrintas logika: sugeneruotas
užsakymas gauna prašyto kliento `client_id` ir svetimame kontekste atmetamas
(`CrossClientAccessError`).

Kiekvienas generavimas ima **naują atsitiktinę imtį be pakartojimų**, todėl
generavimą galima kviesti kiek nori kartų. Vienam adresui bibliotekoje tenka
2–6 užsakymai – tai leidžia patikrinti ir vienodų adresų taisyklę (vienas
aplankymas, iškrovimas už kiekvieną užsakymą). Biblioteką galima perstatyti:

```bash
uv run python tools/build_orders_library.py            # sukurti iš naujo
uv run python tools/build_orders_library.py --check    # tik patikrinti
```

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
yra visos 120 adresų poros (7 260), įskaitant poras tarp skirtingų klientų
tinklų.

**Kaip generuoti duomenys.** Matrica sudaryta sujungus abiejų klientų laikus
(`tools/build_shared_matrix.py`). `client_a` laikai sugeneruoti atsitiktinai,
laikantis **kelio per sandėlį** taisyklės (`t(A, B) <= t(A, S) + t(S, B)`).
`client_b` laikai apskaičiuoti pagal realias miestų koordinates
(Haversine × 1,25 kelio vingiavimui, 70 km/h). Poros, kurių nebuvo nė viename
kliento faile (t. y. Vilniaus gatvė ↔ kitas miestas), užpildytos keliu per
sandėlį: `t(A, B) = t(A, S) + t(S, B)` – 240 tokių porų. Tokia reikšmė
tenkina kelio per sandėlį taisyklę, o klientų vidiniai laikai nekeisti –
todėl rezultatai išlieka tokie patys kaip anksčiau.

Matrica išplėsta iki 120 adresų (88 nauji: 60 Vilniaus gatvių ir 28 Lietuvos
miestai), kad užsakymų biblioteka galėtų būti didelė ir įvairi. Esamų porų
laikai nekeisti – pavyzdinių klientų rezultatai išlieka tie patys. Naujiems
adresams laikai parenkami atsitiktinai, bet apribojami kelio per sandėlį
taisykle, todėl matrica lieka pilna ir nuosekli:

```bash
uv run python tools/expand_matrix.py            # papildyti matricą
uv run python tools/expand_matrix.py --check    # tik patikrinti
```

Matricos patikra (pilnumas + kelio per sandėlį taisyklė + informacinis pilnos
trikampio nelygybės pažeidimų skaičius):

```bash
uv run python tools/build_shared_matrix.py --check
```

Pilna trikampio nelygybė (`t(A, C) <= t(A, B) + t(B, C)`) pavyzdiniuose
duomenyse negarantuojama – artimiausio kaimyno algoritmui ji nereikalinga,
todėl įrankis ją tik suskaičiuoja ir parodo.

### Rezultatai su pavyzdiniais duomenimis

Lentelėje pateikta pradinė seka = užsakymų įvedimo tvarka, t. y. su
`--initial-order csv` (kad būtų galima palyginti su I etapu ir atkartoti
skaičius):

```bash
uv run kursinis --client client_a --data data --initial-order csv --seed 0
uv run kursinis --client client_b --data data --initial-order csv --seed 0
```

Naudojamas artimiausias kaimynas su 2-opt ir atsitiktiniais paleidimais, todėl
optimizuotas rezultatas priklauso nuo sėklos.

| Klientas | Užsakymų | Pradinis | NN vienu paleidimu | Su 2-opt (sėklos 0–4) | Sutaupyta |
|---|---|---|---|---|---|
| `client_a` | 20 | 679 min | 446 min | 381–385 min | **≈ 295 min** |
| `client_b` | 12 | 2172 min | 1012 min | 925 min | **1247 min** |

Be `--initial-order csv` pradinė seka imama atsitiktinai, todėl pradinio
maršruto laikas kas kartą kitas (pvz. `client_b` – apie 1791 min), o
optimizuotas lieka 925 min.

---

## Demonstravimo žingsniai

**1. Įprastas scenarijus – 20 užsakymų, 679 → 381 min:**

```bash
uv run kursinis --client client_a --data data --initial-order csv --seed 0
```

```
Klientas:        client_a
Užsakymų:        20 (iškrovimas 5 min / užsakymas)
Pradinis:        S -> Seimyniskiu g. 3 -> Pylimo g. 18 -> ... -> S   679 min
Optimizuotas:    S -> Basanaviciaus g. 30 -> Vokieciu g. 22 -> ... -> S  381 min
Sutaupyta:       298 min
```

Kad dokumentacija liktų įskaitoma, maršruto eilutės čia sutrumpintos `...`.
CLI realiai atspausdina visą seką vienoje eilutėje, o lietuviški simboliai
(ą, č, ę, ė, į, š, ų, ū, ž) išvedami UTF-8 koduote.

Tas pats per Streamlit: `uv run streamlit run src/kursinis/web/app.py`.

**1a. Atsitiktiniai užsakymai iš bibliotekos (generavimas prieš
optimizavimą, galima kviesti kiek nori kartų):**

```bash
uv run kursinis --client client_a --data data --generate 12 --seed 4
```

Be `--seed` kiekvienas paleidimas duoda **kitus** užsakymus ir kitą maršrutą.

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

Pranešimas įvardija būtent tą tašką, kurio matricoje nėra (`test_errors.py::test_nezinomo_adreso_klaida_ivardija_butent_ta_adresa`).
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
uv run kursinis --client client_b --data data --initial-order csv --seed 0
```

`client_b` turi savo 12 miestų užsakymų (2172 min → 925 min su 2-opt), nors
kelionės laikų matrica yra ta pati bendra. Rezultatai nesikerta su `client_a`, o
bandymas apdoroti svetimą užsakymą meta `CrossClientAccessError` (žr.
`tests/test_klientu_atskyrimas.py`). Bandymas nurodyti svetimą kelią
(`--client ../data`) atmetamas dar prieš nuskaitant duomenis.

**6. Testai:**

```bash
uv run pytest
```

## Kodo struktūra

```
src/kursinis/
├── domain/            # gryna logika, jokio I/O
│   ├── models.py      # Order, LibraryOrder, Route, RouteStep, DistanceMatrix
│   ├── errors.py      # verslo klaidų hierarchija
│   └── optimizer.py   # NN, randomizuotas NN, 2-opt, select_best_route,
│                      # route_minutes / route_breakdown, move_stop
├── application/
│   ├── marsruto_servisas.py     # taisyklės, generavimas, rankinis redagavimas
│   └── uzsakymu_generatorius.py # atsitiktiniai užsakymai (generate, generate_new)
├── infrastructure/
│   ├── csv_duomenys.py          # CSV nuskaitymas
│   ├── kliento_duomenys.py      # kliento kontekstas (multitenancy) + matrica
│   └── uzsakymu_biblioteka.py   # bendra biblioteka ir atsitiktinė imtis
├── cli/app.py         # argparse, išvestis (+ --steps suskaidymas)
├── web/app.py         # Streamlit sąsaja (+ stotelių lentelė, maršrutų peržiūra)
└── __init__.py        # main() įėjimo taškas
tools/
├── build_shared_matrix.py       # matricų sujungimas į data/travel_times.csv
├── expand_matrix.py             # matricos išplėtimas iki 120 adresų
└── build_orders_library.py      # didelės užsakymų bibliotekos sudarymas
```

Sąsaja (`cli/`, `web/`) nežino apie algoritmą, algoritmas (`domain/`) nežino
apie failus, o duomenų sluoksnis (`infrastructure/`) neturi verslo taisyklių.
Verslo taisyklės realizuotos vienoje vietoje: 2-oji taisyklė – tik
`domain/optimizer.py: select_best_route` (`RoutingService.select` jai
deleguoja), iškrovimo ir kelionės suma – tik `route_breakdown`, o „naujų
užsakymų“ garantija – tik `OrderGenerator.generate_new`, todėl sąsajose
nelieka verslo logikos.

### Verslo taisyklės ir kur jos realizuotos

| # | Taisyklė | Vieta |
|---|---|---|
| 1 | Maršrutas prasideda ir baigiasi sandėlyje `S` | `domain/optimizer.py` |
| 2 | Rezultatas ne ilgesnis už pradinį maršrutą | `domain/optimizer.py: select_best_route` |
| 3 | Kiekvienas adresas aplankomas vieną kartą | `domain/optimizer.py: validate_initial_route` |
| 4 | Vienodi adresai apdorojami kaip esantys greta, iškrovimas – už kiekvieną užsakymą | `domain/optimizer.py: route_breakdown` + `application/marsruto_servisas.py` |
| 5 | Generuojami tik bibliotekos adresai, priskirti prašytam klientui; kiekviena imtis nauja | `application/uzsakymu_generatorius.py: generate_new` |
| 6 | Rankinis redagavimas prastesnio rezultato neatmeta, bet įspėja | `application/marsruto_servisas.py: manual_route` |
| 7 | Svetimo kliento duomenys nepasiekiami, kliento ID negali išeiti iš `data/` | `infrastructure/kliento_duomenys.py` + `application/marsruto_servisas.py` |

---

## Pagrindimai

**Kodėl artimiausias kaimynas?** I etape įvardytas kaip sprendimas, o
4 skyriaus našumo kriterijus (500 adresų per 5 s) pasiekiamas net su
papildomais atsitiktiniais paleidimais ir 2-opt: 500 adresų maršrutas
suskaičiuojamas per ≈ 1,6 s (`tests/test_performance.py`).

**Kodėl generavimas atsitiktinis?** Reikalaujama, kad maršrutas ir užsakymai
būtų generuojami iš naujo, o ne visada tie patys. Todėl:

* pradinė (palyginimo) seka imama atsitiktinai (`random_initial_route`), o ne
  užsakymų įvedimo tvarka;
* kandidatai – deterministinis NN ir keli randomizuoto NN + 2-opt variantai;
* priimamas pigiausias kandidatas, bet ne ilgesnis už pradinę seką (2 taisyklė
  lieka galioti);
* `avoid_sequence` leidžia sąsajos mygtukui „Generuoti iš naujo“ prašyti kito
  maršruto, o `seed` – atkartoti rezultatą demonstracijai ir testams;
* užsakymai imami iš bendros bibliotekos atsitiktine imtimi be pakartojimų,
  todėl generavimą galima kviesti kiek nori kartų.

**Kodėl grąžinamas pradinis maršrutas, kai rezultatas ne geresnis?**
Artimiausias kaimynas negarantuoja globalaus optimumo. Priimti prastesnį
arba tokio pat ilgio rezultatą reikštų prarasti informaciją, todėl
`select_best_route` grąžina pradinę seką ir `improved=False`:

* rezultatas **trumpesnis** → grąžinama heuristikos seka, `improved=True`;
* rezultatas **ilgesnis arba tokio pat ilgio** → grąžinama pradinė seka,
  `improved=False`.

Sprendimas priimamas **vienoje vietoje** (`domain/optimizer.py:
select_best_route`), nes tiek automatinis generavimas su keliais kandidatais,
tiek pavienis palyginimas (`select_route`) naudoja tą patį kodą – taip
neatsiranda dviejų skirtingai realizuotų tos pačios taisyklės versijų.

**Kodėl vienodi adresai?** Du užsakymai tuo pačiu adresu – vienas aplankymas
sekoje, bet iškrovimas skaičiuojamas už kiekvieną užsakymą. Pavyzdžiui,
`A, B, B, C` → seka `S -> A -> B -> C -> S` su kelione 45 min ir
iškrovimu `5 + 10 + 5 = 20` min, iš viso **65 min**. Tą patį skaičių rodo ir
`route_breakdown` (`--steps` / stotelių lentelė): 15 → 30 → 45 → 65 min. Tai
suderinta su vieno aplankymo taisykle ir užrakinta testais
`test_vienodi_adresai_vienas_aplankymas_du_iskrovimai` bei
`test_suskaidymas_vienodam_adresui_skiria_du_iskrovimus`.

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
| pandas | Streamlit lentelės ir redagavimas be rankinio HTML | grynas HTML būtų daug kodo dėl redagavimo |
| ruff | vienas įrankis vietoj flake8 + isort | atskiri įrankiai = daugiau konfigūracijos |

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
