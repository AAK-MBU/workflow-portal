# Procesoverblik 2.0: frontend og BFF

SvelteKit-frontend (adapter-node) og FastAPI-BFF for Procesoverblik 2.0, første del. API'et er
Process_Dashboard_API's `/api/v2` (separat installation). Aftalen mellem BFF og API står i
[`docs/contract-api-v2.md`](docs/contract-api-v2.md).

```
browser ──https──> edge (pov2.conf)
                     ├─ /bff/*, /login, /callback, /logout ─> pov2-bff:8000      (FastAPI)
                     └─ /*                                  ─> pov2-frontend:3000 (SvelteKit)
pov2-frontend ──(SSR-load, cookie videresendt)──> pov2-bff:8000/bff/...
pov2-bff ──X-API-Key + X-User-Assertion (ES256, pr. kald)──> pov2-api:8000/api/v2/   (kun internt)
pov2-bff ──psycopg──> pov2-postgres (grupper, oversigter, app_user)
```

## Identitet og roller

- Login med OIDC (`oidc-auth`). Az-identen læses fra claimet `samaccountname` (små bogstaver) og
  gemmes i den signerede sessionscookie. Mangler claimet, afvises login (403).
- Én gang pr. login kalder BFF'en `POST /api/v2/me/login`, så API'et slår brugerens
  SBSYS-sikkerhedsgrupper op igen. Fejler kaldet, gennemføres login alligevel (API'et giver så
  kun adgang via az-identet). Et login udløber hver nat kl. `SESSION_DAILY_EXPIRY` (dansk tid);
  næste kald giver 401, og brugeren logger ind igen.
- Hvert API-kald har `X-API-Key` (BFF'ens nøgle med rollen `bff`, fra `BFF_API_KEY_FILE`) og
  `X-User-Assertion`: en JWT signeret med ES256 (`iss=pov-bff`, `aud=pov-api-v2`, `sub`=az-ident,
  `exp` ≤ 60 s, `jti`). Ingen headere fra browseren sendes videre.
- API'et afgør, hvilke runs og sager brugeren ser. BFF'en håndhæver rollerne:

| Handling | Rolle |
|---|---|
| Genstart, knapper i step-popup og views, start af workflow | `ROLE_PROCESS_STEP_RUNNER` (VIEWER giver den via rollehierarkiet) |
| Filtrering og søgning ud over `default_query` (K1.18) | `ROLE_OVERVIEW_SEARCHER`. Uden rollen ignorerer BFF'en filtre og `q` |
| Admin (`/bff/admin/`) | `ROLE_ADMIN` |

## BFF-ruter

| Rute | API-kald |
|---|---|
| `GET /bff/me`, `/bff/groups`, `/bff/group/{g}` | ingen |
| `GET /bff/group/{g}/overview/{o}` (side-config som props) | ingen |
| `POST …/data` (tilstand som JSON-body, også søgning) | én workflowtype: `GET /api/v2/runs/`, flere: `GET /api/v2/runs/overview` |
| `POST …/counts` | `POST /api/v2/runs/counts` (Alle, hvert hurtigfilter og `current`) |
| `POST …/facets` (`{field, state}`) | `GET /api/v2/runs/facets` (uden feltets eget valg) |
| `GET …/data/{run}/raw-data/{field}` | `GET /api/v2/runs/{run}` med `x-action: get-raw-value-<felt>`. Kun `is_copyable`-kolonner (403) og runs i oversigtens workflowtyper (404) |
| `POST …/runs/{step_run}/rerun` | `POST /api/v2/step-runs/{id}/rerun` |
| `POST …/actions` (`{ref, formData}`) | `POST /api/v2/actions/execute` |
| `GET /bff/cases/{system}/{case_ref}` | `PUT /api/v2/cases/{system}/{case_ref}`, derefter `GET /api/v2/runs/?case_system=&case_id=&size=100` (runs med steps, grupperet pr. workflowtype) |
| `GET /bff/cases/{system}/{case_id}/workflows/{workflow}/start-form` | `GET /api/v2/cases/{system}/{case_id}/workflows/{workflow}/start-form` |
| `GET /bff/cases/{system}/{case_id}/documents` (dokumentvælgeren i startformularen) | `GET /api/v2/cases/{system}/{case_id}/documents` |
| `POST /bff/cases/{system}/{case_id}/workflows` (`{workflow, formData?}`; 422 med `extraErrors` ved ugyldig startformular) | `POST /api/v2/cases/{system}/{case_id}/runs` |
| `POST /bff/cases/{system}/{case_id}/actions` (`{ref, formData}`) | `POST /api/v2/actions/execute` |
| `POST /bff/cases/{system}/{case_id}/runs/{step_run}/rerun` | `POST /api/v2/step-runs/{id}/rerun` |
| `GET /bff/runs/{run}` (ét forløb til forløbsvisningen) | `GET /api/v2/runs/{run}` |
| `POST /bff/runs/{run}/actions` (`{ref, formData}`) | `POST /api/v2/actions/execute` |
| `POST /bff/runs/{run}/steps/{step_run}/rerun` | `POST /api/v2/step-runs/{id}/rerun` |
| `GET`/`POST /bff/me/cases` (søgning kun i POST-body) | `GET /api/v2/cases`, `GET /api/v2/me/access` og `GET /api/v2/runs/{id}` for tildelte runs |

Alle URL'er, BFF'en returnerer, er relative. Fejl fra API'et giver 502 med
`{"error": "upstream", "upstream_status": …}`. Undtagelser: 404 fra API'et giver 404
(`not_found`), 400 giver 400 (`bad_request`), og 409 giver 409 (`conflict` med API'ets
`detail`), så frontend kan vise "ikke fundet", K1.16 og API'ets besked, når en handling ikke
længere kan udføres.

## Indstillinger (YAML pr. oversigt)

Valideres med strikse pydantic-modeller i `bff/app/options.py`, når en oversigt gemmes i admin
(fejlen vises ved feltet) og når seedet indlæses. Nøgler: `processes` (id eller `name`, slås op
via facets), `metadata_columns` (`label`, `data`, `mask`, `is_copyable`, `is_sortable`,
`is_filterable`), `data` (`title`, `page_size`, `default_query`, `default_sort`),
`quick_filters`, `presets`, `search`, `sort.step_fields`, `filter` (`title`, `sections`,
`failed_at`) og `dimension_filters` (`type: process` eller `type: meta` med `data`,
`searchable`, `options_from`). Se `bff/seed/seed.yaml`.

## Frontend

- `/`: Mine sager (søgning, sider, enhed, status, barnets navn) og Tildelte forløb med sidste
  tidsfrist og status. Et tildelt forløb åbner i forløbsvisningen, en modal med fakta og steps.
  Den har sin egen adresse, `/?run=<id>`.
- `/group/{g}/overview/{o}`: oversigten (K1–K4). Fanerne er gruppens oversigter (fx "Alle workflow"
  og én pr. workflowtype). Hver række har knappen "Åbn workflow", der åbner forløbsvisningen,
  metadata-kolonnerne fra YAML (sags-id er et link til sagen, når brugeren har sagsadgang),
  "Sidste tidsfrist" (kan sorteres) og "Status" ("I gang", "Tidsfrist overskredet", "Fejlet",
  "Gennemført" eller "Afvist" og hvad forløbet afventer). Hurtigfiltrene er konfiguration; seedet
  har I gang, Tidsfrist overskredet, Fejlet, Gennemført og Mine opgaver (`overdue`, `my_tasks`).
- `/cases/{system}/{case_ref}`: sagen med barnets navn og enhed og alle forløb i én tabel
  (Workflow, Startet, Sidste tidsfrist, Status, Forløb) med hurtigfiltre. En række åbner
  forløbsvisningen. "Start nyt flow" vælger flowtype og viser dens startformular.
- Steps: et ventende step er "I gang" (blå) eller "Tidsfrist overskredet" (orange); et step med et
  udfald viser det ("Godkendt", "Afvist" i rødt). Popup'en viser hvem, hvornår og de felter, modellen
  har valgt. Tider vises i dansk tid, tidsfrister som datoer.
- Startformularer: et felt med `ui:widget: "sbsys-documents"` er dokumentvælgeren. Den lister sagens
  dokumenter via BFF'en (i dag eksempeldata, senere SBSYS) og sender kun dokumenternes id'er.
- Komponenterne ligger i `frontend/src/lib`. Tilstandslogikken (URL, sortering, filtre) er i
  `src/lib/overview/state.ts`, knapper og views i `src/lib/actions/`.
- `src/lib/forms/` er en pladsholder med samme grænseflade som formularbiblioteket
  (`JsonForm.svelte` med `{schema, uiSchema, formData (bindable), extraErrors, disabled, widgets}`
  og `toSubmitData(schema, uiSchema, formData)`). `widgets` er værtens egne feltyper pr. `ui:widget`.

## Images

`.github/workflows/docker-publish.yml` bygger `ghcr.io/aak-mbu/workflow-portal-bff` og
`ghcr.io/aak-mbu/workflow-portal-frontend`:

| Hændelse | Tag |
|---|---|
| PR merget til `develop` | `develop` (dev) og `sha-<commit>` |
| PR merget til `main` | `main` (prod) og `sha-<commit>` |
| Åben PR | Bygges som kontrol, men udgives ikke |

Images indeholder ingen miljøspecifikke værdier. De sættes som miljøvariabler, når containeren starter.

## Deploy på serveren

`docker-compose.yml` bruges til både dev og prod. Den henter de færdige images og starter BFF,
frontend og PostgreSQL. Ingen porte åbnes på serveren; edge-proxyen når containerne på netværket `edge`.

1. Kopiér `.env.example` til `.env`, og udfyld den. `DEPLOY_ENV` og `IMAGE_TAG` er `dev` og
   `develop` på dev, og `prod` og `main` på prod.
2. Læg hemmelighederne som filer i `secrets/` (eller mappen i `SECRETS_DIR`): `bff-api-key.txt`,
   `bff-assertion-private.pem`, `oidc-client-secret.txt`, `session-secret.txt` og
   `postgres-password.txt`. Filerne skal ejes af `RUN_UID` og kan have mode 600.
3. Send trafikken videre i edge-proxyen:

   | Sti | Container |
   |---|---|
   | `/bff/`, `/login`, `/callback`, `/logout` | `workflow-portal-<DEPLOY_ENV>-bff:8000` |
   | Resten | `workflow-portal-<DEPLOY_ENV>-frontend:3000` |

4. Start, eller opdatér til den nyeste version: `docker compose up -d`

En tidligere version køres ved at sætte `IMAGE_TAG=sha-<commit>` og køre `docker compose up -d` igen.

## Lokal udvikling

Hver maskine har sin egen `docker-compose.local.yml`, som git ignorerer. Sæt
`COMPOSE_FILE=docker-compose.local.yml` i `.env`, så bruger `docker compose` den i stedet for
`docker-compose.yml`. `nginx.local.conf` og `secrets/` ignoreres også.

Med en mock-stak (IdP, edge-proxy og pov2-api på netværket `pov-mock`):

```bash
docker compose up -d --build
POV_CA=<sti til ca.crt> python3 scripts/smoke.py   # login via mock-IdP og status pr. rute og bruger
```

URL: https://pov2.pov.localhost:8443/. Testbrugere i mock-IdP'en:

| Bruger | Navn | Roller |
|---|---|---|
| az90000 | Admin 2.0 | admin |
| az90001–az90004 | Skoleleder 1–4 | viewer, searcher |
| az90011–az90012 | AF-medarbejder 1–2 | viewer, searcher |
| az90021–az90022 | PUF-medarbejder 1–2 | viewer |

Uden API kan `scripts/fake_api.py` bruges lokalt (in-memory data efter kontrakten).

## Tests

```bash
uv venv .venv && uv pip install -p .venv/bin/python -r bff/requirements-dev.txt
.venv/bin/python -m pytest bff/tests            # BFF med respx-mocket API, inkl. rolle-/rutematrix
cd frontend && npm ci && npm test               # vitest: URL-tilstand, sortering, filtre
npm run check                                   # svelte-check
```

## Konfiguration (BFF)

| Variabel | Betydning |
|---|---|
| `DATABASE_URL`, `DATABASE_PASSWORD_FILE` | PostgreSQL (psycopg) |
| `API_BASE_URL` | API'et, fx `http://pov2-api:8000` |
| `BFF_API_KEY_FILE` | Fil med BFF'ens API-nøgle (læses ved hvert kald) |
| `BFF_ASSERTION_PRIVATE_KEY_FILE` | ES256-nøgle (PEM) til `X-User-Assertion` |
| `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_REDIRECT_URI`, `OIDC_CLIENT_SECRET_FILE` | OIDC. Appen starter ikke uden de tre første |
| `OIDC_ROLES_CLAIM`, `OIDC_ROLE_MAP`, `OIDC_IDENT_CLAIM` | Rolleclaim, mapping og az-ident-claim (`samaccountname`) |
| `SESSION_SECRET_FILE` | Nøgle til sessionscookien |
| `SESSION_DAILY_EXPIRY` | Klokkeslæt (dansk tid, `HH:MM`), hvor et login udløber hver nat. Standard `00:00`, som API'ets `GROUP_CACHE_DAILY_EXPIRY` |
| `ENABLE_DOCS` | `1` slår `/docs` til (kun dev) |
| `AUTH_MODE=dev-login` | Login uden IdP med faste testbrugere. Kun bag IP-begrænsning |
