# Notar for Intel Mac • Workflow audit • 24 December 2026

The reference is the Organizer / Notara product plan, using the name Notar and the three-pane desktop workspace requested for the Mac. The app and browser share the React editor. Mac tools and Ask Notar require the packaged app.

## How to use the new assistant

Open a note and click the speech bubble or use ⌘P and choose Ask Notar. Select text before opening it to restrict the source. Otherwise the default is the current note. Choose a folder or Search vault for broader questions. The picker searches loaded Markdown notes, ranks them by keyword overlap and includes up to five excerpts. Use Review excerpts to check both paths and text. For a long single source, at most 20,000 characters enter the request. Multiple sources use at most 3,800 characters each. The question is capped at 1,200 characters.

Local excerpts work offline and quote matching lines. For a generated answer, choose AI connections, save the provider and model and use Test connection. API keys use macOS Keychain. ChatGPT via Codex requires its own working CLI session. Send explicitly to request a summary, actions, decisions, titles, related ideas or an answer. Source numbers refer to the listed notes. Check claims before appending an answer. Closing the dialog does not cancel an in-flight provider request.

Use Organize with AI separately to review tags and destinations. Automatic suggestions and daily filing are independent settings. Do not enable either for sensitive folders without checking the scope.

## Plan coverage

“Available” describes implementation. Live verification is narrower and listed below.

| Plan | Available in this build | Remaining work or verification |
| --- | --- | --- |
| 3 • Vaults | Open or create folders, remember a vault, switch vaults and store Markdown locally | Live launch succeeded in the large brain vault. The initial scan prioritizes the previous note and stops at 600 entries or roughly 2.5 seconds. Only loaded notes appear in the editor filters and assistant. Use File library for the remainder. The main editor loads up to 4 MB per file and 32 MB total. |
| 4 • Workspace | Notes, folders, search, bookmarks, tabs, details, theme switch and commands | Check every view on a responsive Mac at different window sizes. |
| 5 • Editor | Compose, edit, autosave, source, live split preview, reading, checklists, tags, wiki links, counters, pin, rename, move, duplicate, trash and pending draft recovery | Focus mode is in the command palette. Complete inline image editing, external file reconciliation and full draft history remain unverified. Stale saves are rejected. |
| 6–7 • Files and splitting | File library, folder analysis, PDF and image extraction tools, suggestions and reviewed splitting | Verify OCR accuracy and each file type against representative inputs. No general-purpose media transcription claim. |
| 8 • Tags | Manual and suggested tags, hierarchical names, filtering and review | Check learned choices against a representative vault. |
| 9 • Graph | Linked notes, backlinks, local context, global graph, graph tools and link repair | Semantic relationship accuracy and large real vault speed remain unverified. |
| 10 • Search | Search, quick switcher, indexed tools and scoped questions | Keyword ranking can miss synonyms. Vault questions do not search every binary attachment or unbounded document. |
| 11 • Capture | Quick capture, Mac dictation, selected Wispr exports and folder workflows | No native Share extension or dedicated Shortcuts actions verified. Wispr's internal database is untouched. |
| 12 • Calendar | Day view, meeting context, daily notes and capture tools | Live Calendar permission, overlapping events and dictation need native testing. |
| 13–14 • Organization | Manual and opt-in daily organization, review queue, history and undo | Background launch across reboot and full daily reporting need verification. |
| 15 • AI | ChatGPT via Codex, OpenAI, Claude, NVIDIA, OpenRouter, Ollama, LM Studio and custom endpoints. Excerpt review, local fallback, model checks, explicit append and tag review | ChatGPT via Codex passed the live connection check in Vesper Vault. Other providers were not tested with live credentials. Named project scope is represented by folders. Spending controls, request cancellation and caching across every AI path remain incomplete. |
| 16 • Agents | Scoped MCP note listing, reading, search, links and proposed notes | No external agent was granted access. Verify each intended client independently. |
| 17 • Sync | Folder pairing, preview and conflict handling | No live cloud folder was modified. Interrupted transfers and cloud-provider behavior need separate checks. |
| 18 • Safety | Protected paths, scoped access, stale-write checks, local trash and undo | Verify restoration from an independent backup before relying on large migrations. |

## Figma comparison

The exports describe different products. The requested desktop workspace takes priority where their navigation conflicts. This is a screen-family review, not a pixel comparison or a pass for every state.

| Reference | Desktop mapping | Visible differences |
| --- | --- | --- |
| Apple Notes iOS Screens SVG | Date-grouped notes, pinned items, editor, checklists, light and dark appearances | Persistent desktop panes replace phone navigation. The mobile keyboard, accessory menus and sheets are not reproduced. |
| NoteWise PDF, 39-page contact sheet | Rounded previews, yellow-green accents, search, compose, tasks, settings and assistant actions | Left rail replaces the floating phone tab bar. Account onboarding, subscription screens, task reminders and all priority states are not replicated. |
| Granola Mac meeting designs, partial review | Quick capture, Calendar, meeting notes and assistant actions for summaries, decisions and next steps | No continuous meeting recording, live transcript indicator or exact meeting-home layout. All 148 pages have not been verified against rendered Mac screens. |

## Test evidence

- Browser production build and all five Node tests passed.
- Packaged DOM tests passed startup with simulated vault responses, note links, editor, split preview, calendar navigation, returning to notes, assistant scope and AI review.
- The packaged worker created, edited, moved and trashed a disposable note and rejected a stale save. The assistant test exercised missing consent, model mismatch, scope and size limits, answer handling and folder and tag filtering using a simulated provider.
- All five desktop integration suites completed, covering vault identity, graph and MCP, full text, sync, provider fixtures, protected paths, splitting, collisions, stale approvals, daily filing, undo, link repair and concurrent edits. The large index fixture used 1,180 notes. After bounding startup, the editor, worker and assistant checks were repeated along with a 640-note startup test.
- Live retest after the startup fix succeeded. The brain vault showed the partial-load notice. Switching to Vesper Vault displayed all nine notes. Edit, split, reading, Ask Notar, AI organization review and the provider screen opened. I verified all 13 tool destinations by their Mac window controls and headings, including Quick capture, Calendar, File library, Organize vault, Review, History, Knowledge graph, Tags, Link repair, AI connections, Agents, Folder sync and Automation. I did not enable Calendar access, background filing or new agents.
- I saved ChatGPT via Codex in Vesper Vault with the default model and automatic suggestions off. The native test returned “Connected to ChatGPT via Codex” on a synthetic prompt. I verified the connected send button and organization preview without transmitting existing notes. Generated answers and classifications on specific content were exercised with simulated responses only.
- The Mac is left on the Vesper Vault workspace. The sandboxed command line failed to initialize Codex separately. The rebuilt package contains a guard for switching tools while a page is still loading. I restarted the final build and verified that it reopened the editor and retained the connected ChatGPT provider.
