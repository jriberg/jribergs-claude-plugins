# jribergs-plugins

Plugin-marketplace för Claude Code.

## Installera marketplacen

```
/plugin marketplace add https://github.com/jriberg/jribergs-claude-plugins.git
```

Eller från terminalen: `claude plugin marketplace add https://github.com/jriberg/jribergs-claude-plugins.git`.

Installera sedan ett plugin med `/plugin install <plugin>@jribergs-plugins`.

## Plugins

| Plugin | Beskrivning |
|---|---|
| [youtrack-session](plugins/youtrack-session) | Frågar vilket YouTrack-ärende sessionen tillhör och sparar tidåtgång i CSV för `youtrack-time` |
