"""Shared wording for the CRM's deliberate write limits.

The server exposes search and append only. Update and delete are not
implemented, and the text below is repeated in the server instructions,
the tool descriptions, and tool results so a model sees the limit in
more than one place.
"""

DELETES_BLOCKED = (
    "This server cannot update or delete contacts. "
    "Deletes and edits are blocked on purpose, so a model cannot wipe or rewrite a CRM."
)

INSTRUCTIONS = f"""Sheets CRM is a demo MCP server. It searches contacts and appends new ones.
The rows live in a Google Sheet, or in a local CSV file when CRM_MODE=mock.

You have exactly two tools: search_contacts and add_contact.
{DELETES_BLOCKED}
If someone asks you to delete, edit, merge, overwrite, or clear a contact, refuse.
Tell them a person has to change that row in the sheet itself.
Do not invent contacts. If a search returns nothing, say so.
Do not add a contact unless the user gave you a name and an email and asked you to save it.
"""
