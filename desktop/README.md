# Notar for macOS

This Intel build uses AppKit, WebKit and a bundled local Python worker. Its primary workspace shares the React components and styling of the localhost version. No Node server is needed to run the app.

## Start writing

Open Notar.app from the project folder. At first launch Notar opens the Vesper Vault folder when it sits beside the app. Subsequent launches prefer the last selected vault. The browser and Mac app edit the same Markdown files when that vault is active. Avoid editing the same note in both at once.

Use Switch vault near the bottom of the left rail to create a vault or choose an existing folder. The main editor loads up to 4 MB per Markdown file and 32 MB in total. Files outside that limit can be browsed in File library. Private and archive folders are excluded from the editor snapshot. No migration runs automatically.

Use Compose to create a note and Edit to change it. Edits save automatically. The split icon in edit mode opens a live preview. Local recovery holds one pending draft per vault when WebKit storage is available. Wait for Saved before quitting.

| Shortcut | Action |
| --- | --- |
| ⌘N | New note |
| ⌘S | Flush edits to disk |
| ⌘J | Quick capture |
| ⌘K or ⌘O | Open note |
| ⌘E | Switch between editing and reading |
| ⌘P | Command palette |
| ⌃⌘S | Toggle sidebar |

Use the command palette for Review, History, AI connections, Agents, Folder sync and Automation. Back to notes returns from the tools view.

## Organize deliberately

Use Index all notes for full-text search and graph discovery. Open Organize vault, choose a folder and analyze locally. Inspect suggested folders, tags and split sections before applying changes. History can undo eligible runs, with safeguards against conflicting edits. Leave automatic filing and folder sync disabled until you have reviewed the proposed changes.

Calendar access is optional and reads events for the selected day. Capture accepts typed text, Mac dictation and supported Wispr exports. Live meeting recording and transcription are outside this build.

Provider keys are configured under Connections. Sending a note for analysis shares content with the selected provider. Review the scope before confirming. Agent access is limited to a chosen folder and proposed notes require review. Keep external integrations disabled unless needed.

## Engineering

Run ./release.sh from this directory on the build Mac for a new local release. The packaging script uses Swift, the existing uv Organizer interpreter and Pillow. The resulting app bundles its interpreter. Run ./verify.sh for offline integration checks in disposable vaults and node tests/interface.cjs for packaged UI checks. Local ad hoc signing is for development. Public distribution requires Developer ID signing, notarization and acceptance testing on clean machines.
