# Brief: find annual-report links

For each company below, find the **direct download link to its latest full annual report** (PDF),
so a script can download it. Today is {date}.

Rules:
- Use WebSearch and WebFetch. Start from the company's investor-relations page.
- The latest *full-year* annual report (not a quarterly or half-year report, not a summary).
  Prefer the English version; if there is none, take the original language.
- The link must point at the PDF file itself (usually ending in `.pdf`, or an IR platform download
  link that serves the PDF). A link to a web page that merely lists reports is not enough.
- If the shareholder/CEO letter is published as a separate PDF, add it as a second row for the
  same ticker with doc "letter".
- If the annual report does not contain board and management biographies (only names and titles),
  find the corporate governance report (or the page/PDF with the board biographies) and add it as
  another row with doc "governance". US companies need no such row: the script gets their proxy
  statement from the SEC automatically.
- At most about 6 tool calls per company. If you can't find a direct link, leave url empty and
  write why in "note".

Write the result as CSV, appending to {links_path} (create it with this header if missing):

    ticker,name,url,doc,note

where doc is e.g. "Annual report 2025". Then reply with one line: how many links found / not found.

Companies:
{companies}
