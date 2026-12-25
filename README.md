# Notar

A single-user, local Markdown organizer. Use Node 22.12 or newer. Run `npm ci` on a fresh checkout, then `npm start` and open http://127.0.0.1:4318. On macOS double-click **Launch Notar.command** after setup.

The first launch copies the starter pages into **Vesper Vault** next to the server. This folder holds your notes. Back it up independently. Trashed files are recoverable from its hidden .trash directory. Browser storage holds bookmarks and theme. Reload to see external changes. Work in one window at a time. If saving fails, copy unsaved edits elsewhere before reloading.

Double-click the page or use Cmd/Ctrl E to edit. Cmd/Ctrl K opens the switcher, P opens commands and N creates a note. Right-click a folder to create a note there. Use an existing folder path such as Projects/Research to move a note. Update links manually after moving or renaming. Choose unique note names to avoid ambiguous links.

This first version loads Markdown into memory. It does not implement Obsidian plugins, Canvas, Bases, cloud sync, embedded media, or full Markdown dialect compatibility. The graph arranges connected notes radially and the sidebar shows up to six neighbors.

Run `npm run build && npm test` to check the compiled interface and isolated vault operations.

## Notes library and local AI

Use the notebook icon to switch to the folder and preview columns. The folder icon returns to the Markdown file tree. Pinned notes also appear in Bookmarks. Flagged notes contain #important or #follow-up. Open tasks looks for unchecked Markdown tasks.

Choose **Organize with AI** on a note to review a folder, tags and marks. A local nearest-neighbor classifier compares word frequencies with notes in your current vault. It proposes a folder and tags from similar notes, with keyword suggestions when there is little evidence. Urgency words and task boxes use simple rules. No model download, paid API, or cloud upload is involved. Verify suggestions, especially in small vaults. Apply changes moves the file if needed and writes selected tags. Folder changes and tag writes happen separately.

## Tags, sorting and optional providers

Choose **Add tags** from the note toolbar. Type multiple labels separated by spaces or commas. Use a slash for nested tags such as technology/ai. In the Notes sidebar, choosing a parent includes its children. The menu below Search notes sorts by latest or oldest edit, title in either direction, folder, or number of tags. Pinned notes stay first.

Settings → AI providers starts offline. Choose a provider, enter the model ID and session key, then use Test connection and activate the provider. Testing sends a short prompt with no note content. Provider billing may apply. The key is held in memory for this tab and passed through the loopback server on requests. Reload to clear it. No credentials are included with the app.

In Organize with AI, open the preview, review or shorten the excerpt, optionally include folder names and choose Send. The preview is limited to the first 24,000 characters and up to 100 folder names. Basic masking is incomplete. Never send secrets. Apply changes is separate from sending. Offline suggestions do not require a provider. Ollama and LM Studio use local ports 11434 and 1234 respectively. Check whether the chosen model server forwards requests.
