# When not to present as HTML

Answer in chat (or write Markdown) instead of a page when any of these holds:

- A short answer (under ~15 lines), a single question, or code and commands to copy.
- Anything another agent or tool reads: subagent reports, review findings, checkpoint comments,
  issue and PR bodies, commit messages, CSV, ADR files.
- A forked skill (`context: fork`), any subagent, a CI or headless run (`CI` set, no owner
  present): there is nobody to open the page.
- The owner asked for chat, or the repo's `CLAUDE.md` says `Presentation: chat`.
