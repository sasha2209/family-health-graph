# Skills for Claude Code in this repo

| Skill | Use it for | Source |
|---|---|---|
| `ui-ux-pro-max` | Any change to how the app, portal, admin console or a page looks or behaves: accessibility, touch targets, colour, typography, layout. Search its guidelines (`python3 scripts/search.py "<query>" --domain ux` or `--stack react-native`) and run `references/pro-rules.md`'s pre-delivery checklist before shipping app UI. | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) at `ff766af`, MIT (see its `LICENSE`). Its tests were left out. |

| `idea-validator` | Before building a new feature or line of business: scores it on problem, market, differentiation, feasibility and viability, and returns GO / ITERATE / STOP with the next experiments (not "build the MVP"). | [aakashg/pm-claude-skills](https://github.com/aakashg/pm-claude-skills) at `64deebf`, MIT (see each skill's `LICENSE`). |
| `product-designer` | Reviewing a screen from a screenshot: what works, at most 3 Must Fix items, each with why and a concrete fix. Pair it with `ui-ux-pro-max` for the detailed rules. | same |
| `status-update-writer` | Weekly or monthly updates for partners, advisors or investors: TL;DR first, outcomes not activity, no invented numbers. | same |

The other two skills in aakashg/pm-claude-skills (LinkedIn posts, prompt engineering) were left out as not relevant.

To update a vendored skill, copy the new version over it and record the commit here.
