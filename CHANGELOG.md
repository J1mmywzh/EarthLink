# Changelog

## 1.1.0 — 2026-12-05

- **Cut height for Hide map underneath.** Each design set's Edit card has a slider and a box for how high above the set's lowest point the cut is taken (1 cm by default, up to the whole set). Every part of the set up to that height makes the cut-out, and the map inside it is removed from the ground to the sky. A building on pedestals or with a stepped plinth now cuts its whole plinth instead of only the feet, and map buildings and trees that stood inside the plinth no longer show through. The cut updates live as you drag, and the height is kept per set with the file.
- **Sending a model with large textures no longer freezes Rhino.** Rhino's glTF export re-saves every texture as a full-size PNG: a model with four 4K texture sets (colour, roughness, height) made a 326 MB file and held Rhino for about 16 minutes. EarthLink now sends copies of the textures at most 1024 pixels a side, kept in a `textures` cache in EarthLink's data folder and remade when a texture file changes. The same scene now exports in seconds at a fraction of the size, and the viewer loads it quickly. Your texture files and materials are not changed. Sets sent before this version are sent once more.

## 1.0.0 — 2026-11-14

The first full release. It includes everything in the 0.2 previews, and adds the following.

**Surroundings to Rhino**
- Roads are sorted onto the layers Major roads, Minor roads and Paths. Railways and water get layers of their own.
- Road geometry: tick any of **Centerlines**, **Outlines** (road edges, joined where roads meet) and **Surfaces** (meshes on the ground). Each goes on its own sublayer.
- Outlines and surfaces use each road's recorded width, or the usual width for its kind. Bridges stay level.
- **Parcels**: lot lines from New York State's public tax parcels (38 counties and New York City), named with their address. Owners are never fetched. Off until ticked.
- Lakes larger than the area are fetched whole and cut at the rectangle. Lines follow the ground between their points.
- A simpler panel:
  - The contour interval and the **Default building height** show only when their layer is on.
  - The storey height setting is gone (3.2 m a storey).
  - The time left shows beside the progress bar.
  - Your choices are remembered.
- The rectangle is two clicks, one corner and then the opposite one. Dragging still works with a mouse.

**Placing a model**
- `SendToEarth` asks for a base point, as a block does (Enter: bottom centre of the selection). The viewer then opens on search, and the base point goes where you click.
- Later sets from the same file keep their position relative to the first.
- The ground height is kept with the place it was measured at. When the site moves in Rhino, the ground is measured again, so the model never ends up under the map.

**Navigation**
- Trackpad strokes that end at speed come to rest smoothly instead of stopping dead, and the next stroke blends in.
- Tilting no longer swings the view in and out after a search or a saved view.
- Zoom is faster and pan a little slower.
- From space, the background is black with stars. Two fingers turn the globe north-up, and tilting is limited so the planet stays on screen.

**Other**
- The map's credits sit on one line, all the same height.
- **EarthLink Dev**, a second plugin with `Dev` commands, runs a source checkout beside the release for trying changes (see DEVELOPMENT.md).

## 0.2.0-beta.12 — preview, 2026-11-14
- **Turning and tilting**: the view turns around what you are looking at, as in beta.9: the turning point keeps the distance you last focused on (Rhino's camera target) and no longer jumps to ground far behind your model, to the horizon, or to map detail that has not loaded yet. That jump made the scene swing in and out while tilting.
- **Coming to rest**: after two fingers lift, the system's glide now runs its whole length (beta.10 cut it short, so a turn stopped abruptly); only a long flick counts for a little less. Moving fingers always count in full. A pinch or a wheel zoom is released more slowly instead of stopping dead.
- **Near the ground**: a tilt that reaches the ground stays there for the rest of the gesture instead of following every bump while you turn. The camera passes through trees, poles and the like when it comes down onto them (a tilt used to stop in mid-air above a tree); ground and broad roofs still carry it.
- **Placing a file for the first time**: the model you are placing is shown on the spot you click, its bottom centre on the blue dot. Before, the sets of the file shown last stood in for it (a white box beside the dot).
- Feedback: Screenshot and System details sit side by side, with the preview underneath.

## 0.2.0-beta.11 — preview, 2026-11-14
- **Shadows from Rhino's lights**: the two brightest point lights or spotlights cast shadows from your model and the map, so a lamp in a room no longer lights the ground outside the wall. The Shadows switch turns them off with the sun's.
- **Map connection**: a guided dialog with links to Cesium ion's sign-up and token pages; a pasted token is checked at once. Reopen it under Site > Map connection or with EarthLinkSettings > ConnectMap. A map that does not open offers "Connect map" instead of a grey globe.
- **Surroundings to Rhino**: contour lines at your interval (every fifth on its own layer), the height for buildings without one, the storey height, and OpenStreetMap's tags as user text.
- Safari: a trackpad pinch zooms the map. Ctrl + mouse wheel steps like the wheel (it jumped by 2x). On a Mac, **Scroll: Rotates / Zooms** in the compass panel is for a Magic Mouse or a smooth-scrolling mouse, which a web page cannot tell from the trackpad.
- The dot beside the file's name is green only while Rhino itself is running the link (amber: the viewer is open but Rhino is not linked). EarthLinkViewer does not open a second tab when the viewer is already open; SendToEarth reopens a closed one.
- A copy of a file (Save As, or a duplicate opened beside the original) becomes a project of its own and takes the original's views and camera with it; the two no longer overwrite each other's views and sets. A renamed or moved file stays the same project.
- A Live set follows a material edited in place, a layer's colour or material, and an object moved to another layer (it followed geometry only). A large Live set is checked less often, so watching it takes at most about a twentieth of Rhino's time.
- Hidden objects and objects on layers that are off are no longer exported; hide or show them and a Live set follows. A Live set with everything hidden is no longer drawn.
- A new Rhino file keeps the viewer's sunlight on: Rhino's Sun is off by default and used to switch it off on connecting. A Sun that is on in Rhino still sets the viewer's date and time. Changing the time in the viewer does not switch Rhino's Sun on.
- The viewer draws when something changes instead of continuously, which leaves the graphics card to Rhino while you model.
- A site is picked on the map itself, not on your model standing on it. Enter on a focused Cancel no longer confirms.
- Surroundings: an import Rhino did not pick up in time is withdrawn (it used to arrive later, beside the next one), and a large import is no longer reported as unanswered while Rhino is adding it. Contours over very steep ground use every second, third... of your interval.
- Server: set names with accents or non-Latin letters load; file replacement is retried on Windows; a Surroundings import started twice runs once and gives up with a message when Rhino does not answer.

## 0.2.0-beta.10 — preview, 2026-11-13
New
- **Lights from Rhino.** The model's point, spot, directional, rectangular and linear lights light the model and the map, as Rhino's Rendered mode draws them (measured there): colour x intensity x the angle to the surface, Rhino's fall-off, a spotlight's cone and hot spot (its edge softened, and strong light levelling off instead of clipping, so a lamp does not read as a white disc), rectangular and linear lights as a point at their centre. Changing a light in Rhino updates the viewer within a second without a resend; a light follows its design set's placement and visibility. **Lights** in the Sun panel switches them off. They cast no shadows yet (Rhino's point, spot and directional lights do), and on the map a light without fall-off fades out one to two set-sizes away.
- **Surroundings to Rhino.** Drag a rectangle on the map (up to 3 km a side) and Rhino receives terrain, building solids and road centre lines for it on layer **EarthLink Context**, in place, as one Undo step. The data is open: OpenStreetMap and Terrain Tiles on AWS. Google's map cannot be exported under its terms and is not. Buildings without a height in OpenStreetMap are 7 m, on their own layer.
- **Send feedback.** A card with your comment, an optional screenshot and system details (no location) opens a filled-in GitHub issue or an email to rhinoearthlink@gmail.com. Nothing is sent until you submit or send it.

Placing
- A first SendToEarth with **PickOnMap** puts the bottom centre of what you sent on the spot you click, wherever the geometry is in the Rhino file. Before, the picked spot was Rhino's world origin, so a model drawn away from the origin landed away from the click. (It becomes the EarthAnchorPoint's model base point; one you set yourself is kept.)

Hide map underneath
- The map itself is reshaped as it is drawn: not drawn inside a set's base, and graded to the base's level within 3 m around it. The separate band is gone. That band was coloured by moving the real camera to a top-down view for an instant to photograph the ground: this was the jump when a model was first placed or the map was hidden, and the white patches were photographs taken before the map had loaded. Nothing moves the camera now, and switching the cut-out on costs about 50 ms.
- The cut-out returns after a set is moved (it stayed off in one case), and walking follows the graded ground.

Navigation
- Fixed the model rushing towards you and away while tilting or turning around it: when the exact centre of the view passed the model (through a gap, over a roof) the view turned about ground up to 300 m behind it. While the model reaches the middle of the view, the turning point now stays within the model. (beta.9 had a rule for this that an earlier beta.10 build dropped.)
- A pinch has to be meant: the small pinches a trackpad sends while two fingers scroll or rest, and the burst when they lift, no longer zoom.
- The compass opens a panel again: Heading, Tilt and Sensitivity, each dragged or typed, and North up. The Navigation section and the controls list are gone from the sidebar (the controls are in the README).
- A gesture does one thing from start to finish. macOS reports a pinch when two scrolling fingers drift apart; that pinch zoomed the view in the middle of a rotation. It is ignored unless it takes over.
- The point you rotate about stays the same from one rotation to the next, until you pan, zoom or fly. Before, it was chosen again on every gesture, so a tree passing through the centre of the view, or the model's depth against the ground behind it, made the scene swing differently each time.
- The glide macOS adds after your fingers lift is faded out, so a flick does not keep turning the view.
- Two-Point navigates like Perspective: tilting moves the camera around what you look at and shifts the lens, up to 65°. Before, tilt only shifted the lens, up to 80°, where the picture stretched into streaks.
- Rotating, tilting, panning and zooming are 19 % less sensitive than in beta.9 (two steps of 10 %). Walking, sprinting and flying are 25 % faster (4.4, 11.9 and 13.6 m/s; 27 m/s sprint-flying).
- Flying has no collision: it passes through buildings, trees, your model and the ground.
- A device guessed wrong from its first event (a trackpad step that looks like a wheel notch on a zoomed page) is corrected by the next events.

Views
- Fixed: a view saved in the viewer never reached Rhino. Creating a Perspective named view failed inside Rhino (a wrong call), which also paused all syncing after five tries. Views saved, updated, renamed or deleted in either app now change in the other, in all three projections, without touching the viewport you are working in.
- Named views are always shared; the switch (and EarthLinkSync's NamedViews option) is gone.
- Checked again in Rhino: a named view made in either app, and the followed viewport, show a set of test points at the same pixels in both (within 0.01 px at the same window shape) in Perspective, Two-Point and Parallel. When the two windows differ in shape, the height of the view is the same and the wider window shows more at the sides, as when a Rhino viewport is resized.

Light, sky and materials
- Time of day: the map turns warm with a low sun and dark blue at night under a dark sky with stars (the bright band at the horizon is gone), with a dim moonlight on the model, which takes the same tint. Cast shadows fade out as the sun reaches the horizon; before, a sun under the horizon drew streaks and stipple over a daytime map.
- No stars or dark sky by day when you look up.
- Materials are lit like Rhino's Rendered mode, measured on the same colour swatches in both: a sunlit white is white (it was grey), colours are as vivid as in Rhino, and shadows are as light as Rhino's.
- Glass, polycarbonate and any transparent material are see-through. Rhino writes them in a form real-time viewers ignore, so they showed as opaque blocks.
- Objects whose material has no render material (materials made by scripts and Grasshopper bakes) show that material, as Rhino's Rendered mode does. They showed in their layer colour, often black. Copies of one such material are drawn as one piece.
- Textures keep the object's box, planar or other mapping (it was dropped, so a mapped texture came out at the wrong size). Polished metal shows its colour instead of turning dark. Rhino sends each existing set once more by itself to pick these up.

Interface
- Less text: cards show their controls, and explanations are in the documentation. The tools are one column in order of use (sidebar, capture, sun, surroundings, measure, feedback) and can be folded away.
- Values can be typed as well as dragged: lens length (now in millimetres, 12 to 200 mm on the slider, like Rhino's), time of day, heading, tilt, sensitivity.
- **Surroundings to Rhino** shows a progress bar.
- The map's credits are smaller. They cannot be removed: Google's and Cesium's terms require them.
- **The file remembers**: each set's display and cut-out, the height offset, the sun, the lights switch and the last camera and lens are kept in the Rhino file. Open the file, run EarthLinkViewer, and it comes back as you left it; its sets are exported again by themselves.
- Delete is the leftmost action on a set and on a view, then edit.

Fixed on Windows
- The very first settings save could fail with "Permission denied" when Rhino and the viewer saved at the same moment.

## 0.2.0-beta.9 — preview, 2026-11-13
Navigation
- Fixed the camera jumping by itself: Cesium's own camera collision was still running under EarthLink's navigation and lifted the camera (by 89 m in one measured case) with no input. It is off; only EarthLink moves the camera.
- Fixed the snap when tilting while looking up at something (the camera jumped above the point it turns around; 7.6 m in one frame). Tilt now runs from straight down to straight up, as in Rhino.
- Rotation turns about the centre of the view at the depth you are looking at, like Rhino's camera target. When the centre of the view runs past the model to far ground or sky (shallow and Two-Point views), the pivot stays at the model's depth or the last focus, not 1 to 2 km away, so the model no longer swings off-screen. Pan speed uses the same depth.
- The camera passes through trees and buildings on the map. It rests only on a surface it descends onto from above, follows gently rising ground, and is never pushed up suddenly (the old rule popped the camera by metres and never let it back down).
- A wheel mouse on a Mac is recognised from its first slow notch (it zooms, as in Rhino). A Magic Mouse cannot be told from the trackpad by a web page.

Placing sets
- Placement is a live layer: the viewer applies each set's position and rotation itself. Dragging, nudging and rotating show at once and are saved automatically; nothing is exported again and the Apply button is gone. Before, every move made Rhino export the whole set again, and a second adjustment made before that finished was applied twice.
- The set card shows the total offset of the base centre and the total rotation. Rotation turns the set about the centre of its base.
- Dragging a set no longer rebuilds the map cut-out on every mouse movement (frames of 0.4 s); the cut-out pauses and returns when you stop. A drag near the horizon can no longer fling the set kilometres away.
- Site Location no longer rotates the model (that changed Rhino's north and sun); turn a set with Edit. The model stays at the new site while Rhino takes it over, at the right height, with no jump back.
- Changing only the site location exports nothing. Sets sent by earlier versions are sent once more automatically.
- Walking no longer ends when a ground-height sample arrives.

Interface
- Edit Set: type the East / North / Up offset and the rotation exactly (the twelve nudge buttons are gone); select a set's name to open it. New **Update when it changes in Rhino** switch (SendToEarth's Live option) and **Update now** button, so a set can be refreshed without Rhino's command line. Sets that update by themselves are marked Live in the list.
- Each sync switch sits with what it syncs: named views under Views, the viewport under Camera, the sun in the Sun panel.
- Site: one Height offset field replaces the four nudge buttons.
- Navigation panel: a Controls list for your platform (Mac or Windows).

## 0.2.0-beta.8 — preview, 2026-11-09
- **Hide map underneath** now has a clean edge and no black gap. The map is cut 0.4 m beyond a set's base, and a band redraws the map's ground from a top-down picture of it, from 3 m outside the base up to the base, then stretches its last pixels down or up to the base's own level. The cut's ragged edge is hidden, and where Google's ground is higher or lower than the model's the step is filled instead of showing black. The band follows the ground only (trees and buildings next to the cut are bridged), receives shadows, and is rebuilt when the cut changes or sharper map detail loads. It is a presentation fill, not survey data, and is left out of the model-only capture pass.

## 0.2.0-beta.6 — preview, 2026-11-09
- Areas of the map that stayed blurry at normal viewing distances (sharp only when zoomed right in) now load full detail. Google's map contains empty placeholder tiles; Cesium refused to swap a coarse tile for its sharper sub-tiles while one of those placeholders was still too small on screen to open. Placeholders are now always opened.

## 0.2.0-beta.5 — preview, 2026-11-09
- Blurry patches of the map that never sharpen are fixed. When a map tile request failed once (Wi-Fi drop, waking from sleep, a rate limit), Cesium never asked again, so that area stayed at its coarse overview until the page was reloaded. Failed tiles are now retried with a growing delay, at once when the connection or the tab comes back, and the map reconnects by itself if its session has expired.

## 0.2.0-beta.4 — preview, 2026-11-09
- Large models are fast in the viewer. Rhino's glTF writer makes one piece per Brep face (43,072 pieces for a 7,000-object building), and the browser drew each separately every frame (about 4 fps). Each export is now merged into one piece per material (39 for that building): under 4 ms per frame instead of about 240 ms, a file a third the size (63 MB → 19 MB), and faster loading. The shape, materials and the placement layer are unchanged. Resend each set once.
- **Hide map under model** works on large models. The outline used to be built by merging every triangle and timed out after 30 s; it is now painted on a fine grid and traced in about 0.1 s. Courtyards, separate buildings and concave corners are kept, and the outline is a handful of polygons (11 for that building), so the cut-out map stays fast too. Removed the two geometry libraries it needed.

## 0.2.0-beta.3 — preview, 2026-11-09
- Search: addresses that start with a house number ("180 Cayuga Park Lane") were mistaken for coordinates and never searched; suggestions now stay while you type on.
- Orbit and zoom about 10 % slower (trackpad, mouse and − / +).
- Opening the viewer after an update replaces a server left running by the previous version (it served a removed folder: "File not found").

## 0.2.0-beta.2 — preview, 2026-11-09
- Navigation rebuilt to follow Rhino 8 for Mac, with or without a model and at any scale: two fingers orbit about the point at the centre of the view, Shift pans with the ground following the fingers, pinch zooms toward the cursor; Parallel pans (Shift changes nothing). Mouse: right-drag, Shift/middle-drag, wheel, Ctrl + right-drag.
- No more roll, Earth flips, inverted pans or mouse/trackpad mix-ups: one input path (Cesium's own controls are off), gestures keep one mode through their momentum, per-frame easing, level horizon near straight-down views, camera kept above Google's mesh.
- Parallel views no longer show a black half or tile seams and no longer drift while panning; switching back to Perspective keeps the framing.
- One Sensitivity setting; the input-device selector is gone. Continuous hold-to-zoom on − / +. Compass shows north.
- Search bar (top left): suggestions refine as you type, recent searches, short place names, fly to your site.
- Walk works anywhere on the map, with or without a model, at 3.5 m/s (sprint 9.5 m/s), smooth at full frame rate; climbs 45 cm steps, follows stairs down, slides along walls. Replaced the physics library and map-contact modules (about 600 KB) with a small ray-probing walker.
- Surface picking for pivots, walking and placement uses CPU ray tests on your exported mesh and Google's tiles, independent of the GPU depth buffer.
- Removed self-shadow stripes on Google's mesh that shimmered while moving.
- Placing a design set (drag, nudge, rotate, **Apply**) no longer moves Rhino geometry: the placement is an EarthLink layer saved with the set and applied on every export. **Original position** removes it.

## 0.2.0-beta.1 — development preview, 2026-11-09
- Site-local Rhino-style navigation, compass/heading/tilt, true-north reset, fit and zoom controls.
- Physical walking prototype: surface placement, WASD, sprint, jump, gravity, wall/ceiling collisions and steps; sampled map contacts pause at missing surfaces.
- One sunlight enabled state, neutral off lighting, reciprocal Rhino sun enable/time and a compact Sun panel; removed the permanent timebar.
- Exported mesh footprints preserve concave shapes, islands and courtyard holes without padded rectangular masks.
- Removed persistent instructions and redundant secondary interface copy; expanded the manuals.
- Fixed concurrent temporary-file collisions in JSON/settings saves. Added behavioral/browser tests, bundled dependency licenses, complete share resources and compatible CI runners.
- Preserved panned orbit targets and upward Two-Point framing; cancelled map contacts on Walk exit and rejected delayed live exports. Corrected prerelease package filenames.
- Restored nested viewer-library paths after the Rhino build so installed packages retain working imports.
- Published 0.1.0/0.1.1 artifacts are unchanged. Installed-Rhino/Windows acceptance remains separate.

## 0.1.1 — 2026-11-08
- Refined the public product description. No runtime functionality changes.

## 0.1.0 — initial public preview, 2026-11-08
- Initial public version selected by Jimmy Wang. Based on the internal 0.2.0 development snapshot below.
- Release numbering restarts at 0.1.0; internal 0.2.0 is archived and is not a newer public release.
- Plugin implementation is unchanged; release identity and public documentation are updated.
- Author reports testing the 0.1.0 package in Rhino 8 before production publication.
- Simplified the public project and package descriptions.
- Known preview limitations: re-sample height when changing sites; an emptied live set can retain its last export;
  browser-only updates can prune an older Earth Pro conversion still in use.

## 0.2.0 — unreleased
- Export through a hidden Rhino document: no temporary objects, selection, redraw or undo changes in your file.
- Project id stored in the file (Document User Text) — views follow the project, not the file name.
- Design sets (`SendToEarth Set=`), shown/hidden/compared in the viewer; `Live=On` re-sends a set after edits.
- Edit a set in the viewer: rename (synced to Rhino), per-set display style, move/rotate (drag or nudge) previewed live,
  then applied to the Rhino objects as one undo step. Rename named views in either app.
- Site location both ways: pick/search on the map writes the EarthAnchorPoint; EarthAnchorPoint edits re-send.
- Sun both ways: viewer date/time ⇄ Rhino Sun (Sun location and north follow the EarthAnchorPoint).
- Viewer: clay and ghost display, section cut, measure, in-page dialogs, two-point picking fix, share export.
- Named views are created without taking over the active viewport (falls back if Rhino needs it).
- Server no longer depends on the folder it was launched from.
- Tested in Rhino 8 (Mac): sync runs on Rhino's UI timer and the server in its own process (fixes two crashes).
- Sun: correct local time in Rhino's Sun panel (time zone from the viewer, per date); the viewer starts from the shared sun.
- Sets moved from the viewer stay watched, so Undo/Redo in Rhino also updates the viewer.
- Follow Rhino viewport: turning it on in Rhino reaches an open viewer without a reload; the camera stays on the
  model when the site frame changes (ground re-sampled, height adjusted).
- Site location: typing exact “lat, lon” picks that point (ground height sampled from the 3D map).
- Tests (pytest + headless viewer) and GitHub Actions on macOS/Windows/Linux.

## 0.1.x — 2026-11-08
- Commands: `SendToEarth`, `EarthLinkViewer`, `EarthLinkSync`, `EarthLinkSettings`, each with its own icon.
- Viewer on Google Photorealistic 3D Tiles; projections; two-way named views; follow viewport;
  resolution-exact captures with passes; Google Earth Pro live link; localhost-only server.
