# youtrack-session

Claude Code-plugin som:

- **frågar vilket YouTrack-ärende sessionen tillhör och ger den ett namn** vid varje ny session (`startup`/`clear`), och använder ID:t i branchar, commits och PR-titlar
- **föreslår och sparar tidåtgång** (`/youtrack-session:log-time`, eller säg "logga tid" / "logga 1h30") i en tidsrapport per dag i det format `youtrack-time import` läser

## Installera

```
/plugin marketplace add https://github.com/jriberg/jribergs-claude-plugins.git
/plugin install youtrack-session@jribergs-plugins
```

Eller från terminalen: `claude plugin marketplace add <url/sökväg>` och `claude plugin install youtrack-session@jribergs-plugins`.

Krav: `python3` (standardbibliotek). Inga andra beroenden.

## Sessionsnamn

Vid sessionsstart får sessionen först reservnamnet `<mapp> · <datum>`. Claude frågar sedan efter ärende och namn i ett svar:

```
ABC-123 byt cert i rke2
inget ärende: byt cert i rke2
```

Svaret blir sessionens namn (syns i `/resume`). Pluginet måste vara installerat innan sessionen startar. Redan namngivna sessioner behåller sitt namn.

## Tidsloggar

Filer: `~/youtrack-timereports/YYYY-MM-DD.csv`, en per dag (ändra katalog med `YOUTRACK_SESSION_DIR`). Kolumner: `date;issue;minutes;hours;comment`.

- **Sammanslagning:** flera poster på samma ärende och dag blir en rad med summerad tid (1 h + 3 h på ABC-123 = 4 h), även om andra ärenden loggats emellan. Kommentarerna slås ihop.
- **Tidsförslag:** utan angiven tid föreslår `log-time` aktiv tid i sessionen under dagen. Uppehåll längre än 45 minuter räknas inte, kortare luckor räknas som arbete. Det som redan loggats från samma session dras av. Du bekräftar eller ändrar innan något sparas.

Skicka till YouTrack:

```
youtrack-time import ~/youtrack-timereports/2026-12-01.csv --dry-run
youtrack-time import ~/youtrack-timereports/2026-12-01.csv
```

Flera dagar på en gång: `youtrack-time import ~/youtrack-timereports/2026-12-*.csv`. Redan loggade poster (samma ärende, datum, kommentar) hoppas över. **Importera helst efter dagens sista loggning**: slås en post ihop efter importen ändras kommentaren och en ny import kan skapa en dubblett.

## Sandbox

I `bwrap`-sandboxar måste pluginets katalog och `~/youtrack-timereports` vara åtkomliga (skrivbara för CSV:erna). `~/.claude` måste vara läsbar för tidsförslaget (transkripten ligger i `~/.claude/projects`).

## Utveckling

```
cd plugins/youtrack-session
python3 -m unittest discover -s tests
```
