# youtrack-session: tidsförslag, dagsfiler och sessionsnamn

Status: utkast för godkännande, 2026-12-01.

## Syfte
Användaren (infra/ops, jobbar i många sessioner per dag) vill
1. slippa räkna ut tidsåtgång för hand när tid ska loggas mot YouTrack,
2. kunna gå tillbaka i tiden bland tidsrapporterna,
3. hitta rätt session igen vid `/resume`, där automatnamnen är svårlästa.

## Mål
- `log-time` föreslår tid utan att användaren anger den; användaren bekräftar.
- En CSV per dag i `~/youtrack-timereports`; flera poster på samma ärende och dag slås ihop.
- Varje ny session får ett läsbart namn, helst `ÄRENDE beskrivning`.

## Icke-mål
- Ingen automatisk import till YouTrack (`youtrack-time import` körs som förut av användaren).
- Ingen ändring av redan sparade sessioner (namnet sätts bara vid sessionsstart).
- Inga andra plugins här (lint-hooks, LSP m.m. tas separat).

## Anti-mål
- Tid får aldrig sparas utan att användaren sett och godkänt siffran.
- Samma session får inte räknas två gånger (se dubbelräkning nedan).

## Valda lösningar (användarens beslut)
- **Pausgräns:** 45 min. Längre uppehåll i sessionen räknas inte som arbetad tid; kortare luckor räknas som arbete (användaren läser ofta separat).
- **Plats:** `~/youtrack-timereports`, åsidosätts av `YOUTRACK_SESSION_DIR`.
- **Filnamn:** `YYYY-MM-DD.csv`, samma kolumner som idag (`date;issue;minutes;hours;comment`).
- **Sammanslagning:** samma ärende + samma datum ger en rad där minuterna summeras (1h + 3h = 4h på ABC-123, även om DEF-002 loggats emellan).
- **Sessionsnamn (alternativ 2 av tre):** hooken ber som idag om ärende och namn; en `UserPromptSubmit`-hook känner igen svaret och sätter titeln via `hookSpecificOutput.sessionTitle`; till dess gäller ett reservnamn.

## Approaches som övervägdes (sessionsnamn)
1. Bara automatiskt namn (`<mapp> · <datum>`): robust men säger inget om vad sessionen gäller.
2. **Fråga + fånga svaret (vald):** bäst namn utan manuell handling; skörare eftersom hooken måste känna igen svaret.
3. Fråga + be användaren köra `/rename`: robust men manuellt.

## Design

### Tidsförslag
- `scripts/log-time.py` får ett läge `--suggest` som läser sessionens transkript och summerar aktiv tid: tidsluckor mellan efterföljande poster ≤ 45 min räknas, större luckor räknas som 0.
- Bara aktivitet på måldatumet (idag som standard) räknas, så sessioner som sträcker sig över flera dygn och uppdelade loggningar blir rätt.
- Skillen `log-time` kör `--suggest` när siffra saknas, visar förslaget med kommentar, och sparar först efter bekräftelse.
- **Dubbelräkning:** efter sparning noteras `session_id → redan loggade minuter per datum` i `~/youtrack-timereports/.sessions.json`. Nästa förslag i samma session = aktiv tid − redan loggat.
- Kan transkriptet inte hittas eller läsas faller skillen tillbaka på att fråga efter tiden, som idag.

### Dagsfiler och sammanslagning
- `log-time.py` skriver till `<katalog>/YYYY-MM-DD.csv`, skapar katalogen vid behov.
- Finns rad med samma `issue` (datum följer av filnamnet) läggs minuterna till; `hours` räknas om; kommentarer slås ihop (distinkta, separerade med `; `).
- Filen skrivs om atomiskt (temporärfil + rename).

### Sessionsnamn
- `SessionStart` (`startup|clear`, som idag): sätter reservtiteln `<projektmapp> · <datum>` om ingen titel redan finns (`session_title` i hook-input), och lägger kvar instruktionen att fråga efter ärende **och** namn i ett svar, format `ABC-123 kort beskrivning` eller `inget ärende: beskrivning`.
- Hooken lägger en markör per `session_id` (i `~/youtrack-timereports/.pending/`).
- Ny `UserPromptSubmit`-hook: finns markör och prompten börjar med ärende-ID (`[A-Z][A-Z0-9_]*-\d+`) eller `inget ärende` sätts titeln till svaret och markören tas bort. Annars görs inget, och prompten passerar orörd.
- Ärende-ID:t används därefter som förut (branch, commit, PR-titel, tidslogg).

## Begränsningar och risker
- **Redan importerade poster:** `youtrack-time import` hoppar över poster med samma ärende, datum och kommentar. Slås en post ihop efter import ändras kommentaren och en ny import kan skapa dubbel. Rekommendation i README: importera efter dagens sista loggning.
- **Sandbox:** README säger att `~/.local` är bunden i `bwrap`; `~/youtrack-timereports` måste också vara skrivbar där (påverkar `sandbox_claude`).
- **Transkriptformat:** JSONL-formatet är internt och kan ändras. Tidsberäkningen läser därför defensivt (bara tidsstämplar) och faller tillbaka på manuell tid.
- **Oklart (testas först):** om `sessionTitle` i `UserPromptSubmit` skriver över en redan satt titel, och om pluginet måste vara installerat före sessionsstart (ja enligt dokumentationen). Ett kort spike i en riktig session avgör detta innan resten byggs klart.

## Överlåtet åt byggaren
- Exakt hur sessionens transkriptfil hittas (`session_id` + projektkatalog).
- Felhantering och formuleringar; tester för tidsberäkning, sammanslagning och dubbelräkning.
- Uppdatering av plugin-README och versionsnummer (1.1.0).
