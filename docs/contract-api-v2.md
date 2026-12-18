# Kontrakt: BFF ↔ Process_Dashboard_API v2

Denne kontrakt er den eneste aftale mellem BFF'en (dette repo) og API'et (`AAK-MBU/Process_Dashboard_API`, gren `task/api-v2-core`). Begge sider bygges efter den. Ændringer i kontrakten skal skrives her først.

Designgrundlag: [Designplan: Procesoverblik 2.0, første del](https://claude.ai/artifact/CmYkFZ3pTQdXwJns4pVNt9) (Claude Doc `5f4cd0ac-16d8-41fe-91a6-451fafbc08ba`).

## 1. Godkendelse af kald

Hvert kald til `/api/v2` har to headere:

| Header | Indhold |
|---|---|
| `X-API-Key` | BFF'ens nøgle. Nøglen har den nye rolle `bff`. |
| `X-User-Assertion` | En JWT, som BFF'en har signeret med ES256 og sin private nøgle. |

JWT-claims:

| Claim | Værdi |
|---|---|
| `iss` | `pov-bff` |
| `aud` | `pov-api-v2` |
| `sub` | Brugerens az-ident fra claimet `samaccountname`, med små bogstaver, f.eks. `az12345` |
| `iat` | Udstedelsestidspunkt (Unix-sekunder) |
| `exp` | Udløbstidspunkt (Unix-sekunder). Højst 60 sekunder efter `iat` |
| `jti` | Tilfældigt id |

API'et verificerer JWT'en med BFF'ens offentlige nøgle fra miljøvariablen `BFF_ASSERTION_PUBLIC_KEY` (PEM). Kaldet afvises sådan:

| Situation | Svar |
|---|---|
| Ugyldig, udløbet eller manglende assertion | 401 |
| `exp - iat > 60` | 401 |
| Nøglen har en anden rolle end `bff` (gælder alle brugerkald) | 403 |

Til test kan miljøvariablen `V2_ALLOW_PLAIN_AZ_IDENT=1` slå den gamle header `X-AZ-Ident` til. Den er altid slået fra i drift.

Audit: BFF'en sender `x-action` (kebab-case) på alle kald. API'et logger `sub` som bruger i audit-loggen.

## 2. Adgang

API'et afgør altid selv adgangen. Et run er synligt for brugeren, hvis mindst én af to regler er opfyldt:

- `case_principal` har en række med runnets `(case_system, case_id)` og en af brugerens principaler: az-identet eller en af brugerens SBSYS-sikkerhedsgrupper.
- `process_run_participant` har en aktiv række for runnet og en af brugerens principaler.

Er et run ikke synligt, svarer API'et 404. Det gælder også sager, handlinger og genstart. Sider og antal tæller kun synlige runs.

## 3. Fælles filtre (`RunFilters`)

Filtrene virker på `GET /api/v2/runs/`, `GET /api/v2/runs/overview`, `facets` og som filter-objekter i `counts`:

| Parameter | Betydning |
|---|---|
| `process_id` | Ét id eller en kommaliste, f.eks. `1,2` |
| `run_status` | Kommaliste. Mulige værdier: `pending`, `running`, `completed`, `failed`, `cancelled` |
| `step_status` | **Ny.** Kommaliste. Runs med mindst ét step i en af de angivne statusser, f.eks. `action_required` |
| `q` | Fritekst i `entity_id`, `entity_name` og metadata |
| `failed_at` | Et `step_id` |
| `meta_filter` | Formatet `felt:værdi`. Kan gentages |
| `case_system`, `case_id` | **Nye.** Exact match |
| `created_after/before`, `started_after/before`, `finished_after/before` | ISO 8601, begge datoer er med |
| `order_by` | En kolonne på runnet, `meta.<felt>`, `process_name`, `duration`, `step:<step_id>.status`, `step:<step_id>.started_at` eller `step:<step_id>.finished_at` |
| `sort_direction` | `asc` eller `desc` |
| `page`, `size` | Sidevisning. Svaret er en Page: `{items, total, page, size, pages}` |

Sortering på `step:<id>.status` bruger denne rækkefølge: `failed`, `action_required`, `running`, `pending`, `completed`, `skipped`. Steps uden tid står altid sidst.

## 4. Endpoints

| Metode og sti | Request | Svar |
|---|---|---|
| `GET /api/v2/runs/` | `RunFilters` | Page[RunWithSteps] |
| `GET /api/v2/runs/overview` | `RunFilters` | Page[RunRow] |
| `GET /api/v2/runs/{run_id}` | – | RunWithSteps. 404, hvis runnet ikke er synligt |
| `POST /api/v2/runs/counts` | `{"filters": {…RunFilters}, "buckets": {"<navn>": {…RunFilters}}}` | `{"<navn>": int}`. Hver spand er fælles filtre AND spandens egne filtre |
| `GET /api/v2/runs/facets` | `field=meta.<felt>` eller `field=process_id`, plus `RunFilters` | `[{"value": str, "label": str, "count": int}]` |
| `POST /api/v2/step-runs/{step_run_id}/rerun` | – | Som v1-svaret for rerun. 404, hvis runnet ikke er synligt |
| `POST /api/v2/me/login` | – | `{az_ident, groups: [str], group_lookup_failed: bool}`. BFF'en kalder én gang pr. login; API'et slår brugerens sikkerhedsgrupper op i SBSYS og bruger dem til næste login (højst til natligt udløb) |
| `GET /api/v2/me/access` | – | `{az_ident, groups: [str], cases: [{case_system, case_id}], participant_runs: [run_id], visible_run_count}` |
| `GET /api/v2/cases` | `q`, `enhed`, `run_status`, `page`, `size` | Page[Case] med de sager, brugeren har adgang til, også sager uden runs |
| `PUT /api/v2/cases/{case_system}/{case_ref}` | – | `{"case": Case, "runs": [RunRow], "workflows": [WorkflowType]}`. Idempotent. Se afsnit 5. 404, hvis brugeren ikke har adgang. 502, hvis sagssystemet fejler |
| `GET /api/v2/cases/{case_system}/{case_id}/workflows/{key}/start-form` | – | `{"schema": {…} \| null, "uiSchema": {…}}`: startformularen fra workflowets message start event i Spiff. `schema` er null uden startformular. 400 ved ukendt workflowtype, 404 uden adgang, 502 hvis Spiff fejler |
| `POST /api/v2/cases/{case_system}/{case_id}/runs` | `{"workflow": "<key>", "formData": {…}}` | 201 med RunWithSteps. 422 `{"detail", "extraErrors"}` ved ugyldig startformular (intet oprettet). 400, hvis workflowtypen er ukendt. 404, hvis brugeren ikke har adgang |
| `POST /api/v2/actions/execute` | `{"ref": str, "formData": object}` | ActionResponse (afsnit 6). 400, hvis `ref` er ugyldig. 404, hvis runnet ikke er synligt |

## 5. Sagssiden

`PUT /api/v2/cases/{case_system}/{case_ref}` gør følgende i rækkefølge:

1. Sagssystemets `CaseResolver` oversætter `case_ref` til sagens nøgle `case_id`. For SBSYS bestemmer `SBSYS_CASE_REF_KIND` (`sag_id` eller `sagsnummer`), hvordan referencen tolkes.
2. Kender API'et ikke sagen, henter SBSYS-klienten sagens adgang og gemmer den i `case_access`. Har brugeren ikke adgang, svares 404, og intet bliver oprettet.
3. Findes sagen ikke i `case`, oprettes den med `case_number` og `enhed` fra SBSYS-klienten.
4. Svaret er sagen, dens synlige runs og de workflowtyper, der kan startes.

I første del svarer SBSYS-klienten med testdata fra seedet.

## 6. Handlinger

Hvert step i RunWithSteps har to felter:

- `icon`: en SVG som tekst, eller `null`.
- `action_element`: `null` eller `{title, description, actions: [Action], error: {type, description} | null}`. `title` er steppets navn (lister kalder ikke Spiff).

Action har formen `{ref, label, style: "primary"|"secondary", expects: "view"|"close"}`. `ref` er signeret af API'et og må ikke læses eller ændres af BFF'en eller frontend.

ActionResponse er én af tre former:

- `{"type": "view", "view": {title, subtitle?, schema, uiSchema, formData, extraErrors?, actions: [Action]}}`
- `{"type": "close", "message": str | null}`
- `{"type": "redirect", "url": "https://…"}`

## 7. Typer

- **RunRow:** `id`, `process_id`, `process_name`, `entity_id`, `entity_name`, `status`, `started_at`, `finished_at`, `created_at`, `meta`, `case_system`, `case_id`, `started_by` (az-ident på den, der startede kørslen; `null` for kørsler fra v1), `step_counts`, `current_step: {index, total, name, status} | null`, `outcome: StepOutcome | null` (kun på gennemførte runs: udfaldet af det seneste step med et), `deadline` (sidste tidsfrist blandt steps, dato), `overdue` (et ventende step har overskredet sin frist) og `access: {sources: ["case"|"participant"]}`.
- **RunWithSteps:** RunRow plus `steps: [Step]`.
- **Step:** v1's step-run-felter (`id`, `step_id`, `step_index`, `name`, `status`, `started_at`, `finished_at`, `can_rerun`, `failure`) plus `outcome: StepOutcome | null`, `due_date` (steppets tidsfrist, dato), `overdue`, `icon` og `action_element`.
- **StepOutcome:** `{value, label, kind: "positive"|"negative"|"neutral", by, at, details: [{label, value}]}`. Sættes, når en opgave sendes, hvis opgavens uiSchema har `ui:outcome`. Nulstilles ved genstart.
- **Case:** `case_system`, `case_id`, `case_number`, `enhed`, `navn` (sagens primære part, barnet), `run_count`, `latest_status`, `latest_run_at`.
- **WorkflowType:** `key`, `label`, `process_id`.
- **Enheden** står i `meta.enhed` på runs. Den kopieres fra sagen, når et run startes.

## 8. Afklaringer fra implementeringen (API-gren `task/api-v2-core`)

Punkterne præciserer kontrakten, hvor den ikke sagde noget. Ingen af dem ændrer formerne i afsnit 4–7.

- **Stepstatus i v2:** `pending`, `running`, `action_required`, `completed`, `failed`, `skipped`, `cancelled`. Databasen gemmer v1's værdier; `success` vises som `completed` og `optional` som `skipped`. `step_status` accepterer begge navne. Ved sortering på `step:<id>.status` står `cancelled` efter `skipped`. Kørsler uden det pågældende step står sidst, ligesom steps uden tid.
- **`step_counts`:** et objekt med alle syv statusser som nøgler, også dem med 0.
- **`current_step`:** første step med status `failed`, ellers `action_required`, ellers `running`, ellers første `pending`; `null`, når intet step mangler. `index` tæller fra 1, `total` er antal steps.
- **`GET /api/v2/cases`:** sager, hvor en af brugerens principaler (az-ident eller sikkerhedsgruppe) står på sagen. En deltager på en enkelt kørsel ser kørslen via `GET /api/v2/runs/{id}`, men ikke sagen. `q` søger i sagsnummer, sags-id og enhed. `run_status` giver sager med mindst én synlig kørsel i en af statusserne. `run_count`, `latest_status` og `latest_run_at` regnes kun på synlige kørsler. Sorteret efter seneste kørsel (sager uden kørsler efter oprettelse), nyeste først.
- **`PUT /api/v2/cases/...`:** ukendt sagssystem eller en sag, sagssystemet ikke kender, giver også 404. Brugeren har kun adgang, hvis sagssystemet giver adgang (az-ident eller sikkerhedsgruppe på sagen). Deltagere på en kørsel får 404.
- **`POST /api/v2/cases/{case_system}/{case_id}/runs`:** sagen skal være åbnet med `PUT` først (ellers 404). Fejler Spiff, svares 502, og intet oprettes. Kørslens `entity_id` er sagsnummeret, `started_by` er den, der startede den, og `meta` får `enhed`, `case_number` og `workflow`. Har workflowtypen en startformular, valideres `formData` som task-data (samme regler og fejlformat), og de gyldige felter sendes til Spiff som `start` sammen med `servicekonto` og `workflow_url`. Et step med `meta.assign_from_start_field` får az-identet i det felt som deltager med `act`, og et step med `meta.assign_group_from_start_field` får den SBSYS-sikkerhedsgruppe, hvis id står i feltet (modellen låser feltet til én værdi; mangler gruppen, giver start 422); kun de tildelte får steppets handlinger, andre ser "Opgaven er tildelt en anden.". Afslutter Spiff instansen efter en afsendelse (fx en afvisning), bliver de resterende Spiff-steps `skipped`.
- **`GET /api/v2/runs/facets`:** for `field=process_id` er `label` processens navn. Værdier sorteres efter antal, flest først.
- **`POST /api/v2/runs/counts`:** ukendte nøgler i et filter-objekt giver 422; ugyldige værdier giver 400.
- **Handlinger:** `ref` er gyldig i 30 minutter (`ACTION_REF_TTL_SECONDS`) og bundet til brugeren (`sub`); en ref brugt af en anden bruger giver 400. `POST /api/v2/actions/execute` svarer desuden **409**, hvis steppet ikke længere er i en tilstand, hvor handlingen kan udføres (fx en task, der allerede er sendt), og **502**, hvis Spiff fejler. `action_element.error.type` er `step_failed` eller `task_system_unavailable`. Et `view` fra "Åbn opgave" har `subtitle` = `"<proces> · <sagsnummer>"` og én handling "Send" (`expects: "close"`). `extraErrors` følger RJSF's ErrorSchema: `{"felt": {"__errors": ["…"]}}`; fejl uden felt ligger i `{"__errors": [...]}`.
- **Validering ved "Send":** API'et validerer `formData` mod det skema, Spiff gav, da opgaven blev åbnet (aldrig et skema fra klienten), som RJSF 6.5 med ajv8 i Spiff Arena plus Spiffs egne regler (obligatorisk boolean, `minimumDate`/`maximumDate`, `date-range`, `numeric-range`). Ugyldige data giver et nyt `view` med brugerens `formData` og **alle** fejl i `extraErrors`, nøglet på feltsti; data sendes ikke til Spiff. Tekster fra `errorMessage` i skemaet bruges ordret, ellers danske standardtekster. Felter med `""` regnes for tomme, som i RJSF. Afviser Spiff alligevel data, kommer Spiffs ene tekst i `extraErrors.__errors`. Fejler procesinstansen i Spiff ved afsendelsen, svares `close` med en besked om, at workflowet fejlede, og steppet får status `failed` med fejlen i `action_element.error` (`step_failed`).
- **Statussynkronisering (midlertidig):** når en task sendes, sætter API'et steppet til `completed` og næste step med en Spiff-task til `action_required`. Start af et workflow sætter første step med en Spiff-task til `action_required`. Hvordan status skal gå fra Spiff til API'et, er ikke besluttet.
- **Godkendelse:** kun ES256 accepteres. Mangler API'et BFF'ens offentlige nøgle, svares 401.

## 9. Tidsfrister, "Mine opgaver" og dokumenter

- **Tidsfrist pr. deltager:** et step med `meta.due_from_start_field` får datoen i det felt i startformularen som tidsfrist. Et ventende step (`action_required` eller `running`) med en frist før i dag (dansk tid) er `overdue`.
- **Filtre:** `overdue` (`true`/`false`) og `my_tasks` (`true`: et ventende step er tildelt en af brugerens principaler) i alle runs-lister, tællinger og facetter. `order_by=deadline` sorterer på sidste tidsfrist.
- **`GET /api/v2/cases/{case_system}/{case_id}/documents`:** `{"documents": [{id, title, date}]}`. Kræver sagsadgang (ellers 404). Eksempeldata med `SBSYS_CLIENT=testdata`; 501, til SBSYS-klienten kan liste dokumenter.
- **Dokumenter i startformularen:** et felt med `ui:widget: "sbsys-documents"` er en liste af dokument-id'er. API'et afviser id'er, der ikke ligger på sagen (422), og sender kun id'erne til Spiff.

