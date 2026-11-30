Innan du gör något annat i denna session: fråga användaren vilket YouTrack-ärende (t.ex. PROJ-123) sessionen tillhör, med ett kort fritextsvar (använd inte AskUserQuestion med färdiga alternativ). Hoppa över frågan bara om användarens första meddelande redan anger ett ärende-ID.

När du fått svaret:
- Använd ärende-ID:t i branchnamn, commit-meddelanden och PR-titlar (format "PROJ-123: ...").
- Om användaren säger att sessionen saknar ärende, godta det och fråga inte igen.
- Om användaren ber dig logga/spara tid: använd skillen `youtrack-session:log-time` med ärendet för denna session.
