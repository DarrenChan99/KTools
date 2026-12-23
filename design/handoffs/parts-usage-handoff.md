# Handoff: find the parts we really use (for an agent that can drive Fusion)

You control the user's Fusion through an MCP connection. KTools is the Fusion add-in of FTC team 23346, and this repo is
`~/KTools`. Its Parts Library orders 1,635 goBILDA parts mostly by the shop's best sellers, so parts the team never
uses come up first. **Your job: count the goBILDA parts in the team's own robot designs and write `config/team_parts.json`.**

The panel already reads that file; you do not need to change any code. With it:

- the start page lists the parts used most, and searches put parts the team uses above parts it never used;
- each part opens on the size used most (8 mm REX, 6 mm, ...), and that bore is also preferred in parts the team has not used yet;
- parts nobody uses stay findable, lower in the list.

## Rules

- **The designs are the team's real work. Change nothing in them.** Never save, rename, update linked files, or answer yes to an
  upgrade, repair or "make editable" question. If Fusion will not open a design without one, skip it and report it.
- Close only documents that you opened, always without saving. Leave the documents that were already open as they are.
- Design, project and people's names must not get into the repo or its reports: the repo is public. The lists you make
  hold design names, so they stay in the KTools user folder.
- The only repo file you change is `config/team_parts.json`, through the tool below. Do not edit it by hand and do not commit.

## 1. Choose the designs

List the user's Fusion projects and find the **top-level robot assemblies**: this season's, and earlier robots if they are there.

- One file per robot. Leave out subassemblies that sit inside a robot you already have, backups and copies: they would count twice.
- Leave out test files, KTools test designs and single printed parts.

Show the user your list, with anything you were unsure about, and wait for their OK before opening anything. Large robots are slow to open.

## 2. List the parts in each design

For each design:

1. Open it if it is not open (`app.documents.open(dataFile)`), make it the active document and wait until its linked files have loaded.
2. Run `tools/PartsUsage/PartsUsage.py`: run the file's code through your MCP and call `run(None)`. It only reads. Or ask the user to
   run it from Scripts and Add-Ins (add the folder `tools/PartsUsage`).
3. It prints and logs `Listed N top-level parts of ... in <file>`. The file lands in `~/Library/Application Support/KTools/usage/`.
   Check that N fits what the browser tree shows. `PartsUsage failed` comes with the error: put it in your report.
4. Close the design without saving, if you opened it.

Running it twice on one design replaces its list, so that is safe. Two different designs with the same name would overwrite each
other: rename the first list file before running the second.

## 3. Turn the lists into counts

```bash
cd ~/KTools && python3 tools/team_parts.py
```

It recognizes parts by the number KTools gave them, the part number, a goBILDA number in the name, or the full shop name. It does not
count what is inside a bought part. It prints the 30 most used parts, goBILDA numbers that are not in the list, and names it does not know.

Go through **the unknown names**, most frequent first. Write `aliases.json` in the same `usage` folder:

```json
{
  "bearing 8mm rex flanged": "1611-0514-4008",
  "left side plate": null
}
```

- A bought goBILDA part: its part number. Look at the part in the design, measure the bore and length, and find the number in
  `resources/parts_panel/catalog.js`. If you cannot tell the exact size, leave it out and report it. Do not guess: a wrong size would be
  recommended to the whole team.
- A part the team made, a subassembly, or another shop's part: `null`. It leaves the list, and parts inside it are still counted.
- Names marked `(not loaded)`: the linked file was missing. Load it and run step 2 again, or report it.

Run the tool again until only names that do not matter are left.

## 4. Check it in Fusion

Stop and Run KTools (Shift+S > Add-Ins), then open Parts Library in a **new, empty design**.

| id | do | expect |
|---|---|---|
| U1 | Look at the start page | **Used most** lists up to eight parts, and they match the most used parts the tool printed (one line per part family) |
| U2 | Search `bearing`, `hub`, `motor`, `channel`, `screw` | Parts the team uses are at the top, on the size it uses most |
| U3 | Search a size the team rarely uses, such as `sonic hub 4mm` | The typed size is still offered first |
| U4 | Click the star on a **size** in the lower list, then search that part by name only | The starred size is selected and first in the size list. The list did not jump when you clicked, and no part was added |
| U5 | Open Favorites | The starred size has its own line. Its star removes it |
| U6 | Close and reopen the panel, then restart Fusion | The star is still there. Remove your test stars afterwards |

If you cannot click in the panel, ask the user to do U1-U6 and tell you what they saw.

## 5. Report

Write `design/test-reports/parts-usage-<YYYY-MM-DD>.md`: how many designs (no names), how many parts were recognized, the 30 most used parts,
the most used bores, U1-U6 as pass, fail or blocked, and numbers that are missing from the KTools parts list. Tell the user, in chat only,
which designs were skipped and which part names you could not place.
Then ask them whether the top 30 looks right. Refresh the counts the same way after each season.
