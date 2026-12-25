# Organizer for Mac

Open **Organizer** from Applications. Choose **Open folder** or **Create vault**. The previously configured vault appears as a suggestion when available. Click the vault name to switch. Each vault has its own index, history, connection profiles and sharing permissions. Existing CLI configuration and older app history are left alone. Reconnect providers in the new workspace.

## Find files in a large vault

**Library → All** lists visible files under the selected folder, including descendants. It works before indexing. Folder tiles scroll horizontally and can be collapsed. File counts include subfolders. Filter by type or filename, then use Next for the next 100 files. The path under each filename disambiguates duplicate titles. Refresh after external edits. **Notes** opens the Markdown-only list. Images and PDFs show a first-frame or first-page preview. Other files can be revealed in Finder.

## Analyze and file existing material

1. In Library, open a folder and choose **Organize…**. Choose **Entire vault** to include all eligible folders. The queue retains pending decisions from earlier scans in this vault.
2. Choose **Analyze locally** for on-device OCR, visual labels, text extraction, local categories, image references and split proposals. This populates the local index and review queue without editing originals.
3. For model-assisted analysis, save a vision-capable model in **Connections**, then choose **Analyze with AI**. Confirm the scope before sending anything. This separate action can transmit all supported text in chunks, rendered PDF pages, image frames and resolved images referenced from elsewhere in the vault. Basic redaction can miss sensitive content. Model usage may incur charges. If a request fails, remaining analysis falls back to local rules and a warning is shown. Full-content AI runs are manual.
4. Check the destination, tags, excerpts and proposed sections. A new category creates a folder under **Files** when applied. File a single item or use the batch button for ready items on this page. Choose **Keep here** to dismiss an item until it changes.
5. A split creates new Markdown notes with source links. Resolved local images used by each section are copied to its Assets folder. The source stays intact. When incoming links or relative references are detected, the app keeps the source in place and can create a categorized reference note. Related links use overlapping indexed tags. Check unusual link syntax and plugin-specific references manually.
6. **History → Undo** reverses the latest run. Edits made after filing can prevent an undo. Undoing a vault filing run pauses automatic vault filing.

### Daily operation

Enable **Overview → Daily organization**, then **Organize vault → Daily local analysis** for incremental review. The separate **File new confident matches** switch allows up to 30 eligible new or changed files per daily run, based on modification times after opt-in. Eligible files must be at least one minute old. Linked files, split proposals, embedded image notes and uncertain matches stay in review. The existing Auto File drop folder and Downloads controls remain independent.

### Scope and limits

The browser also lists files that cannot be analyzed. Hidden, protected, symlinked and bundled locations are excluded. Analysis skips recognized project trees. Text extraction has a 64 MiB limit, and DOCX extraction reads document body text. Scanned images can misread handwriting, small text or diagrams. Local Markdown embeds are resolved within the vault. External URLs are never fetched. The editor previews up to 16 local PNG, JPEG, GIF or WebP embeds within an 8 MiB total. Deep analysis uses its own attachment resolution. Partitions are checked against the extracted text, so a verified split cannot establish OCR accuracy. The original stays available for comparison.


## Writing and capture

Save a note as `Projects/Ideas.md` to create its parent folder. **⌘K** focuses search, **⌘N** creates a draft and **⌘S** saves it. Start with **Graph → Index vault** to populate search, tags and backlinks.

**Calendar** opens a daily note under `02 Daily`. Apple Calendar is optional and read-only. Only the selected day's events are loaded. **Capture** accepts typed text or dictation from Wispr Flow and can preview a user-selected JSON export. A capture gets a meeting heading when exactly one loaded timed event overlaps it. Imports go under `01 Inbox/Voice`. Captures stay in memory until saved.

In **Overview**, choose **Scan without moving** to see the queue. In **Review**, click a filename to reveal it in Finder. Pick a category, type a new one under Files, or choose **Keep here**. Kept files stay out of the queue until their fingerprint or the classification settings change.

**Daily organization** runs once when enabled, starts the app at login and checks again every 24 hours. Closing the window leaves the tray icon active. Quitting stops the timer until the next launch. A sleeping Mac catches up when awake. macOS may ask to allow Downloads, Desktop or background access. The app needs that access for the folders you want scanned.

For the Inbox and Downloads workflow, **Automatically split verified sections** is a separate option for Organize now and daily runs. Each section must match a category keyword, and the parts must reassemble into the extracted body. This verifies coverage of extracted text only. It cannot guarantee recognition accuracy or correct topic boundaries. Splitting creates tagged Markdown notes and leaves the source intact. For manual splits, the Review page shows the section titles and categories. Changing the selected category files the whole original instead.

## Notes and graph

Open **Notes** to browse the current vault, create Markdown files, and edit or preview existing notes. Save with Command-S. New notes use a vault-relative path ending in .md. If another editor changes a note, Organizer refuses a stale save. Copy any unsaved edits before reopening the file. The editor accepts UTF-8 notes up to 4 MB. The preview supports headings, emphasis, code, bullets and wiki links.

Choose **Graph → Index all notes** to build local search, tags and links for cataloged Markdown files. This step leaves sources untouched. It skips files over 8 MiB, invalid UTF-8 and files that change during a batch. **Pause indexing** preserves committed batches. Restarting checks the catalog again and skips unchanged completed notes. Reopening Library at the vault root requests a background refresh if its catalog is over a day old. After external additions, choose **Library → Refresh**, wait for discovery to finish, then index again.

- **Folder overview** groups large branches. Links within a collapsed folder are hidden. The overview shows up to 900 entries per page and the 80 most common tags.
- **All files** plots individual Markdown notes, supported attachments and indexed tags. Search by path or #tag, use Enter or Shift-Enter to cycle through matches, then choose **Open**. Escape resets the search. Select **Refresh links** for an updated snapshot during indexing. An isolated dot may still be awaiting indexing. Filters can hide unlinked files or show unresolved targets.
- **Local preview** follows up to four link steps and shows up to 160 nodes. For each indexed note it considers up to 22 outgoing targets, 20 backlinks and five tags. Ambiguous bare names may require a vault-relative link.
- **Tags** groups indexed notes by exact tag. Standard note search returns up to 60 results.

## Model connections

Choose **Connections**, choose a provider, confirm the model ID, then **Save connection** and **Test connection**. The test sends a short synthetic request. Available models and credits depend on your provider. Saved API keys are kept in macOS Keychain by vault, provider and endpoint. Disconnect deletes the current endpoint’s key. Switching providers disables automatic suggestions.

- **ChatGPT via Codex** uses the installed Codex CLI and its own ChatGPT login. If needed, run `codex login` in Terminal. Choose a compatible model or leave the model field empty for the CLI default. Calls use a temporary working directory and an ephemeral read-only session. They count against your plan.
- **NVIDIA**, **OpenAI**, **Claude** and **OpenRouter** use API keys. For a Claude subscription, use the Organizer MCP tools from Claude Code. Direct Claude requests require an Anthropic API key.
- **Ollama** and **LM Studio** expect a running local server with a loaded model. **Custom** accepts an OpenAI-compatible base URL over HTTPS or loopback HTTP. Use a trusted endpoint. Never include a secret in the URL.

**Ask AI** sends the question and up to 16,000 characters of the current editor text, including unsaved edits, only after confirmation. Basic redaction cannot catch every sensitive detail. Responses and the search index are cached locally in desktop.sqlite. Automatic suggestions are a separate switch and may consume many requests on a large first scan.

## Folder sync

Choose a vault subfolder and a different folder outside the vault and watched sources. Preview changes before the first sync. **Export** writes to the second folder. **Import** writes to the vault. Only visible Markdown files up to 16 MB each are supported. Attachments and settings stay local. The other folder can be an existing cloud drive mount if it is outside protected paths. The app does not operate a cloud service. Both copies remain untouched on conflicting edits or one-sided deletions. Compare them in Finder, make their contents agree, then preview again. The sync pair is saved after a successful run. Enable daily organization and the separate sync switch for unattended operation. Undo pauses automatic sync.

## Agent access

Open **Agents** and choose an existing vault subfolder. Copy the MCP JSON into a compatible client or use the provided Codex or Claude Code registration command. Restart the client to discover the local stdio server. All local clients configured with this server share the same folder scope. A client may send note contents to its own provider. Switch access off in Organizer to revoke subsequent calls.

The server supports `list_notes`, `search_notes`, `read_note`, `trace_links` and `propose_note`. Paths are relative to the shared folder. Agents can submit new notes for approval. The app only writes a proposal to the vault when you accept it. Refresh the Agents view to see the queue. The server exposes no delete, overwrite, synchronization, credential or shell tools.

## Coverage

- Reads the vault’s 01 Inbox and optionally the top level of Downloads. **Auto File** separately opts in to moving eligible Markdown from `01 Inbox/Auto File`. Daily runs also refresh the vault index. Only the active vault runs in the menu bar. The last vault for which you enabled daily filing is the login target. Only direct children of sources outside the vault qualify for automatic filing. Nested files, existing vault inputs, ambiguous matches, exact duplicates and weak OCR wait for review.
- Skips protected paths, 09 Private, 99 Archive, hidden entries, symlinks, bundles, common project directories, temporary downloads, empty files and files modified within the last minute. Cross-volume moves are refused. A changed source triggers a new read on the next scan.
- Apple Vision recognizes text and suggests visual labels for common images. PDFKit reads each page, with Vision used on pages having fewer than 40 characters of selectable text. Mixed pages may omit text embedded in illustrations. OCR can miss handwriting, small text and unfamiliar languages. A media read times out after 15 minutes and goes to review.
- Reads UTF-8 text up to 64 MiB and extracts DOCX body text. Automatic segmentation is limited to 2 million characters and 40 sections. Other formats can use name or type rules. No audio or video transcription.
- Local rules use content, names and file types. Earlier category decisions can suggest similar files. Optional AI requires a configured provider and an explicit switch. It sends up to 1,200 characters of partially redacted text, which can include OCR. Leave it off for local-only processing.
- **Graph tools** indexes Markdown separately on request. It checks wiki paths against unique filenames within the indexed notes. Inspect each suggested replacement. **Add graph colors** merges eight tag groups. Close Obsidian before changing its graph settings. **Personal brand** builds a home with seven guides and up to 40 linked suggestions from the index. Keep personal edits outside the generated block in the home note.
- **History** undoes the most recent app changes first. A conflicting path or changed file stops undo. Preserve your edits before resolving a conflict. Scan again after undo. Undo does not erase learned choices or preferences.

## Local installation

Run `macos/install.sh` after installing the CLI with uv. Requires macOS 13+, Swift and the existing organizer Python environment. Set ORGANIZER_PYTHON to its absolute interpreter path if installed elsewhere. The installer bundles the uv standalone interpreter and standard library, so running the installed app does not depend on the editable CLI checkout. The build targets this Mac and uses a local ad hoc signature. Quit the running app before rebuilding.

The app keeps an index, topic suggestions, review text for splits and preferences in a per-vault directory under `~/.config/organizer/vaults` by default. Each directory includes its own recovery copies and manifests in `runs`. Treat them as private. The login item is ~/Library/LaunchAgents/local.organizer.daily.plist. Switch daily mode off before uninstalling.

Run `python3 tests/desktop_smoke.py ~/Applications/Organizer.app` for a disposable end-to-end check. An optional second argument accepts a PNG containing two clear lines, “Personal branding and creator identity” and “Robotics and servo motor”, to exercise real Vision OCR.

Run `python3 tests/workspace_smoke.py ~/Applications/Organizer.app` to exercise workspace, MCP, conflict handling and offline provider fixtures.

Run `python3 tests/vault_smoke.py ~/Applications/Organizer.app` for the multi-vault worker and scoped MCP check.

Run `python3 tests/deep_smoke.py ~/Applications/Organizer.app` for recursive browsing and organization tests. Pass the same optional PNG fixture to include Vision and attachment tests. Model responses use offline fixtures.
