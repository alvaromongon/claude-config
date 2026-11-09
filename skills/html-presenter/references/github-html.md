# HTML in GitHub issues and PRs

Bodies stay Markdown: other skills parse their headings and lists (`## Agent brief`,
`**Acceptance criteria**:`, `## Outline`, the blocked-by checklist, the spec sections). Keep
them verbatim.

Inside a section, GitHub's sanitized HTML is welcome where Markdown falls short:

- `<details><summary>…</summary> … </details>` for long research, rejected options, logs.
- `<table>` to compare options with multi-line cells.
- `<sup>`, `<kbd>`, `<br>`.

GitHub strips `<style>`, `<script>` and style attributes, so never paste the report page into a
body, and never link a local report: nobody else can open it.
