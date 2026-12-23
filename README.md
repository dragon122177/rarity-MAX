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
- When the manager selects multiple card-only modules, run `compose-cards` with a trusted local request; the composer resolves last enabled mod priority only for the same card and leaves unrelated decks untouched. An unselected card/mod has no generated output; manager owns baseline restoration, current region/Atlas mapping and commit. **The manager now recognizes card-only native recipe modules as pending requests; actual native transaction integration awaits a verified card-binding adapter.**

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
- At the earlier 0.1.1 baseline only the Manager contract was provided. Per-card actual animated shaders, verified current card catalog and automatic Manager integration require further game evidence. Verification: eleven Python unit tests passed, including read-only Studio database fixture, search, three independent decks, same-card priority and disable, card-only export and refusal to stage unresolved native intents; Python syntax checks passed. The actual Upgraded Finish fixture was inspected (585 textures and unique glossy, royal and millennium slots). The All Royal fixture was read (615 Texture2D records and no unambiguous native style slots). A test-only diamond treatment was serialized into an isolated copy of its CardHoloR03 texture, reopened and checked against the modified object bytes, with source SHA-256 unchanged and an output receipt generated. This is a serialization test, not a card-binding or game-rendering test. No Windows build or game test has been performed here.

## Dependencies
UnityPy (MIT), Pillow (HPND), PyInstaller (GPL with bootloader exception); see their accompanying license files and upstream terms before redistributing. This project uses them through their public Python APIs.


## 0.1.1 — Native request interchange (schema 2)

The Card assignments tab defaults to Native and Normal as the **original** finish to replace. Choose Glossy, Royal, Millennium, or All instead. Multiple rows for one art ID may target different original finishes. The catalog row ID is the artwork identity (including alternate arts), not a rarity field; the optional user art ID and bundle codes are advisory hints. No installed artwork mod is required.

Exporting native assignments produces a v2 card-only `.vcvhrare` JSON module with explicit `originalRarity`, chosen presets, custom foil images and shader property intent. Only selected rows and their referenced presets are exported. No game bundles, offsets, Path IDs, live paths or account data are included. A legacy v1 native row without an explicit original finish must be selected again and exported as v2; v1 static recipes remain available only through the explicit legacy staging route, not the native patch route. Native requests cannot be mixed with static ones in an export. The optional `textureProperty` identifies a requested material property, not a verified game binding. Native animations depend on actual game shader support; previews are still static approximations.

The Manager recognizes v1/v2 modules, preserves sources and choices, and reviews first-enabled package priority on the exact catalog art ID + original finish. All expands to the four requested slots; Millennium availability is still unknown until runtime evidence exists. Pending, legacy, changed and shadowed requests are reported separately from ordinary mods. **No native write path exists yet**, so no false transaction receipts, shared/global writes, static substitution or artwork alterations are produced for them. This does not demonstrate native animated per-card compatibility.

### Evidence needed to finish the native adapter

Run BUILD.bat, then drag clean files onto NATIVE_EVIDENCE.bat (or use `RarityMAX.exe native-evidence <file> ... --output report.json`).
Start with the current untouched `masterduel_Data/data.unity3d` and two distinct original artwork bundles for known cards from the current catalog. Obtain their exact eight-hex coordinates from catalog search; look in the selected profile's `LocalData/0000/<prefix>/<code>` and in `masterduel_Data/StreamingAssets/AssetBundle/<prefix>/<code>` if present. Include both when both exist. Do not use modified artwork as an original baseline. If available, include the corresponding original Overframe artwork bundle and the current original Atlas registry bundle, using the manager's verified coordinate, not a guessed path ID. File layout may vary by installation.

The local report contains object types, names, material property names, PPtr field paths and current object/reference coordinates, not texture pixels or shader bytecode. Send the report first; keep original game assets out of both repositories. If no card-specific binding is serialized, the evidence may establish that offline per-card native reassignment is infeasible without a prohibited runtime change. A true adapter would need an independently verified card-and-finish-specific reference, shared-use isolation, actual shader serialization, and current-baseline managed transaction tests.

The source-level Python regression suite and syntax review were run; Windows build, Unity evidence collection on the current original files, Manager C# compilation and in-game rendering are not verified in this environment.


### Explicit shared modules and priority (current source)

The Global finishes tab now exports a separate `.vcvhrare` v2 module with `scope: "global"`, only the selected `global` rules and referenced presets, and no card rows or artwork dependency. An individual module still uses `scope: "cards"`. The Manager's existing library order is authoritative (top/first enabled wins). A higher explicit card+slot rule is an exception to a lower global slot rule; a higher global rule shadows lower card and global rules for that slot. Other slots remain independent. The Manager displays this desired state before patching ordinary artwork; no native installation is claimed.

For explicit global-only local staging, use `RarityMAX.exe compose-global --request request.json --output new-directory`. Trusted request: `{"version":1,"profiles":["A.vcvhrare","B.vcvhrare"],"source":"C:/clean/data.unity3d"}` (highest priority first). This calls the existing format-aware staged composer on one clean current bundle, not the live game. It refuses card modules rather than silently treating them as global. Missing or ambiguous native materials/properties and conflicting shared texture edits still fail closed. The Windows UnityPy write path was not run here.

### Current original-file evidence (Unity 6000.3.18f1)

Read-only inspection successfully decompressed the supplied original UnityFS and parsed its serialized object tables. The clean resources asset includes unique NormalStyle, ShineStyle and RoyalStyle materials, with distinct normal/shine/royal shaders; also MangaShineStyle and MangaRoyalStyle share the corresponding shine/royal shaders. No Material named MillenniumStyle or MilleniumStyle was found; do not equate Manga with Millennium. A CardPictureSetting MonoBehaviour has a contiguous observed reference sequence to the five named style materials. The separately named CardFinishSetting ScriptableObject has a 68-byte serialized record, with 16 remaining bytes after the standard object name; four observed little-endian words are 1,0,0,0. This is not a verified field schema or card-specific binding. Both settings' type trees are stripped. The resource table names the card-finish setting and the three shared shaders.

The ordinary artwork example contains precisely an AssetBundle and Texture2D for art ID 16528, with no Material or Shader. An independently checked VFrame F001 contains eleven 704x1024 PNG canvases with matching payload digests and explicit self-registration identifiers; no shader instructions. The clean of_card_asset TextAsset is a 276-byte art-pair registry, separate from shared material settings. Its existence does not establish per-card finish selection. The distinct card_rarity_asset table is not a verified rendering assignment.

These findings support separate art, registration and finish domains. They do not prove an offline per-card override. Next evidence: the unmodified IL2CPP metadata file (typically masterduel_Data/il2cpp_data/Metadata/global-metadata.dat) to recover actual field names and types of CardPictureSetting/CardFinishSetting; only if necessary inspect the corresponding original GameAssembly.dll offline. No code or anti-cheat changes, runtime injection or account manipulation.


### Native finish library — schema 3

The supplied original IL2CPP metadata (v39) identifies `YgomGame.Card.FinishType` values Normal, Shine, Royal, Shine_Manga, Royal_Manga, SP1, SP2 and SP3. The first five correspond to the five observed material fields in CardPictureSetting (including the two Manga materials); SP1–SP3 do not have demonstrated corresponding material slots in that setting. The clean bundle contains no named Millennium material. Do not label any of SP1–SP3 as Millennium without new evidence. Collection rarity (N/R/SR/UR) is a separate concept.

Read native source now imports the five named material bases when present, and reports missing/unreadable slots; it scans the material objects once. Imported editable floats/RGBA and a list of native texture-property names are available without extracting game textures or shader bytecode into modules. Alternatively run BUILD.bat, then drag a clean current data.unity3d onto EXTRACT_NATIVE.bat (or use `RarityMAX.exe extract-native "C:/clean/data.unity3d" --output native-finishes.json`). Open the resulting editable profile. No live game file is touched.

V3 modules additionally allow manga-glossy and manga-royal, both as independent original slots and as material bases. The new all-native selector requests every supported named slot (including optional Millennium; availability must be checked before writing), not SP1–SP3. Legacy all retains exactly Normal, Glossy, Royal and Millennium even when re-exported as V3. V2 stays readable and keeps its former meaning. Explicit global modules select named slots; the editor's All Royal shortcut uses slots found in the loaded clean source, or the five observed standard/Manga slots when no source is loaded. The native library is local; exports remain recipes only.

Metadata also confirms CardFinishSetting.cardFinishData, a CardFinishData record with cardid, finishid and finishtype; GetCardFinishData takes cardid and finishid. CardMaterialManager.GetCardMaterial takes cardid, finishId and isforui; UI and mesh renderer entry points also take both card and finish IDs. CardPictureSetting.GetCardMaterial takes finishType. This confirms a card/finish-specific lookup interface, but metadata has declarations only, not method bodies. The original serialized CardFinishSetting looks consistent with one all-zero row, not an established active override. It remains unverified whether the lookup controls routing of original regular copies, how unknown special types are resolved, whether arbitrary independent materials are supported, and whether UI/duel use identical logic. Next exact evidence: matching clean GameAssembly.dll from the Master Duel installation root, for offline static analysis only. No executable modifications, injection, anti-cheat changes, or account changes. Do not write the table or claim per-card/global Manager installation until verified.

Python source regression: 15 passing tests; C# source regressions added, local Windows compilation/test and real-game rendering pending.
