# youtrack-session

Claude Code-plugin som:

- **frågar vilket YouTrack-ärende sessionen tillhör** vid varje ny session (`startup`/`clear`), och använder ID:t i branchar, commits och PR-titlar
- låter dig **spara tidåtgång** med `/youtrack-session:log-time 1h30 Fixade X` (eller bara säg "logga 1h30") till en månadsvis CSV i det format `youtrack-time import` läser

## Installera

Lägg till marketplacen:

```
/plugin marketplace add https://github.com/jriberg/jribergs-claude-plugins.git
```

Installera sedan pluginet:

```
/plugin install youtrack-session@jribergs-plugins
```

Eller från terminalen: `claude plugin marketplace add <url/sökväg>` och `claude plugin install youtrack-session@jribergs-plugins`.

Krav: `python3` (standardbibliotek). Inga andra beroenden.

## Tidsloggar

Filer: `~/.local/share/youtrack-session/YYYY-MM.csv` (ändra katalog med `YOUTRACK_SESSION_DIR`).
Skicka till YouTrack:

```
youtrack-time import ~/.local/share/youtrack-session/2026-11.csv --dry-run
youtrack-time import ~/.local/share/youtrack-session/2026-11.csv
```

Redan loggade poster (samma ärende, datum, kommentar) hoppas över.

## Sandbox

I `bwrap`-sandboxar måste pluginets katalog och `~/.local` vara åtkomliga (skrivbara för CSV:n). `~/.claude` och `~/.local` är redan bundna i `sandbox_claude`.
