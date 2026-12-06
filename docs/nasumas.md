# Našumo matavimo ataskaita

Sugeneruota `tools/bench.py` – skaičiai atkuriami ta pačia komanda.

## Aplinka

| Kas | Reikšmė |
|---|---|
| Operacinė sistema | Windows-11-10.0.26300-SP0 |
| Python | 3.14.0 |
| Procesoriaus branduoliai | 16 |
| Maršruto sėkla | `2026` (matrica – `2026`) |
| Paleidimų skaičius | 3 kiekvienam dydžiui |

## Pagrindinis modulis: `RoutingService.optimize`

| Adresų | Paleidimai | min (s) | mediana (s) | max (s) | Kiek nuo 5 s kriterijaus |
|---|---|---|---|---|---|
| 50 | 3 | 0.026 | 0.027 | 0.028 | 1 % |
| 100 | 3 | 0.070 | 0.073 | 0.074 | 1 % |
| 250 | 3 | 0.332 | 0.345 | 0.392 | 7 % |
| 500 | 3 | 1.496 | 1.565 | 1.574 | 31 % |

## API: `POST /routes` (`TestClient`, tikri `client_a` užsakymai)

| Užsakymų | Paleidimai | min (ms) | mediana (ms) | max (ms) |
|---|---|---|---|---|
| 20 | 3 | 48.5 | 49.2 | 71.5 |

## Išvada

Didžiausias matuotas dydis – 500 adresų – suskaičiuojamas per 1.57 s (mediana), t. y. 31 % 5 s kriterijaus. Kriterijus įgyvendintas su atsarga, todėl artimiausio kaimyno algoritmas su keliais atsitiktiniais paleidimais ir 2-opt pagerinimu išlieka tinkamas ir 500 adresų imčiai.
