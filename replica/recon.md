# Vesper desktop workflow
Reference inventory from https://obsidian.md/help/plugins and https://obsidian.md/help/links

Explorer → select a file → read or edit → save Markdown. Follow a wiki link to revisit a note or create one. Inbound links, headings and tags provide alternate routes. The graph displays notes as nodes and resolved links as edges. The vault is a directory tree. Browser state stores preferences and bookmarks. No original app code or private vault contents are needed.

## Hybrid update, 24 December 2026
Used the REA workflow from https://github.com/Stardust-2026/rea-skill at commit 1ada3022ccde1acf3ff687e1ba49f8a669d45781. Installed the instructions and references under .opencode/skills/rea. No decompilers or external analysis servers used.

Observed package metadata on macOS 15.8 identifies Obsidian 1.13.7 (Electron resources) and Notes 4.12.7 (native app). Mac UI access failed. Live visual comparison and parity with private notes remain unknown. No vault migration or access to Notes data.

The reference workflows for sorting, pins and filters come from https://support.apple.com/guide/notes/apdb54e469b6/mac and https://support.apple.com/guide/notes/apd58edc7964/mac. The in-app Notes library and Files tree are alternate ways to browse the same Vesper vault. The AI review panel is an original addition.

Acceptance checks cover note navigation, editing, checklist updates, graph, marks and file operations. Run npm run build followed by npm test. Manual comparison on Mac remains outstanding.
