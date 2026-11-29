# II etapo (veikiantis prototipas) įgyvendinimo planas

Projektas: **Užsakymų pristatymų maršrutų optimizavimas**
Pagrindas: `1 etapas.docx` (projektavimo dokumentas) + `II-uzduoties-reikalavimai.pdf`
Stack'as: Python 3.14, `uv 0.13.10`, `pytest` + `ruff` (dev grupė), `pandas` + `streamlit` (papildoma sąsaja), stdlib `csv` / `argparse`

> **Būsena: planas įgyvendintas ir po peržiūros patobulintas.** Šis failas
> likęs kaip projektavimo istorija; žemiau esanti „0. Dabartinė būsena“
> atspindi pradinę padėtį *prieš* darbą. Faktinė būsena: 140 testų
> (`uv run pytest` → 140 passed), CLI + Streamlit sąsaja, maršruto
> suskaidymas (`--steps`, stotelių lentelė), maršrutų peržiūra sąsajoje,
> `--initial-order csv` lyginimo bazei atkartoti, `src/main.py` paliktas kaip
> alternatyvus įėjimas, pavyzdiniai duomenys 20 (client_a) ir 12 (client_b)
> užsakymų. Aktuali dokumentacija – `README.md`.

---

## 0. Pradinė būsena (2026-11-14, prieš darbą)

| Failas | Buvo | Dabar |
|---|---|---|
| `src/main.py` | PyCharm šablonas (`print_hi`) | alternatyvus įėjimas, deleguoja į `kursinis.main` |
| `src/kursinis/__init__.py` | `print("Hello from kursinis!")` | `main()` įėjimo taškas |
| `pyproject.toml` | `dependencies = []` | `pytest` (dev grupė) + `streamlit` |
| `README.md` | Tuščias (0 baitų) | pilna dokumentacija (reikalavimai, demo, pagrindimai) |
| Testai | Nėra | 140 testų `tests/` kataloge |
| `[tool.pytest]` / paieškos keliai | Nesukonfigūruota | `testpaths = ["tests"]`, `pythonpath = ["src"]` |

Išvada tuomet buvo: kurti nuo nulio — įgyvendinta.

---

## 1. Projekto struktūra (tikslas)

```
Kursinis/
├── README.md                          # paleidimas, testai, demo žingsniai
├── pyproject.toml                     # + pytest dev dependency
├── PLANAS.md
├── data/
│   ├── travel_times.csv               # VIENA bendra matrica (visi klientai)
│   ├── client_a/
│   │   └── orders.csv                 # užsakymai (order_id, address, client_id)
│   └── client_b/
│       └── orders.csv
├── src/kursinis/
│   ├── __init__.py                    # main() įėjimo taškas
│   ├── domain/                        # gryna logika, jokių I/O
│   │   ├── __init__.py
│   │   ├── models.py                  # Order, Stop, Route, DistanceMatrix, Warehouse
│   │   ├── errors.py                  # UnknownAddressError, MissingAddressError,
│   │   │                              # CrossClientAccessError, EmptyOrderListError
│   │   └── optimizer.py               # nearest_neighbor() + route_time()
│   ├── application/
│   │   ├── __init__.py
│   │   └── marsruto_servisas.py         # verslo taisyklės, validacija, orchestravimas
│   ├── infrastructure/
│   │   ├── __init__.py
│   │   ├── csv_duomenys.py          # CSV nuskaitymas
│   │   └── kliento_duomenys.py       # ClientScopedRepository (tenant izoliacija)
│   └── cli/
│       ├── __init__.py
│       └── app.py                     # argparse, išvestis lietuviškai
├── src/main.py                        # → deleguoja į kursinis.cli.app
└── tests/
    ├── conftest.py                    # bendri fixture'ai
    ├── test_optimizer.py              # įprastas + jau-optimalus + vienodi adresai
    ├── test_errors.py                 # klaidos atvejai
    ├── test_marsruto_servisas.py        # verslo taisyklės, laiko skaičiavimas
    └── test_klientu_atskyrimas.py       # multitenancy izoliacija
```

---

## 2. Domeno modeliai (`domain/models.py`)

```python
@dataclass(frozen=True)
class Stop:            # adresas + iškrovimo trukmė
    address: str

@dataclass(frozen=True)
class Order:
    order_id: str
    address: str
    client_id: str

@dataclass(frozen=True)
class Route:
    sequence: list[str]        # ["S", "A", "B", "C", "S"]
    total_minutes: int
    improved: bool             # ar pavyko pagerinti pradinį maršrutą

class DistanceMatrix:
    warehouse_key = "S"
    def minutes(self, a, b) -> int   # KeyError → UnknownAddressError
    def known_addresses(self) -> set[str]
```

**Sprendimai:**
- `frozen=True` — domenas nekintamas, testai paprastesni.
- Sandėlio raktas `"S"` — konstanta, ne magiškas stringas visame kode.
- Matrica — simetriška (`A→B == B→A`); jei CSV pateikia tik vieną kryptį, nuskaitymas užpildo abi.

---

## 3. Optimizavimo algoritmas (`domain/optimizer.py`)

**Artimiausio kaimyno (nearest neighbor) heuristika**, kaip įvardyta I etape:

```
route = ["S"], unvisited = visi adresai, current = "S"
while unvisited:
    next = tas, kuriam matrica[current][next] mažiausias
    (lygios vertės → surūšiuoti pagal adresą, kad rezultatas būtų deterministinis)
    route.append(next); current = next; unvisited.remove(next)
route.append("S")
```

**Laiko skaičiavimas** (`route_minutes(route, matrix, unload)`):
```
Σ kelionės laikas tarp gretimų taškų
+ unload × (aplankytų pristatymo taškų skaičius)     # S neskaičiuojamas
```
- Kiekvienas adresas aplankomas **vieną kartą** → iškrovimas pridedamas lygiai vieną kartą už adresą (suderinama su vieno aplankymo taisykle).
- Pradinis maršrutas imamas iš įvesties (`--initial-route`) arba iš duotųjų sekos; jo laikas skaičiuojamas ta pačia funkcija.

**Rezultato grąžinimo taisyklė (3 skyriaus reikalavimas):**

| Situacija | Grąžinama | `improved` |
|---|---|---|
| NN laikas **<** pradinis | NN seka | `True` |
| NN laikas **≥** pradinis (įsk. lygų) | **pradinė seka** | `False` |

Pagrindimas: NN negarantuoja globalaus optimumo, todėl prastesnio arba tokio pat rezultato priimti negalima — sistema grąžina pradinį maršrutą ir aiškiai nurodo, kad pagerinti nepavyko.

**Vienodi adresai:** vienas unikalus adresas = vienas stovas, bet iškrovimas skaičiuojamas **už kiekvieną užsakymą** tame adrese. Du užsakymai adresu `B` → `B` aplankomas kartą, iškrovimas `2 × 5 = 10 min`. Įvedimo tvarka užtikrina, kad jie lieka greta.

**Išankstiniai reikalavimai (validacija prieš algoritmą):**
- bent vienas užsakymas;
- kiekvienas užsakymas turi ne tuščią adresą → `MissingAddressError`;
- adresas egzistuoja matricoje → `UnknownAddressError`;
- pradinis maršrutas turi būti S…S permutacija tų pačių adresų.

---

## 4. Verslo taisyklės (`application/marsruto_servisas.py`)

`RoutingService.optimize(client_id, orders, matrix, initial_route)`:

| # | Taisyklė | Kur realizuota |
|---|---|---|
| 1 | Maršrutas prasideda ir baigiasi `S` | `optimizer.build_route` |
| 2 | Rezultatas ≤ pradinis (žr. lentelę aukščiau) | `RoutingService.optimize` |
| 3 | Kiekvienas adresas aplankomas vieną kartą | `unvisited` aibė + dublikatų skaičiavimas iškrovimui |
| 4 | Vienodi adresai greta | įvesties grupavimas pagal adresą |

`initial_route` jei nenurodytas — imama **užsakymų įvedimo tvarka** (`S → A → B → C → S` iš CSV), kad demo atitiktų I etapo 80 → 60 min pavyzdį.

---

## 5. Multitenancy / klientų izoliacija (`infrastructure/kliento_duomenys.py`)

```python
class ClientScopedRepository:
    def __init__(self, client_id: str, data_root: Path): ...
    def load_orders(self) -> list[Order]       # data/<client>/orders.csv
    def load_matrix(self) -> DistanceMatrix    # data/travel_times.csv (bendra)

    def _assert_owned(self, order)             # order.client_id != self.client_id → CrossClientAccessError
```

- Du pavyzdiniai klientai: `client_a`, `client_b` (planuota: skirtingos matricos). **Faktiškai matrica viena bendra** (žr. §15), todėl atskyrimą parodo ne skirtingos matricos, o skirtingi užsakymai ir `client_id` patikra.
- **Atskyrimą užtikrina logika, ne failo vieta:** kiekvienas `Order` turi `client_id`, repozitorija atmeta svetimus įrašus su `CrossClientAccessError`. Net jei `client_a` CSV byloje atsirastų `client_b` užsakymas, jis bus atmestas, o ne tyliai apdorotas.
- Paslėpimas UI nelaikomas apsauga — testuojama tiesiai per servisą.

**Testas `test_klientu_atskyrimas.py`:**
1. `client_a` kontekste kraunami tik `client_a` užsakymai;
2. bandymas optimizuoti `client_b` užsakymą su `client_a` repozitorija → `CrossClientAccessError`;
3. to paties adreso užsakymai skirtinguose klientuose neduoda kryžminio nutekėjimo (rezultatai lyginami).

---

## 6. Pavyzdiniai duomenys (`data/`)

**I etapo pavyzdinė matrica** (naudojama testų fixture `conftest.py`, o ne
CSV failo):
```csv
from,to,minutes
S,A,10
S,B,15
S,C,20
A,B,5
A,C,25
B,C,10
```
(simetrinė — užpildoma automatiškai; `S`↔`S`, taškas su savimi = 0)

**`data/client_a/orders.csv`** (pavyzdys; realiai 20 eilučių)
```csv
order_id,address,client_id
1,A,client_a
2,B,client_a
3,C,client_a
```

**`data/client_b/orders.csv`** — 12 Lietuvos miestų užsakymai (realios
koordinatės). Kelionės laikų matrica **viena bendra** `data/travel_times.csv`
abiem klientams (planuota buvo po vieną kiekvienam — žr. §15).

**`client_a` išvestis su pavyzdiniais duomenimis:** 20 užsakymų, pradinis **679 min** → optimizuotas **446 min**. I etapo pavyzdys (matrica A/B/C) 80 → 60 min tikrinamas `test_verslo_taisykles.py` su fixture duomenimis.

---

## 7. CLI (`cli/app.py`)

```
uv run kursinis --client client_a --data data --initial-route C,A,B
```

Išvestis (realus formatas; su pavyzdiniais duomenimis – 679 → 446 min):
```
Klientas:        client_a
Užsakymų:        20 (iškrovimas 5 min / užsakymas)
Pradinis:        S -> ... -> S                                      679 min
Optimizuotas:    S -> ... -> S                                      446 min
Sutaupyta:       233 min
```
Klaidos → `stderr`, išėjimo kodas `1`, lietuviškas pranešimas (realus formatas: `Klaida: Adresas 'D' nerastas kelionės laikų matricoje – maršrutas negeneruojamas.`).
`--json` (pasirinktinai) rezultatui mašiniškai skaityti. `--compact` neįgyvendintas – jo vaidmenį atlieka `--json`.

---

## 8. Testai — 4 privalomi + papildomi

| Failas | Atvejis | Tikrinamas rezultatas |
|---|---|---|
| `test_optimizer.py::test_regular_case` | Įprastas (A,B,C matrica) | `["S","A","B","C","S"]`, **tiksliai 60**, `improved is True` |
| `test_optimizer.py::test_initial_already_optimal` | Pradinis jau optimalus | ta pati seka, tas pats laikas, `improved is False` |
| `test_optimizer.py::test_worse_or_equal_returns_initial` | NN ≥ pradinis | grąžinama pradinė seka, ne NN |
| `test_optimizer.py::test_duplicate_addresses_adjacent` | Du užsakymai adresu `B` | `B` greta, **5 kelionė + 10 iškrovimo** taisyklė patikrinta skaičiumi |
| `test_errors.py::test_unknown_address_raises` | Adresas `D` be matricos | `UnknownAddressError`, maršrutas negeneruojamas |
| `test_errors.py::test_missing_address_raises` | Tuščias adresas | `MissingAddressError` |
| `test_errors.py::test_empty_order_list_raises` | 0 užsakymų | `EmptyOrderListError` |
| `test_marsruto_servisas.py::test_time_includes_unload` | 3 stovai | 60 = 45 kelionės + 15 iškrovimo |
| `test_klientu_atskyrimas.py::test_orders_scoped` | `client_a` kontekstas | tik `client_a` užsakymai |
| `test_klientu_atskyrimas.py::test_cross_client_access_denied` | `client_b` užsakymas `client_a` kontekste | `CrossClientAccessError` |
| `test_klientu_atskyrimas.py::test_no_data_leak_between_clients` | Abi matricos | rezultatai skiriasi, jokio bendro talpyklos |

Planuota 11 testų (reikalaujama mažiausiai 4), visi tikrina konkrečius
skaičius, ne tik „neiškelta klaida“.

**Faktiškai įgyvendinta 112 testų** (`uv run pytest` → 112 passed). Planuoti
pavadinimai buvo sutrumpinti ir dalis išskaidyta, o papildomai atsirado
`test_web_sasaja.py` (4 testai Streamlit pagalbinėms funkcijoms),
`test_performance.py` (500 adresų < 5 s) ir klaidos pranešimo testas
(`test_nezinomo_adreso_klaida_ivardija_butent_ta_adresa`). Failas
`test_marsruto_servisas.py` pervadintas į `test_verslo_taisykles.py`.

Visi testų pavadinimai – lietuviški ir aprašo tikrinamą elgesį, pvz.
`test_optimizer.py::test_regular_case` tapo
`test_iprastas_atvejis_duoda_60_min_marstruta_s_a_b_c`,
`test_optimizer.py::test_duplicate_addresses_adjacent` –
`test_vienodi_adresai_vienas_aplankymas_du_iskrovimai`, o
`test_klientu_atskyrimas.py::test_cross_client_access_denied` –
`test_servisas_atmeta_kito_kliento_uzsakyma`.

---

## 9. `pyproject.toml` pakeitimai

```toml
dependencies = ["streamlit>=1.67.0"]

[dependency-groups]
dev = ["pytest>=8.3"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

`streamlit` atsirado vėliau, pridėjus papildomą grafinę sąsają (žr. §14).
Komanda: `uv sync` → `uv run pytest`.

---

## 10. README.md turinys

1. Aprašymas (vienas sakinys + pagrindinė funkcija)
2. Reikalavimai: Python **3.14**, `uv 0.13.10` (arba 3.11+, jei `uv` nepageidaujamas)
3. Įdiegimas: `uv sync`
4. Paleidimas viena komanda: `uv run kursinis --client client_a --data data`
5. Testai: `uv run pytest`
6. Pavyzdiniai duomenys (CSV formatas + `client_a` 679 → 446 min, I etapo 80 → 60 min pavyzdys)
7. Demonstravimo žingsniai: normalus atvejis → klaidos atvejis (`--initial-route` su nežinomu adresu) → klientų atskyrimas (tas pats paleidimas su `client_b`) → testų paleidimas
8. Sprendimų pagrindimas: NN heuristika, kodėl grąžinamas pradinis maršrutas, kodėl CSV matrica (I etapo sprendimas), technologijų pasirinkimo pagrindimas (Python 3.14, stdlib, pytest, uv, Streamlit)
9. API raktų nereikia (AI sistemos funkcionalumo dalis — ne)

---

## 11. Darbų eiliškumas

| # | Žingsnis | Rezultatas |
|---|---|---|
| 1 | `pyproject.toml` + `uv sync` (pytest) | testai paleidžiami |
| 2 | `domain/models.py`, `domain/errors.py` | modeliai |
| 3 | `domain/optimizer.py` (NN + laikas) | branduolys |
| 4 | `application/marsruto_servisas.py` | taisyklės |
| 5 | `infrastructure/*` | CSV + kliento kontekstas |
| 6 | `data/client_a`, `data/client_b` | pavyzdiniai duomenys |
| 7 | `cli/app.py` + `src/main.py` | CLI |
| 8 | `tests/*` (11 testų) | žalias `pytest` — realiai 140 testų |
| 9 | `README.md` | dokumentacija |
| 10 | Rankinis patikrinimas: 80 → 60, klaida, `client_a` vs `client_b` | demo veikia |
| 11 | `git commit` + `git push` į GitHub | commit'inti 5 commitai; **`git push` neatliktas** – remote nesukonfigūruotas |

---

## 12. Rizikos

| Rizika | Sprendimas |
|---|---|
| Terminas buvo **2026-11-16**, o `Notes` yra **2026-10-19 patikslinimas** — ar vertinimas nepavėluotas | Pasitikrinti Moodle/GitHub būseną prieš atsiskaitymą. **Faktas 2026-11-28: terminas praėjęs 12 d.** → pagal vertinimą -1…-2 balai |
| 500 adresų per 5 s (4 skyriaus našumo kriterijus) | NN yra O(n²) — 500 adresų ≈ 250k palyginimų, tikrai < 1 s; galima pridėti `performance` testą kaip bonusą |
| Nesimetrinės matricos CSV | Nuskaitymas užpildo abi kryptis; privaloma dokumentuoti README |
| Artimiausias kaimynas gali duoti prastesnį rezultatą | **Sprendimo taisyklė**: grąžinamas pradinis maršrutas + `improved=False` (jau apibrėžta 3 skyriuje) |
| Vienodas adresas, bet skirtingas iškrovimo laikas | Taisyklė fiksuota: `unload × užsakymų skaičius`; testas tai užrakina |

---

## 13. Vertinimo kriterijų atitikimas

| Kriterijus | Balai | Failai |
|---|---|---|
| Pagrindinė funkcija | 1,50 | `domain/optimizer.py`, `application/marsruto_servisas.py`, `domain/errors.py` |
| Kodo struktūra | 1,00 | `domain/` `application/` `infrastructure/` `cli/` `web/` |
| Automatiniai testai | 0,50 | `tests/` (140 testų) |
| Klientų atskyrimas | 0,50 | `infrastructure/kliento_duomenys.py`, `tests/test_klientu_atskyrimas.py` |
| Paleidimas ir README | 0,50 | `README.md`, `pyproject.toml` |
| **Iš viso** | **4,00** | |

---

## 14. Papildymai po plano (2026-11-18 … 2026-11-28)

| Pakeitimas | Priežastis |
|---|---|
| `web/app.py` (Streamlit sąsaja) | Reikalavimai leidžia CLI, bet vizuali sąsaja palengvina demonstravimą; logika nepakartota – kviečiamas tas pats `RoutingService` |
| Pavyzdiniai duomenys padidinti: `client_a` 20, `client_b` 12 | 3 adresų pavyzdys per mažas rodyti realų optimizavimo efektą (679 → 446, 2172 → 1012 min) |
| `test_performance.py` | 4 skyriaus našumo kriterijus (500 adresų < 5 s) dabar užrakintas testu, ne tik skaičiavimu |
| Failų pavadinimai lietuviški (`marsruto_servisas.py`, `kliento_duomenys.py`, `csv_duomenys.py`) | Skaitymas atitinka darbo kalbą ir domeno terminus |
| `DistanceMatrix.minutes` klaidos pranešimo pataisa | Anksčiau, kai matricoje nebuvo nė vienos krypties, klaida įvardydavo *šaltinį* (dažnai teisingą adresą). Dabar įvardijamas tikrai nežinomas taškas; užrakinta `test_errors.py::test_nezinomo_adreso_klaida_ivardija_butent_ta_adresa` |

---

## 15. Viena bendra kelionės laikų matrica (2026-11-28)

**Pakeitimas:** matrica perkelta iš `data/<client>/travel_times.csv` į vieną
`data/travel_times.csv`, bendrą visiems klientams. Užsakymai lieka klientų
kataloguose (`data/<client>/orders.csv`).

| Kas | Anksčiau | Dabar |
|---|---|---|
| Matrica | dvi atskiros (210 ir 78 eilučių) | viena bendra: 32 adresai, 528 poros |
| Kodo vieta | `data/<client>/travel_times.csv` | `data/travel_times.csv` |
| `ClientScopedRepository.load_matrix()` | skaitė kliento katalogą | skaito bendrą failą (`self.matrix_path`) |
| Atskyrimo įrodymas | „skirtingos matricos“ + `client_id` | `client_id` patikra (`_assert_owned`), matrica bendra |
| Testai | 6 izoliacijos testai | 8 (pridėti bendros matricos testai) |

**Duomenų sudarymas** (`tools/build_shared_matrix.py`): sujungiamos abiejų
klientų matricos; poros tarp skirtingų tinklų (Vilniaus gatvė ↔ kitas miestas)
užpildomos keliu per sandėlį `t(A,B) = t(A,S) + t(S,B)` – 240 tokių porų.
Klientų vidiniai laikai nekeisti, todėl rezultatai išlieka 679 → 446 ir
2172 → 1012 min.

**Kodėl taip:** kelionės laikas yra fizinė kelių tinklo savybė, ne kliento
duomenys, todėl laikyti po kopiją kiekvienam klientui nėra prasmės. Svarbu,
kad atskyrimas ir toliau remiasi logika, o ne duomenų slėpimu: matricoje yra
ir kito kliento adresų, bet svetimas užsakymas vis tiek atmetamas
(`test_servisas_atmeta_kito_kliento_uzsakyma`).

---

## 16. Atsitiktinis generavimas ir didelė užsakymų biblioteka (2026-11-28)

**Užduotis:** užsakymai `client_a` ir `client_b` turi būti generuojami iš
naujo kiekvieną kartą iš didelės naujos užsakymų bibliotekos, o generavimą
turi būti galima kviesti kiek nori kartų web sąsajoje **prieš** maršruto
optimizavimą.

| Kas | Anksčiau | Dabar |
|---|---|---|
| Užsakymai | fiksuoti `data/<client>/orders.csv` | tie patys + `data/orders_library.csv` (541 užsakymas, 120 adresų) |
| Generavimas | nebuvo | `OrderGenerator` (imtis be pakartojimų, klientas priskiriamas generuojant) |
| Web | vienas mygtukas „Optimizuoti maršrutą“ | „🎲 Generuoti naujus užsakymus“ (kiek nori kartų) → pradinės sekos redagavimas → „Optimizuoti maršrutą“ / „🎲 Generuoti iš naujo“ → galutinės sekos redagavimas |
| CLI | `--client`, `--initial-route` | + `--generate N`, `--seed`, `--final-route` |
| Matrica | 32 adresai, 528 poros | 120 adresų, 7 260 porų (`tools/expand_matrix.py`) |
| Maršrutas | vienas deterministinis NN | NN + keli randomizuoti paleidimai + 2-opt, bazė atsitiktinė |
| Testai | 37 | 114 |

**Sprendimai:**

* Biblioteka klientų nepažįsta (tik `order_id,address`) – klientas
  priskiriamas generuojant, todėl ta pati biblioteka tinka abiem klientams,
  o atskyrimą ir toliau užtikrina `client_id` patikra paslaugoje.
* Imtis imama **be pakartojimų** ir kiekvieną kartą nauja, todėl generavimas
  gali būti kviečiamas kiek nori kartų; `seed` leidžia jį atkartoti.
* Maršrute kiekvienas adresas aplankomas vieną kartą, todėl pradinė seka
  sudaroma iš **unikalių** adresų, o iškrovimas skaičiuojamas už kiekvieną
  tame adrese esantį užsakymą (4 taisyklė lieka galioti).
* 2 taisyklė (rezultatas ne ilgesnis už pradinį) nepakeista: jei geriausias
  atsitiktinis kandidatas ne geresnis, grąžinama pradinė seka.
* `avoid_sequence` reikalingas tik sąsajos mygtukui „Generuoti iš naujo“ –
  jis prašo kito maršruto nei paskutinis.
* Matrica išplėsta, bet esamų porų laikai nekeisti, todėl ankstesni
  pavyzdiniai rezultatai išlieka palyginami (679 min → 381 min su 2-opt).
* Sąsajos ląstelių redagavimas įsimenamas `st.session_state`, o ne tik
  `st.data_editor` viduje; „Skirtumas nuo algoritmo“ lyginamas su algoritmu,
  todėl iš karto po generavimo jis pagrįstai rodo `+0 min` – tai paaiškinama
  tekstu, o ne paliekama kaip „neveikianti“ metrika.
* `test_verslo_taisykles.py::test_pirmo_etapo_pavyzdys_sutrumpina_80_iki_60_min` dabar
  pradinę seką nurodo aiškiai: be jos bazė atsitiktinė (žr.
  `test_atsitiktinis_generavimas.py`), todėl 80 min nebūtų garantuota.
