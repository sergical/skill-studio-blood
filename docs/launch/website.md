# What changes on useskillstudio.com with the first release

The pages are in `packages/marketing` of [sergical/skill-studio](https://github.com/sergical/skill-studio). Nothing here is published. It goes there together with the release.

## The setup prompt

In `packages/lib/src/agent-setup.ts`:

```text
Set up Skill Studio for me. It shows which skills each coding agent on this Mac can load and which I use, and turns them on, off or "only when I ask", with undo.

1. Run `npx -y skill-studio@latest agents connect` with the name of the agent you are at the end: claude, codex, opencode, pi or grok. It adds an MCP server called skill-studio for my user. If it says that it cannot, follow https://useskillstudio.com/docs/mcp.md.
2. Without changing anything, run `npx -y skill-studio@latest` and give me a short list of what needs me.
3. Tell me to restart you so that the tools load. Then suggest one next step, such as: "Set the skills I have not used in 30 days to ask."
```

## Pages

| Page | What to do |
|---|---|
| Homepage | Park becomes "off, ask or auto". One download for both chips. The benchmark is of 0.5: take it off until it is run again |
| `get-started`, `requirements` | macOS 15, one download. Node only for `npx`. `skill-studio` in the place of `diagnose` |
| `cleanup`, `one-agent` | One page: the three switches, `advice`, `remove`, `undo` |
| `inventory` | `list` and `show` |
| `usage` | `uses` and `advice` |
| `listing` | `limit` |
| `fork`, `update` | `own`, and `update` that merges your edits |
| `install-pack`, `export-pack` | `add owner/repo`, `show`'s line to share, `export` |
| `cli` | From `skill-studio help` |
| `mcp`, `agent-setup` | `agents connect`, the prompt above. No `dry_run`: each tool that changes something takes `preview` |
| `privacy` | No telemetry. Crash reports only if you switch them on. What goes online, as in the [README](readme.md#what-goes-online) |
| `troubleshooting` | Write again from the questions that come in |
| New | [Coming from 0.5](coming-from-0.5.md) |
