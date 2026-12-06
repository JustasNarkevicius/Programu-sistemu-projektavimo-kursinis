# Užsakymų pristatymų maršrutų optimizavimas

Kursinio darbo (Programų sistemų projektavimas) II etapo prototipas: sistema
iš nepriskirtų užsakymų ir kelionės laikų matricos sugeneruoja optimaliausią
pristatymo maršrutą, kuris prasideda ir pasibaigia sandėlyje. III etape tie
patys moduliai prieinami per daugiaklientį (multi-tenant) HTTP API su
prisijungimu, rolėmis ir SQLite duomenų baze.

Pagrindinis modulis – **maršruto generavimas** artimiausio kaimyno (nearest
neighbour) algoritmu su keliais atsitiktiniais paleidimais ir 2-opt
pagerinimu. Maršrutas generuojamas **iš naujo kiekvieną kartą**: pradinė
(palyginimo) seka imama atsitiktinai, o kandidatai renkami atsitiktinai
kokybės ribose, todėl pasikartoję paleidimai duoda skirtingus sprendinius.

Užsakymai taip pat gali būti generuojami atsitiktinai iš **didelės
bibliotekos** (`data/orders_library.csv`, 541 užsakymas 120 adresų).
Generavimą galima kviesti kiek nori kartų – tiek CLI (`--generate N`), tiek
Streamlit sąsajoje (mygtukas „Generuoti naujus užsakymus“) – ir **prieš**
maršruto optimizavimą. Taisyklę „kiekvienas generavimas duoda naują imtį“
užtikrina aplikacijos sluoksnis (`OrderGenerator.generate_new`), o ne sąsaja.

Maršrutą galima matyti ir atkarpa po atkarpos: `--steps` (CLI) ir stotelių
lentelė (sąsaja) rodo kelionę iki stotelės, iškrovimą joje ir kaupiamąjį
laiką, todėl matoma, iš ko susideda bendra trukmė.

**III etapas (serverinė dalis).** Tie patys domeno moduliai pasiekiami per
HTTP API (`src/kursinis/api/`): prisijungimas su prieigos žetonu, rolės
(`dispatcher` / `courier`), klientų izoliacija serveryje, kliento nustatymai
duomenų bazėje ir maršrutų istorija SQLite. Duomenys į bazę įkeliami iš tų
pačių `data/*.csv` failų, todėl CLI, Streamlit ir API rodo tuos pačius
skaičius – žr. [API](#api-iii-etapas).

**III etapo dokumentai:**

* [Našumo matavimo ataskaita](docs/nasumas.md) – sugeneruota komanda
  `uv run python tools/bench.py --api --save docs/nasumas.md`.
---

## Reikalavimai

| Įrankis | Versija |
|---|---|
| Python | 3.14 (žr. `.python-version`) |
| uv | 0.13.10 |
| pandas | ≥ 2.2 (įdiegiama automatiškai `uv sync` metu) |
| fastapi + uvicorn | ≥ 0.115 / ≥ 0.32 (API serveris) |
| pyjwt | ≥ 2.9 (prieigos žetonai) |
| httpx | ≥ 0.29 (dev grupė, API testams) |
| pytest | ≥ 8.3 (dev grupė, įdiegiama `uv sync` metu) |
| ruff | ≥ 0.14 (dev grupė, tik kodo patikrai) |

Išorinių paslaugų ar API raktų nereikia – sistema veikia visiškai vietoje ir
nesinaudoja AI. III etape duomenų bazė yra SQLite failas (`data/kursinis.db`),
todėl papildomo serverio diegti nereikia.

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

Sąsaja dirba **per API**, todėl pirmiausia paleiskite serverį:

```bash
uv run python tools/seed_db.py     # vieną kartą: duomenų bazė
uv run kursinis-api                # API: http://127.0.0.1:8000
```

Po to kitame terminale:

```bash
uv run streamlit run src/kursinis/web/app.py
# jei API ne localhost:8000:
KURSINIS_API_URL=http://127.0.0.1:8000 uv run streamlit run src/kursinis/web/app.py
```

Atidaroma `http://localhost:8501`. Prisijungiama API naudotoju (žr.
[Demonstraciniai naudotojai](#demonstraciniai-naudotojai)) – klientas ir rolė
ateina iš serverio, sąsajoje kliento pasirinkti nebegalima.

Eiga: **prisijungimas → užsakymai → pradinis maršrutas → generavimas →
galutinė seka**.

| Elementas | Veiksmas |
|---|---|
| **Prisijungimas** | el. paštas + slaptažodis; žetonas laikomas `st.session_state` |
| **Rolė** | abi rolės generuoja ir koreguoja maršrutus; `dispatcher` papildomai keičia kliento nustatymus ir užsakymų imtį |
| **Iškrovimo trukmė** | keičiama min / užsakymas ir išsaugoma serveryje (`PUT /clients/me`) |
| **Užsakymų skaičius generavimui** | kiek užsakymų imti iš bibliotekos (numatyta 12) |
| **Generuoti naujus užsakymus** | kiekvienas paspaudimas duoda **naują atsitiktinę imtį** iš bibliotekos |
| **Pavyzdiniai užsakymai (CSV)** | grąžina pradinius kliento užsakymus |
| **Pradinis maršrutas** | atsitiktinė tvarka, redaguojama lentelėje arba `Aukštyn` / `Žemyn` / `Atstatyti` |
| **Optimizuoti maršrutą** | generuoja maršrutą iš rodomų užsakymų ir pradinės sekos |
| **Generuoti iš naujo** | nauja atsitiktinė bazė ir **kitas** maršrutas (ne toks pat) |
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
įrašų): kiekvienas „Optimizuoti maršrutą“ ir „Generuoti iš naujo“
paspaudimas prideda po eilutę su sėkla, todėl ankstesnį sprendinį galima
atkartoti. Pakeitus klientą sąrašas išvalomas – jis niekada nemaišo klientų.

Generavimą galima kviesti kiek nori kartų: kiekvienas „Generuoti naujus
užsakymus“ paspaudimas pakeičia užsakymus, o ankstesnis maršrutas nebegalioja –
sąsaja prašo generuoti jį iš naujo. Pakeitus pradinę seką ar iškrovimo trukmę
po generavimo, rezultatas taip pat negrąžinamas tyliai: parodomas pranešimas
„generuokite maršrutą iš naujo“.

Klaidos atvejis demonstruojamas įvedus pradinėje sekoje adresą, kurio nėra
matricoje arba užsakymuose – sąsaja parodys raudoną `Klaida: ...` pranešimą ir
maršruto negeneruos.

Sąsaja turi `src/` `sys.path` atsarginį variantą, todėl veikia ir be
`uv sync` įdiegto paketo. Verslo logikos joje nėra: `web/app.py` tik rodo
duomenis, o visus skaičiavimus atlieka API (`web/api_client.py` –
plonas HTTP klientas). Todėl „Pradinis maršrutas“ ir „Skirtumas nuo
algoritmo“ gaunami kviečiant `POST /routes/evaluate`, o generavimas –
`POST /routes`.

**Kodėl evaluate?** Sąsajai reikia laiko *prieš* generuojant ir po rankinio
redagavimo, bet toks įvertinimas neturi tapti maršrutų istorijos įrašu. Todėl
`POST /routes/evaluate` tik apskaičiuoja trukmę ir suskaidymą, o įrašymas
vyksta tik `POST /routes` arba `PATCH /routes/{id}` (mygtukas „Išsaugoti
koregavimą serveryje“).

---

## API (III etapas)

Serverinė dalis yra FastAPI aplikacija (`src/kursinis/api/`). Ji atlieka tą
patį maršruto generavimą kaip CLI ir Streamlit, bet:

* reikalauja prisijungimo (JWT prieigos žetonas),
* klientą nustato **tik iš žetono** – naudotojas negali pasirinkti svetimo
  kliento,
* tikrina rolę kiekviename veiksme,
* laiko duomenis SQLite bazėje, o ne procese.

### Duomenų bazės paruošimas

```bash
uv run python tools/seed_db.py           # sukurti / papildyti data/kursinis.db
uv run python tools/seed_db.py --reset   # ištrinti ir įkelti iš naujo
uv run python tools/seed_db.py --check   # tik patikrinti (nieko nerašyti)
```

Bazę sudaro keturios lentelės: `clients` (įskaitant kliento nustatymus),
`users` (slaptažodžio maiša + rolė), `orders` (kliento užsakymai su įvedimo
tvarka) ir `routes` (sugeneruotų maršrutų istorija). Užsakymai įkeliami iš tų
pačių `data/client_*/orders.csv` failų, kelionės laikų matrica lieka bendru
`data/travel_times.csv` failu.

### Paleidimas

```bash
uv run kursinis-api
# arba
uv run uvicorn kursinis.api.app:app --port 8000
```

Atidaroma `http://127.0.0.1:8000`, sąveikus API aprašas –
`http://127.0.0.1:8000/docs`.

### Demonstraciniai naudotojai

| El. paštas | Klientas | Rolė |
|---|---|---|
| `dispatcher@client_a.lt` | `client_a` | `dispatcher` (generuoja ir redaguoja maršrutus, keičia kliento nustatymus, generuoja užsakymus) |
| `kurjeris@client_a.lt` | `client_a` | `courier` (pats generuoja ir koreguoja savo maršrutus; kliento nustatymų keisti negali) |
| `dispatcher@client_b.lt` | `client_b` | `dispatcher` |
| `kurjeris@client_b.lt` | `client_b` | `courier` |

Slaptažodis visiems – `slaptazodis123` (`KURSINIS_DEMO_PASSWORD`). Jis
maišomas `pbkdf2_sha256` su druska (`infrastructure/slaptazodziai.py`), todėl
bazėje slaptažodžio teksto nėra.

### Užklausų pavyzdžiai

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"dispatcher@client_a.lt","password":"slaptazodis123"}' \
  | sed 's/.*"access_token":"\([^"]*\)".*/\1/')

curl -s http://127.0.0.1:8000/orders -H "Authorization: Bearer $TOKEN"
curl -s -X POST http://127.0.0.1:8000/routes -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"seed":0}'
```

### Endpointai

| Metodas | Kelias | Rolė | Ką daro |
|---|---|---|---|
| `POST` | `/auth/login` | – | prisijungia, grąžina žetoną ir naudotojo klientą bei rolę |
| `GET` | `/auth/me` | bet kuri | kas aš pagal žetoną |
| `GET` | `/orders` | bet kuri | savo kliento užsakymai |
| `POST` | `/orders/generate` | `dispatcher` | nauja atsitiktinė imtis iš bibliotekos |
| `GET` | `/clients/me` | bet kuri | savo kliento nustatymai |
| `PUT` | `/clients/me` | `dispatcher` | iškrovimo trukmė, numatytas užsakymų skaičius |
| `POST` | `/routes` | `dispatcher`, `courier` | generuoja ir įrašo maršrutą |
| `GET` | `/routes` | bet kuri | paskutinių 20 maršrutų istorija |
| `GET` | `/routes/{id}` | bet kuri | vienas maršrutas su suskaidymu |
| `PATCH` | `/routes/{id}` | `dispatcher`, `courier` | rankinis maršruto koregavimas |
| `GET` | `/health` | – | ar serveris ir bazė pasiekiami |

`initial_sequence` ir `PATCH` `sequence` priima ir `A, B, C`, ir pilną
`S, A, B, C, S` formą (pastaroji yra tokia, kokią grąžina `GET /routes`),
todėl gautą maršrutą galima siųsti atgal nepakeistą.

### Kur tikrinamos teisės

| Patikra | Vieta |
|---|---|
| žetono galiojimas ir parašas | `api/deps.py: get_current_user` + `api/security.py` |
| `client_id` **tik** iš žetono | `api/deps.py: get_store` (iš užklausos kūno/kelio neimamas) |
| svetimo kliento duomenų atmetimas | `infrastructure/sqlite_repozitorija.py` – kiekviena SQL užklausa turi `client_id = ?` |
| rolė | `api/deps.py: require_role` (`dispatcher` / `courier`) |
| klaidų kodai | `api/errors.py` (`RouteNotFoundError` → 404, `CrossClientAccessError` / `PermissionDeniedError` → 403, `UnknownAddressError` → 400) |

Svetimo maršruto identifikatorius grąžina **404**, o ne 403: taip
nepasakoma, ar toks įrašas egzistuoja (`tests/test_api_izoliacija.py`).

### Kodėl užklausą gali aptarnauti kitas procesas

Serveryje nėra jokios sesijos atmintyje: žetonas pasirašytas
(`HS256`), o visi duomenys – užsakymai, nustatymai, maršrutai – yra SQLite
bazėje. Todėl žetonas, gautas vieno proceso, priimamas kito. Tai patikrinta
paleidus du procesus (`--port 8011` ir `--port 8012`): `GET /orders` antrame
procese su pirmame gautu žetonu grąžina `200` ir tuos pačius duomenis.

### Konfigūracija iš aplinkos

| Kintamasis | Numatytasis | Paskirtis |
|---|---|---|
| `KURSINIS_DB` | `data/kursinis.db` | SQLite failas |
| `KURSINIS_DATA` | `data` | CSV katalogas (matrica, biblioteka) |
| `KURSINIS_JWT_SECRET` | `dev-secret-…` | žetonų raktas; keisti produkcijoje |
| `KURSINIS_TOKEN_TTL` | `3600` | žetono galiojimas sekundėmis |
| `KURSINIS_DEMO_PASSWORD` | `slaptazodis123` | slaptažodis, įrašomas `seed_db.py` metu |
| `KURSINIS_HOST` / `KURSINIS_PORT` | `127.0.0.1` / `8000` | kur klausosi serveris |

Jei naudojamas numatytasis žetonų raktas, serveris paleidžiant įspėja
(`Naudojamas numatytasis JWT raktas`).

---

## Paleidimas konteineriuose (Docker)

Konteineriai naudoja tą patį image: `api` (uvicorn) ir `web` (streamlit), o
bazė sukuriama atskiru vienkartiniu `seed` konteineriu.

**Paruošimas (vieną kartą):**

```bash
cp .env.example .env      # ir pakeiskite KURSINIS_JWT_SECRET
```

**Paleidimas (viena komanda):**

```bash
docker compose up --build
```

| Paslauga | Adresas | Pastaba |
|---|---|---|
| `api` | http://localhost:8000 (dokumentacija `/docs`) | laukia, kol `seed` baigs darbą |
| `web` | http://localhost:8501 | dirba per `http://api:8000` |
| `seed` | – | vienkartinis, įkelia `data/*.csv` į SQLite tomą |

**Kaip konteineriai gauna konfigūraciją.** `docker-compose.yml` perduoda
kintamuosius per `environment`, o reikšmės imamos iš `.env` failo (Compose jį
skaito automatiškai). Kodas juos skaito `AppSettings.from_env()`
(`src/kursinis/api/settings.py`), todėl tas pats image veikia ir su kitais
duomenimis:

| Kintamasis | Kur naudojamas |
|---|---|
| `KURSINIS_JWT_SECRET` | API – žetonų pasirašymas (privalomas, `:?` sustabdys paleidimą be jo) |
| `KURSINIS_DEMO_PASSWORD` | `seed_db.py` – demo naudotojų slaptažodis |
| `KURSINIS_TOKEN_TTL` | API – žetono galiojimas |
| `KURSINIS_DB` | abu – SQLite failo kelias (`/db/kursinis.db`, tomas `kursinis-db`) |
| `KURSINIS_DATA` | abu – CSV katalogas (`/app/data`, įdėtas į image) |
| `KURSINIS_API_URL` | `web` – kur ieškoti API (`http://api:8000`) |
| `KURSINIS_API_PORT` / `KURSINIS_WEB_PORT` | portai, publikuojami į hostą |

**Duomenų bazė.** Ji laikoma tome `kursinis-db`, o ne image'e, todėl
konteinerį perkūrus duomenys lieka. Kad CSV failai nebūtų užgožti, tomas
montuojamas į `/db`, o ne į `/data`. Perkurti iš naujo:

```bash
docker compose run --rm seed python tools/seed_db.py --reset
docker compose down -v          # ištrina ir tomą
```

**Kodėl seed yra atskiras konteineris?** Kad `api` nepradėtų darbo su tuščia
baze: `depends_on: seed: condition: service_completed_successfully` užtikrina
tvarką, o `web` laukia `api` `healthcheck` (`/health`). `seed_db.py` yra
idempotentiškas, todėl `docker compose up` galima kartoti.

---

## Testai

```bash
uv run pytest                 # visi testai
uv run pytest -m "not slow"   # be našumo (laiko) testo
```

Laukiama: `87 passed`.

Kodo patikra (ne privaloma paleidimui):

```bash
uv run ruff check .
```

Našumo matavimas (pakartojama, rezultatas – [docs/nasumas.md](docs/nasumas.md)):

```bash
uv run python tools/bench.py --api --save docs/nasumas.md
```

Testai sąmoningai laikomi kiekvienai taisyklei po vieną (pirmi 39 – II etapo,
likusieji – III etapo API ir sąsaja): kiekviena jų tikrina
konkrečius rezultatus (tikslius skaičius ir sekas), o ne tik tai, kad klaida
neiškelta. Sąsajos smulkmenos, kurias dengia tie patys domeno testai, atskirai
netestuojamos.

| Failas | Testų | Ką tikrina |
|---|---|---|
| `tests/test_optimizer.py` | 7 | įprastas atvejis (60 min), jau optimalus maršrutas, lygaus ilgio atvejis, vienodi adresai (vienas aplankymas, du iškrovimai), maršruto suskaidymas su kaupiamuoju laiku, `select_best_route` su keliais kandidatais |
| `tests/test_errors.py` | 5 | nežinomas adresas, tuščias sąrašas, neteisingas pradinis maršrutas, blogas CSV, klaidos pranešime įvardytas tikrasis nežinomas adresas |
| `tests/test_verslo_taisykles.py` | 5 | 1–3 verslo taisyklės, I etapo pavyzdys 80 → 60, pavyzdiniai `client_a` duomenys |
| `tests/test_klientu_atskyrimas.py` | 8 | klientų duomenų atskyrimas, bendros matricos naudojimas, svetimo užsakymo atmetimas, kliento ID formos patikra (`--client ../..` atmetamas – 3 įvesties atvejai) |
| `tests/test_performance.py` | 1 | našumo kriterijus: 500 adresų < 5 s (žymimas `slow`) |
| `tests/test_atsitiktinis_generavimas.py` | 2 | ta pati sėkla atkartoja maršrutą, o rezultatas ne prastesnis už gryną artimiausią kaimyną |
| `tests/test_redagavimas.py` | 3 | maršruto redagavimas: `move_stop`, `manual_route` vertinimas ir prastesnio rankinio maršruto žymėjimas |
| `tests/test_uzsakymu_generavimas.py` | 5 | bibliotekos adresai matricoje, prašytas užsakymų skaičius, `generate_new` niekada nekartoja ankstesnės imties |
| `tests/test_web_sasaja.py` | 3 | Streamlit pagalbinės funkcijos: maršruto formatas, stotelių lentelė su suskaidymu, maršrutų peržiūros žurnalas |
| `tests/test_web_apptest.py` | 2 | sąsaja paleidžiama realiame Streamlit runtime (`AppTest`): be klaidų rodo prisijungimo formą, be prisijungimo duomenų nerodo |
| `tests/test_web_api_klientas.py` | 5 | HTTP klientas: visas sąsajos kelias (prisijungimas → užsakymai → generavimas → įvertinimas → koregavimas), 401/403/404 klaidų vertimas, nepasiekiamas serveris |
| `tests/test_api_konfiguracija.py` | 3 | `AppSettings.from_env()`: numatytosios reikšmės ir `KURSINIS_*` kintamieji (tai, ką perduoda `docker-compose.yml`), DB kelias atskirtas nuo CSV katalogo |
| `tests/test_api_ivertinimas.py` | 5 | `POST /routes/evaluate` grąžina laikus ir neįrašo istorijos, atmeta neteisingą seką, veikia `courier`; `POST /orders/sample` atkuria CSV imtį (403 be teisės) |
| `tests/test_api_prisijungimas.py` | 8 | žetonas ir naudotojo klientas/rolė, neteisingas slaptažodis (401), užklausa be žetono, svetimu raktu pasirašytas žetonas, `/auth/me`, `/health` |
| `tests/test_api_izoliacija.py` | 6 | A klientas negali perskaityti B maršruto (404), negali jo pakeisti, užsakymai ir istorija atskirti, `client_id` užklausos parametre ignoruojamas, nustatymai atskiri |
| `tests/test_api_roles.py` | 6 | `courier` generuoja ir koreguoja savo maršrutą (201/200), bet nekeičia kliento nustatymų ir negeneruoja užsakymų (403); `dispatcher` gali viską |
| `tests/test_api_kliento_nustatymai.py` | 4 | nustatymai išsisaugo, iškrovimo trukmė keičia **tik** to kliento rezultatą (+5 min × užsakymų skaičius), užsakymų skaičius imamas iš nustatymų, neigiama reikšmė atmetama (422) |
| `tests/test_api_marsrutai.py` | 9 | maršrutas prasideda ir baigiasi `S`, suskaidymas sutampa su bendra trukme, jau optimalus maršrutas nepagerinamas, rankinis redagavimas, istorija naujausia pirmiau, klaidų kodai (400/404) |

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
uv run python tools/data.py library           # sukurti iš naujo
uv run python tools/data.py library --check   # tik patikrinti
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
(`tools/data.py matrix`). `client_a` laikai sugeneruoti atsitiktinai,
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
uv run python tools/data.py expand            # papildyti matricą
uv run python tools/data.py expand --check    # tik patikrinti
```

Matricos patikra (pilnumas + kelio per sandėlį taisyklė + informacinis pilnos
trikampio nelygybės pažeidimų skaičius):

```bash
uv run python tools/data.py matrix --check
```

Abi komandos naudoja **tą pačią** patikrą: `--check` nieko nerašo, tik tikrina,
todėl tinka ir kaip duomenų vientisumo testas po bet kokio duomenų pakeitimo.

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

Tas pats per Streamlit (pirmiausia `uv run kursinis-api`):
`uv run streamlit run src/kursinis/web/app.py`, prisijungus
`dispatcher@client_a.lt` / `slaptazodis123`.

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
│   ├── uzsakymu_generatorius.py # atsitiktiniai užsakymai (generate, generate_new)
│   └── planavimo_servisas.py    # III etapo naudojimo atvejai (API fasadas):
│                                # nustatymai → servisas, maršruto įrašymas
├── infrastructure/
│   ├── csv_duomenys.py          # CSV nuskaitymas
│   ├── kliento_duomenys.py      # kliento kontekstas (multitenancy) + matrica
│   ├── uzsakymu_biblioteka.py   # bendra biblioteka ir atsitiktinė imtis
│   ├── duomenu_baze.py          # SQLite schema, priėjimas, užpildymas iš CSV
│   ├── sqlite_repozitorija.py   # SqliteClientStore / SqliteUserRepository
│   └── slaptazodziai.py         # pbkdf2_sha256 maiša ir patikra
├── api/               # III etapas: HTTP serveris
│   ├── app.py         # create_app(), /health, paleidimas
│   ├── deps.py        # žetonas → naudotojas → kliento saugykla → servisas
│   ├── security.py    # JWT kūrimas ir tikrinimas
│   ├── errors.py      # domeno klaidų → HTTP kodų atvaizdavimas
│   ├── schemas.py     # pydantic užklausų/atsakymų schemos
│   └── routers/       # auth, orders, routes, clients
├── cli/app.py         # argparse, išvestis (+ --steps suskaidymas)
├── web/app.py         # Streamlit sąsaja (per API, be verslo logikos)
├── web/api_client.py  # HTTP klientas sąsajai (ApiClient, ApiError)
└── __init__.py        # main() įėjimo taškas
tools/
├── data.py      # matricų sujungimas/išplėtimas ir užsakymų biblioteka
├── seed_db.py   # SQLite užpildymas iš data/ CSV (--reset, --check)
├── bench.py     # našumo matavimas (modulis + API latencija)
└── md_to_docx.py # architektūros dokumento .md -> .docx konversija pagal šabloną
docs/
├── architektura.md   # III etapo architektūros dokumentas (šaltinis)
├── architektura.docx # tas pats dokumentas Word formatu pagal šabloną
├── etapo3-santrauka.md # kas padaryta ir reikalavimų patikra
└── nasumas.md        # tools/bench.py išsaugota ataskaita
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
suskaičiuojamas per 1,40 s (mediana, 28 % kriterijaus;
`uv run python tools/bench.py` → [docs/nasumas.md](docs/nasumas.md)).
Automatinė apsauga – `tests/test_performance.py`.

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
eilutę), o verslo logikos jame nėra: `web/app.py` viską daro per API
(`web/api_client.py`), o skaičiuoja tas pats `RoutingService`, kurį kviečia ir
CLI. Jei `streamlit` nebūtų įdiegtas, CLI, API ir visi testai veikia be jo
(`test_web_sasaja.py` ir `test_web_apptest.py` naudoja `importorskip`).

**Kodėl ne AI?** I etape nurodyta, kad AI nėra sistemos funkcionalumo dalis,
todėl jokių išorinių paslaugų kviesti nereikia.

---

## III etapo būsena

Padaryta:

* API su prisijungimu (JWT), rolėmis ir klientų izoliacija,
* SQLite saugykla: klientai, naudotojai, užsakymai, maršrutų istorija,
* kliento konfigūracija (`unload_minutes`, `default_order_count`) bazėje,
* API, sąsaja ir paleidimas konteineriuose,
* 48 nauji API ir sąsajos testai (iš viso 87; II etapo 39 lieka žali),
* našumo matavimo ataskaita – `tools/bench.py` → [docs/nasumas.md](docs/nasumas.md),
* užpildytas architektūros dokumentas – [docs/architektura.md](docs/architektura.md).
