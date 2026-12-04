# Monzer's Master Plan

Study schedule for Thanaweya Amma. One static page, no server.

- `index.html` — the site (this is what GitHub Pages serves).
- `lessons.json` — the list of released lessons. The page reads this file when it opens, at most once every 24 hours, and adds any lesson that is not in the schedule yet. You can also press "Check for new lessons".
- `Monzers_Master_Plan_Restored.html` — the original file from the Vercel site, kept untouched for reference.

## Adding newly released lessons

Edit `lessons.json` and add one object per lesson:

```json
{"id":"phy-3-1","title":"Physics Ch.3 · Session 1 (Wave Motion)","subject":"Physics","dur":120,"mod":"Chapter 3"}
```

`subject` must be Physics, Chemistry, Math, Arabic or English. `dur` is minutes.

## Start date

The page has a "Start date" field. It defaults to the coming Sunday. Changing it re-plans the whole schedule from that day; ticked tasks are kept.

## Progress

Ticked tasks and added lessons live in the browser's local storage on the device. Use "Export Backup" to save them as JSON, and "Import old progress" to paste a backup from the previous site.
