# youtrack-session: tidsförslag, dagsfiler och sessionsnamn — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `youtrack-session` föreslår tid från sessionens aktivitet, sparar en sammanslagen CSV per dag i `~/youtrack-timereports`, och ger varje session ett läsbart namn.

**Architecture:** Ren logik flyttas till en importerbar modul `scripts/timelog.py` (tid, CSV, ledger) och `scripts/title_hook.py` (hooks för sessionsnamn). `scripts/log-time.py` blir ett tunt CLI. Tester med `unittest` (inget beroende utöver stdlib, som README lovar).

**Tech Stack:** Python 3.12 stdlib (`unittest`, `csv`, `fcntl`, `zoneinfo`), Claude Code-hooks (`SessionStart`, `UserPromptSubmit`).

**Spec:** `docs/superpowers/specs/2026-12-01-youtrack-session-time-and-title-design.md`

## Global Constraints

- Pausgräns **45 min**: luckor ≤ 45 min mellan transkriptposter räknas som arbete, större luckor räknas som 0.
- Katalog: `~/youtrack-timereports`, åsidosätts av `YOUTRACK_SESSION_DIR`. Filnamn `YYYY-MM-DD.csv`, kolumner `date;issue;minutes;hours;comment`, avgränsare `;`, `hours` med decimalkomma (`1,00`).
- Samma ärende + samma datum = en rad; minuter summeras; kommentarer slås ihop distinkta med `; `.
- Tid sparas aldrig utan att användaren bekräftat siffran.
- Sessionsnamn: `ABC-123 beskrivning` eller `inget ärende: beskrivning`; reservnamn `<projektmapp> · <YYYY-MM-DD>`, sätts bara om hook-input `session_title` är tom.
- Ärende-ID: `[A-Z][A-Z0-9_]*-\d+` (versaler, som idag).
- Endast Python-stdlib. Plugin-version → `1.1.0`.
- Svenska i användarvända texter. Inga omnämnanden av AI i kod, kommentarer, commit-meddelanden eller README.
- Commit-meddelanden utan ärende-ID (användaren har inget ärende för detta).

## Review Focus

1. Ärende-liknande prompt mitt i en session (ingen markör) får **inte** döpa om sessionen.
2. Svaret `inget ärende` utan beskrivning: markören tas bort, ingen titel sätts, inget kraschar.
3. Session som passerar midnatt: tid räknas per lokalt dygn (klipps vid 00:00), inte per UTC-dygn.
4. Trasiga JSONL-rader, poster utan `timestamp` eller av annan typ än `user`/`assistant`: hoppas över tyst.
5. Två sessioner skriver samma dagsfil samtidigt: inga förlorade uppdateringar.
6. Förslag när redan loggat ≥ aktiv tid: 0, aldrig negativt; trasig `.sessions.json` tolkas som tom.

---

### Task 1: Sessionsnamn (hooks) — görs först, avgör om alternativ 2 håller

**Files:**
- Create: `plugins/youtrack-session/scripts/title_hook.py`
- Create: `plugins/youtrack-session/tests/test_title_hook.py`
- Modify: `plugins/youtrack-session/hooks/hooks.json` (SessionStart-kommandot byts, `UserPromptSubmit` läggs till)
- Modify: `plugins/youtrack-session/hooks/session-context.md` (fråga efter ärende **och** namn i ett svar; Claude ska inte köra `/rename`, titeln sätts automatiskt)

**Interfaces:**
- Produces (i `title_hook.py`):
  - `parse_answer(prompt: str) -> str | None` — `"ABC-123 byt cert"` → `"ABC-123 byt cert"`; `"ABC-123: byt cert"` → `"ABC-123 byt cert"`; `"inget ärende: byt cert"` → `"byt cert"`; `"inget ärende"` → `""` (svar utan titel); allt annat → `None`.
  - `fallback_title(cwd: str, day: date) -> str` — `"youtracker · 2026-12-01"`.
  - `handle_start(payload: dict, context_text: str, directory: str, today: date) -> dict` — returnerar hook-JSON `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context_text, "sessionTitle": ...}}`; `sessionTitle` utelämnas om `payload["session_title"]` är icke-tom; skapar markören `<directory>/.pending/<session_id>`.
  - `handle_prompt(payload: dict, directory: str) -> dict | None` — om markör finns och `parse_answer(payload["prompt"])` inte är `None`: tar bort markören och returnerar `{"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "sessionTitle": titel}}` (utan `sessionTitle` när svaret är `""`); annars `None`.
  - `main(argv)` — `start`/`prompt` som underkommando, läser hook-JSON från stdin, skriver JSON (eller inget) till stdout, avslutar alltid med 0.
- Consumes: `directory` kommer från `timelog.report_dir()` i Task 2; tills dess används `YOUTRACK_SESSION_DIR` eller `~/youtrack-timereports` direkt i `main` via en liten lokal funktion som Task 2 byter ut.

- [ ] **Step 1: Skriv de misslyckade testerna** i `tests/test_title_hook.py` (tempkatalog som `directory`):
  - `test_parse_answer_table`: `("ABC-123 byt cert", "ABC-123 byt cert")`, `("ABC-123: byt cert", "ABC-123 byt cert")`, `("ABC-123 - byt cert", "ABC-123 byt cert")`, `("inget ärende: byt cert", "byt cert")`, `("Inget ärende byt cert", "byt cert")`, `("inget ärende", "")`, `("abc-123 byt", None)`, `("fixa vagrant-1 felet", None)`, `("hej", None)`.
  - `test_start_sets_fallback_title_and_marker`: `sessionTitle == "proj · 2026-12-01"` för `cwd="/x/proj"`, `additionalContext == context_text`, markörfilen finns.
  - `test_start_keeps_existing_title`: med `session_title="Mitt namn"` saknas `sessionTitle` i utdata, markör skapas ändå.
  - `test_prompt_with_marker_and_answer_sets_title_and_removes_marker` (Review Focus 1: motsatsen testas i nästa).
  - `test_prompt_without_marker_ignores_ticket_like_prompt`: ärende-liknande prompt utan markör → `None`.
  - `test_prompt_with_marker_non_answer_keeps_marker`: `"fixa nåt"` → `None`, markören finns kvar.
  - `test_prompt_inget_arende_alone_removes_marker_without_title` (Review Focus 2).
  - `test_main_always_exits_zero_on_garbage_stdin`: ogiltig JSON på stdin → exit 0, tom stdout.

- [ ] **Step 2: Kör och se dem faila**
  Run: `cd plugins/youtrack-session && python3 -m unittest tests.test_title_hook -v`
  Expected: FAIL/ImportError (`title_hook` finns inte).

- [ ] **Step 3: Implementera `title_hook.py`** enligt Interfaces. `parse_answer` med två regex (ärende: `^\s*([A-Z][A-Z0-9_]*-\d+)\s*[:\-–]?\s*(.*)$`, inget ärende: `^\s*inget\s+ärende\s*[:\-–]?\s*(.*)$`, skiftlägesokänsligt). `main` fångar alla undantag och avslutar med 0 så att en trasig hook aldrig blockerar sessionen.

- [ ] **Step 4: Uppdatera `hooks.json` och `session-context.md`**
  `SessionStart` (matcher `startup|clear`): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/title_hook.py" start`, timeout 5. `UserPromptSubmit` (utan matcher): `... prompt`, timeout 5. I `session-context.md`: be om `ABC-123 kort beskrivning` eller `inget ärende: beskrivning` i ett fritextsvar (inte AskUserQuestion), säg att sessionsnamnet sätts automatiskt (kör inte `/rename`), behåll övriga regler (branch/commit/PR-format, godta "inget ärende", hänvisa till `log-time`).

- [ ] **Step 5: Kör testerna**
  Run: `cd plugins/youtrack-session && python3 -m unittest tests.test_title_hook -v`
  Expected: alla PASS.

- [ ] **Step 6: Commit**
  ```bash
  git add plugins/youtrack-session
  git commit -m "Sätt sessionsnamn via hooks (ärende + beskrivning)"
  ```

- [ ] **Step 7: Manuell kontroll — STOPPA och be användaren verifiera (spike-grind)**
  Pluginet måste vara installerat före sessionsstart. Be användaren starta en **ny** session (`youtrack-session@jribergs-plugins`, efter `/plugin marketplace update jribergs-plugins` så den nya koden används; den gamla `@youtracker`-installationen ska vara avinstallerad). Förväntat: (a) sessionen heter `<mapp> · <datum>` i `/resume`-väljaren innan svar; (b) efter svaret `ABC-123 test` heter den `ABC-123 test`; (c) en senare prompt som börjar med `ABC-123 …` ändrar inte namnet. Om (b) eller (c) inte stämmer: avbryt och återgå till användaren med alternativ 3 (Claude ber användaren köra `/rename …`) — bygg inte vidare på alternativ 2.

---

### Task 2: Dagsfiler och sammanslagning

**Files:**
- Create: `plugins/youtrack-session/scripts/timelog.py`
- Create: `plugins/youtrack-session/tests/test_timelog.py`
- Modify: `plugins/youtrack-session/scripts/log-time.py` (blir tunt CLI över `timelog`)
- Modify: `plugins/youtrack-session/scripts/title_hook.py` (använd `timelog.report_dir()`)

**Interfaces:**
- Produces (i `timelog.py`):
  - `report_dir() -> str` — `$YOUTRACK_SESSION_DIR` om satt, annars `~/youtrack-timereports`, `~` expanderat.
  - `parse_duration(text: str) -> int` — flyttas oförändrad från `log-time.py` (`2h30m`, `45m`, `1.5h`, `90` = minuter; `SystemExit` vid fel).
  - `add_entry(directory: str, day: date, issue: str, minutes: int, comment: str) -> tuple[str, int]` — returnerar `(filsökväg, ärendets totala minuter den dagen)`. `issue` antas redan normaliserat (versaler).
- `log-time.py ISSUE DURATION [--date YYYY-MM-DD] [--comment TEXT]` skriver via `add_entry` och skriver ut `Loggade N min på ISSUE (DATUM), totalt T min den dagen, i SÖKVÄG`.

- [ ] **Step 1: Skriv de misslyckade testerna** (tempkatalog):
  - `test_report_dir_default_and_env_override`.
  - `test_add_entry_creates_daily_file_with_header`: filen `2026-12-01.csv` innehåller rubrikraden och `2026-12-01;ABC-123;60;1,00;morgon`.
  - `test_same_issue_same_day_is_merged_in_place`: ABC-123 60, DEF-002 90, ABC-123 180 → rader `ABC-123;240;4,00` (först) och `DEF-002;90;1,50`, returvärde `240`.
  - `test_comments_joined_distinct`: `"a"`, `"b"`, `"a"` → `a; b`; tom kommentar lägger inget till.
  - `test_comment_with_semicolon_and_newline_roundtrips`: `"x;y\nz"` sparas som en rad `x;y z` (blanksteg ihopdragna, som idag) och överlever en andra sammanslagning.
  - `test_different_days_go_to_different_files`.
  - `test_parallel_adds_do_not_lose_updates` (Review Focus 5): 8 processer (`multiprocessing`) × `add_entry(..., 10, "")` → totalt 80.

- [ ] **Step 2: Kör och se dem faila**
  Run: `cd plugins/youtrack-session && python3 -m unittest tests.test_timelog -v`
  Expected: FAIL/ImportError.

- [ ] **Step 3: Implementera `timelog.py`** — `add_entry` tar `fcntl.flock` på `<directory>/.lock`, läser befintlig fil med `csv.reader(delimiter=";")`, slår ihop, skriver till temporärfil i samma katalog och `os.replace`. Skapar katalogen vid behov.

- [ ] **Step 4: Skriv om `log-time.py`** till argparse-CLI som validerar ärende-ID och datum som idag och anropar `timelog`. Byt `title_hook.py`s lokala katalogfunktion mot `timelog.report_dir()`.

- [ ] **Step 5: Kör alla tester**
  Run: `cd plugins/youtrack-session && python3 -m unittest discover -s tests -v`
  Expected: alla PASS (inklusive Task 1).

- [ ] **Step 6: Commit**
  ```bash
  git add plugins/youtrack-session
  git commit -m "Dagsfiler i ~/youtrack-timereports med sammanslagning per ärende"
  ```

---

### Task 3: Tidsförslag från sessionens transkript

**Files:**
- Modify: `plugins/youtrack-session/scripts/timelog.py`
- Modify: `plugins/youtrack-session/scripts/log-time.py`
- Test: `plugins/youtrack-session/tests/test_timelog.py`, `plugins/youtrack-session/tests/test_cli.py`

**Interfaces:**
- Consumes: `report_dir()`, `add_entry()` från Task 2.
- Produces (i `timelog.py`):
  - `active_minutes(transcript_path: str, day: date, gap_minutes: int = 45, tz: tzinfo | None = None) -> int` — summerar tid mellan efterföljande poster av typen `user`/`assistant` (efter sortering på `timestamp`, ISO med `Z`) där luckan ≤ `gap_minutes`; intervall klipps till `day` i `tz` (`None` = lokal tidszon); avrundat till hela minuter.
  - `find_transcript(session_id: str, projects_dir: str | None = None) -> str | None` — första träff på `<projects_dir>/*/<session_id>.jsonl` (`projects_dir` default `~/.claude/projects`).
  - `logged_minutes(directory: str, session_id: str, day: date) -> int` och `record_logged(directory: str, session_id: str, day: date, minutes: int) -> None` — ledger i `<directory>/.sessions.json` (`{session_id: {"YYYY-MM-DD": minuter}}`).
  - `suggest_minutes(directory: str, session_id: str, transcript_path: str, day: date) -> tuple[int, int, int]` — `(förslag, aktiv, redan_loggat)` med `förslag = max(0, aktiv - redan_loggat)`.
- CLI: `log-time.py --suggest --session-id ID [--date D] [--transcript PATH]` skriver `FÖRSLAG <min> aktiv=<min> loggat=<min>` och avslutar 0; hittas inget transkript: felmeddelande på stderr, avslutar 1. `--session-id ID` vid vanlig sparning anropar `record_logged`.

- [ ] **Step 1: Skriv de misslyckade testerna** (hjälpfunktion som skriver en JSONL med `{"type": ..., "timestamp": "...Z"}`):
  - `test_gaps_up_to_45_min_count`: 09:00, 09:30, 10:15 → 75 (exakt 45 räknas).
  - `test_gaps_over_45_min_do_not_count`: 09:00, 09:10, 11:00, 11:05 → 15.
  - `test_interval_is_clipped_to_day` (Review Focus 3): 23:50 och 00:20 (UTC) → 10 min för första dygnet, 20 för nästa.
  - `test_day_uses_local_timezone`: med `zoneinfo.ZoneInfo("Europe/Stockholm")` hör 23:30Z–23:50Z (UTC) till nästa lokala dag.
  - `test_ignores_noise` (Review Focus 4): rader av typ `ai-title`/`attachment`, rader utan `timestamp`, trasig JSON och tomma rader påverkar inte resultatet.
  - `test_single_or_no_entries_is_zero`.
  - `test_find_transcript_by_session_id` (tempkatalog med två projektmappar) och `None` när den saknas.
  - `test_ledger_accumulates_per_session_and_day`, `test_corrupt_ledger_is_treated_as_empty` (Review Focus 6), `test_suggest_subtracts_logged_and_never_negative`.
  - `tests/test_cli.py` (via `subprocess`, `YOUTRACK_SESSION_DIR` i tempkatalog): `test_suggest_prints_line`, `test_suggest_fails_without_transcript` (exit 1), `test_save_with_session_id_updates_ledger` (efterföljande `--suggest` drar av loggad tid).

- [ ] **Step 2: Kör och se dem faila**
  Run: `cd plugins/youtrack-session && python3 -m unittest discover -s tests -v`
  Expected: nya tester FAIL.

- [ ] **Step 3: Implementera** funktionerna ovan i `timelog.py` och flaggorna i `log-time.py` (`issue` och `duration` blir valfria positionella argument; krävs bara utan `--suggest`). `.sessions.json` skrivs under samma lås och med samma atomiska skrivning som `add_entry`.

- [ ] **Step 4: Kör alla tester**
  Run: `cd plugins/youtrack-session && python3 -m unittest discover -s tests -v`
  Expected: alla PASS.

- [ ] **Step 5: Commit**
  ```bash
  git add plugins/youtrack-session
  git commit -m "Föreslå tid från sessionens aktiva tid (45 min pausgräns)"
  ```

---

### Task 4: Skill, dokumentation och version

**Files:**
- Modify: `plugins/youtrack-session/skills/log-time/SKILL.md`
- Modify: `plugins/youtrack-session/README.md`
- Modify: `plugins/youtrack-session/.claude-plugin/plugin.json` (`"version": "1.1.0"`)

**Interfaces:**
- Consumes: `log-time.py --suggest --session-id ID [--date D]` och `log-time.py ISSUE DURATION [--date D] [--comment T] [--session-id ID]` från Task 3.

- [ ] **Step 1: Uppdatera `SKILL.md`**: saknas siffra, kör `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/log-time.py" --suggest --session-id "${CLAUDE_SESSION_ID}"`, visa förslaget (aktiv tid, redan loggat) och förslag på kommentar, spara först efter användarens bekräftelse (med `--session-id "${CLAUDE_SESSION_ID}"`). Misslyckas `--suggest`: fråga efter tiden som förut. Nämn att samma ärende och dag slås ihop och att filen heter `~/youtrack-timereports/YYYY-MM-DD.csv`.

- [ ] **Step 2: Uppdatera plugin-README**: ny katalog och dagsfiler, sammanslagning, tidsförslag (45 min), sessionsnamn (formatet `ABC-123 beskrivning` / `inget ärende: beskrivning`, kräver att pluginet var installerat före sessionsstart), import `youtrack-time import ~/youtrack-timereports/2026-12-*.csv` med rekommendationen att importera efter dagens sista loggning (annars kan en sammanslagen post bli dubbel), sandbox (`~/youtrack-timereports` måste vara skrivbar i `bwrap`), samt `python3 -m unittest discover -s tests`.

- [ ] **Step 3: Verifiera `${CLAUDE_SESSION_ID}`** — be användaren köra `/youtrack-session:log-time` i en ny session efter lite arbete. Förväntat: skillen visar ett förslag i minuter (inte felmeddelandet om saknat transkript). Om `${CLAUDE_SESSION_ID}` inte ersattes: rapportera till användaren; lägg inte till en gissande reservlösning på eget bevåg.

- [ ] **Step 4: Kör alla tester**
  Run: `cd plugins/youtrack-session && python3 -m unittest discover -s tests -v`
  Expected: alla PASS.

- [ ] **Step 5: Commit**
  ```bash
  git add plugins/youtrack-session
  git commit -m "youtrack-session 1.1.0: uppdaterad skill, README och version"
  ```
