# VCVH Rarity MAX · 0.1.1

Windows desktop finish designer and headless UnityFS staging engine for local cosmetic experimentation.

## Build on Windows
Clone this repository, install **Python 3.12 x64** with the Python launcher, and double-click **BUILD.bat**. It creates a virtual environment, installs dependencies, runs small unit tests and builds `dist\RarityMAX.exe`. No game assets or external mod files are distributed. No game execution, DLL injection, account editing, or anti-cheat modification.

## Workflows
- Open the current clean `masterduel_Data/data.unity3d` via **Read native source**. Exact unique NormalStyle, ShineStyle, RoyalStyle/SecretStyle and MilleniumStyle/MillenniumStyle in resources.assets are discovered; available shader floats and colors are imported.
- Duplicate a finish, edit pattern, palette, strength, optional PNG/WebP foil texture and native material property values. Load your own artwork for a static preview. Save the preset and profile.
- Assign a finish to an explicit card/art ID (optional Mod Manager mod ID). The same profile can include cards without artwork mods. Independent individual finishes use a **baked static texture treatment** on the exact card bundle provided by the manager. Alpha and dimensions are preserved. They are NOT native animated per-card Royal/Ghost; native-only presets are rejected for individual textures. Use Royal-inspired (static), Ghost, Diamond etc. for this route.
- Global finishes instead take the current native shader/material from its source slot and apply compatible property edits. All Royal maps every native slot to Royal. A custom global pattern changes the referenced holographic texture; shared references may affect other slots. Global native effect is not a per-card assignment.
- For a local manual test, select an assignment and **Map selected card bundle**, choose its exact texture, save the profile, and **Export local staging plan**. Then select the exported plan using Stage patch plan.
- The manager passes clean/current bundle inputs or current winning mod artwork templates, exact texture name and optional serialized asset file name. It must stage the artwork/overframe first, then run Rarity MAX once, then commit the staged outputs using its own transaction and Atlas registration. The tool does not change the Atlas or invent card IDs. No guessing mappings.

## 0.1.1 — Card catalog and modular deck exports
- Open **Studio catalog**, selecting the same local Artistic Studio `database.db` (optional `user.db`). It is opened read-only; nothing is copied or migrated. The live 250 ms search supports names, ID/art ID, description, exact eight-digit and partial 3–7 hex codes, pasted paths, favorites and Overframes. Without user.db the user-state filters are unavailable. The catalog's verified bundle coordinate is an identity hint, not proof of current installation or region.
- Select several cards in the search results, choose a finish and route, and click Assign selected cards. Optional mod links are explicit; independent cards need no Overframe or installed mod. **Export rarity mod** emits only highlighted assignment rows (or all assigned rows after confirmation), their referenced presets and no global changes. It does not export game assets, source paths or the catalog. The module is a `.vcvhrare` JSON file. Use New to begin the next deck.
- **Import Unity finish reference** reads native property values from an extracted reference bundle without selecting it as the active clean game source. Upgraded Finish 5.0.0 had ShineStyle (36 floats, 12 colors), RoyalStyle (43 floats, 13 colors) and MilleniumStyle (43 floats, 13 colors), with Royal and Millennium sharing the same shader. Its README instructs replacement of the complete Unity file; no per-card native binding was established. It is a reference, not a clean baseline.
- Native mode in a card assignment is a requested finish only. It explicitly fails in the staging engine rather than falling back to global Unity edits; the known static mode can be staged on exact selected/winning artwork bundles. Native textures are not copied out of third-party references or distributed with this project.
- When the manager selects multiple card-only modules, run `compose-cards` with a trusted local request; the composer resolves last enabled mod priority only for the same card and leaves unrelated decks untouched. An unselected card/mod has no generated output; manager owns baseline restoration, current region/Atlas mapping and commit. **The manager repository still requires an explicit importer/transaction integration.**

## CLI / Mod Manager contract
```bat
RarityMAX.exe inspect "C:\Game\masterduel_Data\data.unity3d" --output native.json
RarityMAX.exe new-profile --output finishes.vcvhrare
RarityMAX.exe catalog-search --database "C:\\Studio\\database.db" --query Stardust --output matches.json
RarityMAX.exe export-mod --profile finishes.vcvhrare --name "Deck Ghost" --output ghost.vcvhrare
RarityMAX.exe compose-cards --request request.json --output C:\\Scratch\\rarity-output
RarityMAX.exe compose --plan plan.json --output C:\Scratch\new-rarity-output
```
For `compose-cards`, the trusted request is `{ "version":1, "profiles":["C:/Mods/ghost.vcvhrare","C:/Mods/hero.vcvhrare"], "activeMods":[], "winners":[{"cardId":"1234","bundle":"abcd1234","source":"C:/Scratch/current-winner","texture":"EXACT_TEXTURE_NAME","asset":"CAB-EXACT_SERIALIZED_FILE"}] }`. A changed code is accepted only with explicit `verifiedCurrentIdentity:true` from the trusted manager; profiles do not establish authority or canonical mappings. This endpoint rejects any global edit or unresolved native intent. It resolves only selected card IDs and checks profile revisions during planning/loading. Canonical output codes are staged, not installed.

The output directory must not exist. Input bundles are read only. Profiles are data-only JSON and contain no source paths. The trusted manager constructs a separate local plan:
```json
{
  "version": 1,
  "profiles": ["C:/Profiles/finishes.vcvhrare"],
  "activeMods": ["stardust-vframe", "hero-overframe"],
  "unity": {"source": "C:/Scratch/current-clean-data.unity3d", "output": "data.unity3d"},
  "cards": [
    {"cardId": "stardust-art-id", "source": "C:/Scratch/winning-card-bundle", "output": "card-one", "texture": "EXACT_TEXTURE_NAME", "asset": "CAB-EXACT_SERIALIZED_FILE"}
  ]
}
```
IDs and names above are placeholders, not verified Master Duel identifiers. Each active assigned card ID must have exactly one mapping; independent output names are flat names. Omit the unity entry if there are no global edits. Later profiles win over earlier profiles, and later assignments in the same profile win for the same card if their optional mod ID is active. With each installation, reconstruct output from the current clean native bundle and the current selected winning artwork base, never from previous Rarity MAX outputs. Preserve the original backup/absence in the manager. A successful receipt contains source/output SHA-256 and changed objects. Reopen verification checks their serialized bytes; it does not establish in-game rendering. Failed composition publishes no staged result. Target game paths must be resolved and validated by the manager, not by these profiles.
 
## Evidence and limits
- Supplied Ghost manual edits six float properties of ShineStyle and replaces CardHoloR03. Its old export has different path IDs than the newer SecretStyle dump; offsets and path IDs must not be hardcoded. Ghost preset reuses these six numeric parameter values where compatible; the artist can provide their own foil instead of the generated pattern.
- The supplied All Royal 2.7.0 archive contains a 336,238,492-byte UnityFS (Unity 6000.0.61f1). Inspection found three resources.assets materials named RoyalStyle (path IDs 7, 8, 9), all using the same Shader path ID 1725. It also contains shader resource names normalstyle, shinestyle, royalstyle. This strongly suggests replacement of shared materials, not a per-card finish registry. A clean bundle was not supplied; definitive original-vs-mod binary comparison and per-card native binding remain pending. The modified All Royal file is intentionally not a valid clean source: ambiguous native names stop a global patch.
- Game updates can change names, serialized layout, shader fields, or reference structure. The tool resolves current material/texture names and saves with a format-aware engine, rather than distributing old full game bundles or patching fixed binary offsets. Missing/ambiguous material/property structure fails closed; infinite future compatibility is impossible to promise.
- Manager contract provided, but Mod Manager itself is not modified. Per-card actual animated shaders, verified current card catalog and automatic Manager integration require further game evidence. Verification: eleven Python unit tests passed, including read-only Studio database fixture, search, three independent decks, same-card priority and disable, card-only export and refusal to stage unresolved native intents; Python syntax checks passed. The actual Upgraded Finish fixture was inspected (585 textures and unique glossy, royal and millennium slots). The All Royal fixture was read (615 Texture2D records and no unambiguous native style slots). A test-only diamond treatment was serialized into an isolated copy of its CardHoloR03 texture, reopened and checked against the modified object bytes, with source SHA-256 unchanged and an output receipt generated. This is a serialization test, not a card-binding or game-rendering test. No Windows build or game test has been performed here.

## Dependencies
UnityPy (MIT), Pillow (HPND), PyInstaller (GPL with bootloader exception); see their accompanying license files and upstream terms before redistributing. This project uses them through their public Python APIs.
