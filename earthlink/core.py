"""Exporting from Rhino, and EarthLink's per-file state.

Export happens in a hidden (headless) Rhino document: geometry and materials are copied into it,
re-oriented to east/north/up around the EarthAnchorPoint, and written as GLB. The user's document,
selection, redraw and undo history are never touched.

State saved inside the .3dm (Document User Text, section "EarthLink"):
  project_id : stable id for this project (views are keyed by it, so renaming the file keeps them)
  sets       : {name: {"ids": [object ids], "live": bool, "pending": bool}}
"""
import os, json, time, math, glob, shutil, uuid

import Rhino
import Rhino.Geometry as rg
import System

from earthlink import env, collada, geometry

KEEP_VERSIONS = 3
SECTION = "EarthLink"
DEFAULT_SET = "Main"
EXPORT_FORMAT = 3     # 2: see-through materials, texture mappings, materials without a render material (0.2.0-beta.10)
                      # 3: textures at viewer size (1.0.1); older exports are sent once more


# ----------------------------------------------------------------- anchor / frames
def anchor_ok(doc):
    return doc.EarthAnchorPoint.EarthLocationIsSet()


def enu_transform(doc):
    """Model -> local east/north/up around the anchor, in model units."""
    ep = doc.EarthAnchorPoint
    n = ep.ModelNorth
    alpha = math.atan2(-n.X, n.Y)
    return rg.Transform.Rotation(-alpha, rg.Vector3d.ZAxis, rg.Point3d.Origin) * \
        rg.Transform.Translation(rg.Point3d.Origin - ep.ModelBasePoint)


def north_angle(doc):
    """Angle of model north from the +X axis, in degrees (Rhino Sun's 'North' convention)."""
    n = doc.EarthAnchorPoint.ModelNorth
    return math.degrees(math.atan2(n.Y, n.X)) % 360.0


def anchor_info(doc):
    ep = doc.EarthAnchorPoint
    b = ep.ModelBasePoint
    return {"lat": ep.EarthBasepointLatitude, "lon": ep.EarthBasepointLongitude,
            "elev": ep.EarthBasepointElevation, "zero": str(ep.EarthBasepointElevationZero),
            "north": round(north_angle(doc), 6), "base": [b.X, b.Y, b.Z]}


def base_point_for(doc, ids):
    """Bottom centre of the objects' bounding box, in model coordinates (None: nothing to measure).
    A first placement puts this point on the spot picked on the map."""
    bbox = rg.BoundingBox.Empty
    for i in ids or []:
        try:
            obj = doc.Objects.FindId(System.Guid(str(i)))
        except Exception:
            obj = None
        if obj is not None and not obj.IsDeleted:
            bbox.Union(obj.Geometry.GetBoundingBox(True))
    if not bbox.IsValid:
        return None
    c = bbox.Center
    return rg.Point3d(c.X, c.Y, bbox.Min.Z)


def set_anchor(doc, lat=None, lon=None, rotate_deg=0.0, elev=None, zero=None, base=None):
    """Update the EarthAnchorPoint (the same thing the EarthAnchorPoint command edits).
    rotate_deg turns the model clockwise on the map (north turns counter-clockwise in the model).
    base: a new model base point (the point of the model that sits on the site location)."""
    ep = doc.EarthAnchorPoint
    new = Rhino.DocObjects.EarthAnchorPoint()
    new.EarthBasepointLatitude = ep.EarthBasepointLatitude if lat is None else lat
    new.EarthBasepointLongitude = ep.EarthBasepointLongitude if lon is None else lon
    new.EarthBasepointElevation = ep.EarthBasepointElevation if elev is None else elev
    new.EarthBasepointElevationZero = ep.EarthBasepointElevationZero if zero is None else zero
    new.ModelBasePoint = ep.ModelBasePoint if base is None else base
    north, east = rg.Vector3d(ep.ModelNorth), rg.Vector3d(ep.ModelEast)
    if not ep.EarthLocationIsSet() and north.IsZero:
        north, east = rg.Vector3d(0, 1, 0), rg.Vector3d(1, 0, 0)
    if rotate_deg:
        r = rg.Transform.Rotation(math.radians(rotate_deg), rg.Vector3d.ZAxis, rg.Point3d.Origin)
        north.Transform(r); east.Transform(r)
    new.ModelNorth, new.ModelEast = north, east
    new.Name, new.Description = ep.Name, ep.Description
    doc.EarthAnchorPoint = new


# ----------------------------------------------------------------- per-file state
def _get(doc, key, default=None):
    try:
        v = doc.Strings.GetValue(SECTION, key)
        return json.loads(v) if v else default
    except Exception:
        return default


def _put(doc, key, value):
    doc.Strings.SetString(SECTION, key, json.dumps(value))


# What the viewer shows for this file, kept in the .3dm so that the file reopens as it was left: the site's height
# offset and ground sample, each set's display and cut-out, the sun, the lights switch, the last camera and lens.
STATE_KEYS = ("nudge", "ground_h", "ground_at", "clip", "clip_sets", "hidden_sets", "set_styles", "cut_depth", "style", "ghost", "shadows",
              "sun_enabled", "sun_utc", "lights", "view")


def save_state(doc):
    """Copy the viewer's state for this file into the document (only when it changed). Returns True when written."""
    s = env.load_settings()
    state = {k: s.get(k) for k in STATE_KEYS if k in s}
    view = state.get("view")
    if isinstance(view, dict) and view.get("project") != project_id(doc):
        state.pop("view")                                   # another file's camera
    if state == _get(doc, "viewer_state"):
        return False
    _put(doc, "viewer_state", state)
    return True


def restore_state(doc):
    """Give the viewer this file's saved state (called when the file takes over the viewer)."""
    state = _get(doc, "viewer_state")
    if not isinstance(state, dict):
        # A file with nothing saved starts clean; it must not take over the last file's ground height, hidden sets,
        # display or sun (and then save them as its own).
        env.save_settings({k: env.DEFAULTS.get(k) for k in STATE_KEYS})
        return False
    env.save_settings(dict({k: env.DEFAULTS.get(k) for k in STATE_KEYS}, **{k: v for k, v in state.items() if k in STATE_KEYS}))
    return True


_SEEN = {}


def project_id(doc):
    """This file's project. A copy of a file (Save As, or a duplicate opened beside the original) gets a project of its
    own with the original's saved views and camera; a renamed or moved file keeps its project."""
    pid = _get(doc, "project_id")
    path = getattr(doc, "Path", None) or ""
    sn = getattr(doc, "RuntimeSerialNumber", None)
    was = _SEEN.get(sn)                                     # this open document's project when last asked
    if not pid:
        pid = str(uuid.uuid4())
        _put(doc, "project_id", pid)
        if path:
            _put(doc, "project_path", path)
        _SEEN[sn] = pid
        return pid
    if not path:
        _SEEN[sn] = pid
        return pid
    stored = _get(doc, "project_path")
    if stored == path:
        _SEEN[sn] = pid
        return pid
    if env.is_copy(stored, path):
        old, pid = pid, str(uuid.uuid4())
        _put(doc, "project_id", pid)
        try:
            env.follow_copy(old, pid, project_name(doc), shown=(was == old))   # Save As in this session, not a duplicate just opened
            state = _get(doc, "viewer_state")
            if isinstance(state, dict) and isinstance(state.get("view"), dict) and state["view"].get("project") == old:
                state["view"]["project"] = pid
                _put(doc, "viewer_state", state)
        except Exception:
            pass
    _put(doc, "project_path", path)
    _SEEN[sn] = pid
    return pid


def project_name(doc):
    return os.path.splitext(doc.Name or "Untitled")[0]


def get_sets(doc):
    return _get(doc, "sets", {}) or {}


def put_set(doc, name, ids=None, **flags):
    sets = get_sets(doc)
    s = sets.get(name, {"ids": [], "live": False})
    if ids is not None:
        s["ids"] = [str(i) for i in ids]
    s.update(flags)
    sets[name] = s
    _put(doc, "sets", sets)
    return s


def drop_set(doc, name):
    sets = get_sets(doc)
    if sets.pop(name, None) is not None:
        _put(doc, "sets", sets)


def rename_set(doc, old, new):
    sets = get_sets(doc)
    if old not in sets or not new or new in sets:
        return False
    _put(doc, "sets", {(new if k == old else k): v for k, v in sets.items()})
    return True


def rename_set_in_viewer(old, new):
    meta = load_meta()
    if old in meta.get("sets", {}) and new not in meta["sets"]:
        meta["sets"] = {(new if k == old else k): v for k, v in meta["sets"].items()}
        meta["version"] = int(meta.get("version", 0)) + 1
        env.write_json(os.path.join(env.live_dir(), "meta.json"), meta)
        s = env.load_settings()
        st = dict(s.get("set_styles") or {})
        if old in st:
            st[new] = st.pop(old)
        ren = lambda key: [new if n == old else n for n in s.get(key) or []]
        cd = dict(s.get("cut_depth") or {})
        if old in cd:
            cd[new] = cd.pop(old)
        env.save_settings({"hidden_sets": ren("hidden_sets"), "clip_sets": ren("clip_sets"), "set_styles": st, "cut_depth": cd})


# ----------------------------------------------------------------- placement (EarthLink only; Rhino geometry never moves)
def placement(doc, name):
    """A set's EarthLink placement: turned `rot` degrees clockwise on the map, then moved by `t`
    (metres east/north/up). The viewer applies it on top of the exported geometry (which stays where it is in
    Rhino), so moving a set needs no new export and the Rhino model keeps its own grid."""
    p = get_sets(doc).get(name, {}).get("placement") or {}
    return {"rot": float(p.get("rot", 0.0)), "t": [float(v) for v in (p.get("t") or [0.0, 0.0, 0.0])][:3]}


def place_set(doc, name, dx=0.0, dy=0.0, dz=0.0, rot=0.0, pivot=(0, 0, 0)):
    """Compose a viewer move (turn `rot` clockwise about `pivot`, then move) onto the set's placement."""
    if name not in get_sets(doc):
        return None
    new = geometry.compose_placement(get_sets(doc)[name].get("placement"), dx, dy, dz, rot, pivot)
    put_set(doc, name, placement=new)
    return new or {}


def set_placement(doc, name, rot=0.0, t=(0.0, 0.0, 0.0)):
    """Store a set's placement as the viewer gave it (absolute). Returns False for an unknown set."""
    if name not in get_sets(doc):
        return False
    put_set(doc, name, placement=geometry.clean_placement(rot, t))
    return True


def reset_placement(doc, name):
    if name in get_sets(doc):
        put_set(doc, name, placement=None)


def publish_placement(doc, name):
    """Make live/meta.json carry this file's placement for a set (after an edit, an Undo, a reopened file).
    No geometry is exported. Returns True when meta changed."""
    meta = load_meta()
    entry = (meta.get("sets") or {}).get(name)
    if entry is None or meta.get("project") != project_id(doc):
        return False
    want = get_sets(doc).get(name, {}).get("placement") or None
    changed = (entry.get("placement") or None) != want
    if changed:
        if want:
            entry["placement"] = placement(doc, name)
        else:
            entry.pop("placement", None)
        meta["version"] = int(meta.get("version", 0)) + 1
        env.write_json(os.path.join(env.live_dir(), "meta.json"), meta)
    if any(s.get("dae") for s in meta["sets"].values()):
        _write_earthpro(env.live_dir(), meta)
    return changed


def publish_anchor(doc):
    """The site moved but the geometry did not (same base point and north): update meta only, export nothing."""
    meta = load_meta()
    if not meta.get("sets") or meta.get("project") != project_id(doc):
        return False
    meta["anchor"] = anchor_info(doc)
    meta["version"] = int(meta.get("version", 0)) + 1
    env.write_json(os.path.join(env.live_dir(), "meta.json"), meta)
    if any(s.get("dae") for s in meta["sets"].values()):
        _write_earthpro(env.live_dir(), meta)
    return True


def set_objects(doc, name):
    """Live RhinoObjects of a set (deleted objects, hidden objects and objects on layers that are off are skipped)."""
    out = []
    for sid in get_sets(doc).get(name, {}).get("ids", []):
        o = doc.Objects.FindId(System.Guid(sid))
        if o is not None and not o.IsDeleted and o.Visible:      # hidden objects and objects on layers that are off stay out
            out.append(o)
    return out


def doc_look(doc):
    """The document's layers and materials as signature() needs them: ({layer index: (colour, material id)}, {material id: hash}).
    Read once per tick for all live sets."""
    try:
        layers = {L.Index: (L.Color.ToArgb(), str(L.RenderMaterial.Id) if L.RenderMaterial else "") for L in doc.Layers if not L.IsDeleted}
        mats = {str(m.Id): int(m.RenderHash) for m in doc.RenderMaterials}
        return layers, mats
    except Exception:
        return {}, {}


def signature(objs, look=None):
    """Changes whenever a set's geometry or look changes. Rhino gives an object with edited geometry a new serial; its
    attributes are read for what leaves the serial as it is (material, colour, layer); `look` (doc_look) adds what
    leaves the object as it is, for the layers and materials this set uses: a layer's colour or material, a material
    edited in place."""
    out, used_layers, used_mats = [], set(), set()
    for o in objs:
        a = o.Attributes                                    # fetched once: each access makes a new wrapper
        mi, li = a.MaterialIndex, a.LayerIndex
        out.append((o.RuntimeSerialNumber, mi, li, a.ObjectColor.ToArgb(), a.MaterialSource, a.ColorSource))
        used_layers.add(li)
        if mi >= 0 and mi not in used_mats:                 # a material of its own
            used_mats.add(mi)
    if objs and look is None:
        look = doc_look(objs[0].Document)
    if objs:
        layers, mats = look
        ids = set(layers.get(i, (0, ""))[1] for i in used_layers)
        if used_mats:                                       # object materials: resolved once per material index
            seen = set()
            for o in objs:
                mi = o.Attributes.MaterialIndex
                if mi >= 0 and mi not in seen:
                    seen.add(mi)
                    try:
                        if o.RenderMaterial:
                            ids.add(str(o.RenderMaterial.Id))
                    except Exception:
                        pass
                    if len(seen) == len(used_mats):
                        break
        out.append(tuple(sorted((i, layers.get(i)) for i in used_layers)))
        out.append(tuple(sorted((m, mats.get(m)) for m in ids if m)))
    return tuple(out)


def publish_empty(doc, name):
    """A set with nothing left to show (all hidden or deleted): the viewer keeps its entry and stops drawing it."""
    meta = load_meta()
    entry = (meta.get("sets") or {}).get(name)
    if entry is None or meta.get("project") != project_id(doc) or entry.get("empty"):
        return False
    entry["empty"] = True
    meta["version"] = int(meta.get("version", 0)) + 1
    env.write_json(os.path.join(env.live_dir(), "meta.json"), meta)
    return True


# ----------------------------------------------------------------- export (headless document)
_MESHABLE = (rg.Brep, rg.Extrusion, rg.Mesh, rg.SubD, rg.Surface)


def _effective_material(obj, parent_obj=None):
    src = obj.Attributes.MaterialSource
    if parent_obj is not None and src == Rhino.DocObjects.ObjectMaterialSource.MaterialFromParent:
        obj = parent_obj
    try:
        return obj.GetRenderMaterial(True)
    except Exception:
        return obj.RenderMaterial


def _legacy_material(obj, parent_obj=None):
    """The object's material from the document's material table, for objects that have no render material
    (materials made by scripts, Grasshopper bakes and some importers). Rhino's Rendered mode draws these."""
    src = obj.Attributes.MaterialSource
    if parent_obj is not None and src == Rhino.DocObjects.ObjectMaterialSource.MaterialFromParent:
        obj = parent_obj
    try:
        m = obj.GetMaterial(True)
        return m if m is not None and m.Index >= 0 else None
    except Exception:
        return None


def _display_color(doc, obj, parent_obj=None):
    a = obj.Attributes
    if a.ColorSource == Rhino.DocObjects.ObjectColorSource.ColorFromObject:
        return a.ObjectColor
    if a.ColorSource == Rhino.DocObjects.ObjectColorSource.ColorFromParent and parent_obj is not None:
        return _display_color(doc, parent_obj)
    return doc.Layers[a.LayerIndex].Color


# ----------------------------------------------------------------- site context from open data
CONTEXT_LAYER = "EarthLink Context"
ROAD_LAYERS = {"major": ("Major roads", (55, 55, 60)), "minor": ("Minor roads", (100, 100, 105)), "path": ("Paths", (150, 135, 110))}


def _layer(doc, path, color):
    """Index of the layer `A::B` (created with its parents if missing)."""
    i = doc.Layers.FindByFullPath(path, -1)
    if i >= 0:
        return i
    parent, index = System.Guid.Empty, -1
    for part in path.split("::"):
        full = part if index < 0 else doc.Layers[index].FullPath + "::" + part
        j = doc.Layers.FindByFullPath(full, -1)
        if j < 0:
            layer = Rhino.DocObjects.Layer()
            layer.Name, layer.Color = part, color
            if parent != System.Guid.Empty:
                layer.ParentLayerId = parent
            j = doc.Layers.Add(layer)
        index, parent = j, doc.Layers[j].Id
    return index


def add_context(doc, data):
    """Add terrain, contours, buildings, roads, paths, railways and water from context.build() to the document, on
    EarthLink Context layers (one for each kind), as one undo step. Roads come as centrelines,
    closed outlines or mesh surfaces (data["road_style"]). `data` is in metres east/north/up of the model base point.
    Returns what was added, as a sentence."""
    scale = Rhino.RhinoMath.UnitScale(Rhino.UnitSystem.Meters, doc.ModelUnitSystem)
    ok, inv = enu_transform(doc).TryGetInverse()
    if not ok:
        raise ValueError("the site transform cannot be inverted")
    pt = lambda p: inv * rg.Point3d(p[0] * scale, p[1] * scale, (p[2] if len(p) > 2 else 0.0) * scale)
    tol = doc.ModelAbsoluteTolerance
    C = System.Drawing.Color
    undo = doc.BeginUndoRecord("EarthLink context")
    ids = []
    counts = {"terrain": 0, "buildings": 0, "footprints": 0, "roads": 0, "paths": 0, "outlines": 0, "surfaces": 0,
              "railways": 0, "water": 0, "parcels": 0, "contours": 0}
    origin = inv * rg.Point3d(0, 0, 0)
    up = (inv * rg.Point3d(0, 0, 1)) - origin
    up.Unitize()
    ground = rg.Plane(origin, up)                         # the site's level plane, in model coordinates
    poly = lambda pts, closed=False: rg.PolylineCurve(pts + [pts[0]] if closed else pts)
    try:
        note = lambda a, kind: (a.SetUserString("EarthLink", "context"), a.SetUserString("source", kind))

        def tags(a, item):                                # what OpenStreetMap says about it, as the object's user text
            for k, v in (item.get("tags") or {}).items():
                try:
                    a.SetUserString("osm:" + str(k), str(v))
                except Exception:
                    pass
        t = data.get("terrain")
        if t and t.get("points"):
            mesh, nx, ny = rg.Mesh(), int(t["nx"]), int(t["ny"])
            for p in t["points"]:
                mesh.Vertices.Add(pt(p))
            for j in range(ny - 1):
                for i in range(nx - 1):
                    a = j * nx + i
                    mesh.Faces.AddFace(a, a + 1, a + nx + 1, a + nx)
            mesh.Normals.ComputeNormals()
            mesh.Compact()
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex, at.Name = _layer(doc, CONTEXT_LAYER + "::Terrain", C.FromArgb(120, 140, 110)), "Terrain"
            note(at, "Terrain Tiles (Mapzen, AWS Open Data)")
            ids.append(doc.Objects.AddMesh(mesh, at))
            counts["terrain"] = mesh.Faces.Count
        for b in data.get("buildings") or []:
            base, up_ = b.get("base", 0.0), b.get("height", 0.0)
            loops = []
            for ring in [b["outer"]] + list(b.get("inners") or []):
                pts = [pt((p[0], p[1], base)) for p in ring]
                if len(pts) >= 3:
                    loops.append(rg.Polyline(pts + [pts[0]]).ToNurbsCurve())
            if not loops:
                continue
            if up_ <= 0:                                  # no height known and none to be assumed: the footprint only
                at = Rhino.DocObjects.ObjectAttributes()
                at.LayerIndex, at.Name = _layer(doc, CONTEXT_LAYER + "::Buildings (footprint only)", C.FromArgb(150, 150, 145)), b.get("name") or ""
                note(at, "OpenStreetMap")
                tags(at, b)
                for loop in loops:
                    ids.append(doc.Objects.AddCurve(loop, at))
                counts["footprints"] += 1
                continue
            path = rg.LineCurve(pt((0, 0, base)), pt((0, 0, base + up_)))
            path.Translate(loops[0].PointAtStart - path.PointAtStart)
            solid = None
            faces = rg.Brep.CreatePlanarBreps(System.Array[rg.Curve](loops), tol)
            if faces and len(faces) > 0:
                solid = faces[0].Faces[0].CreateExtrusion(path, True)
            if solid is None:                             # a footprint Rhino cannot make planar: extrude its outline
                solid = rg.Surface.CreateExtrusion(loops[0], path.PointAtEnd - path.PointAtStart).ToBrep().CapPlanarHoles(tol)
            if solid is None:
                continue
            at = Rhino.DocObjects.ObjectAttributes()
            layer = "::Buildings (height assumed)" if b.get("assumed") else "::Buildings"
            at.LayerIndex, at.Name = _layer(doc, CONTEXT_LAYER + layer, C.FromArgb(200, 200, 195)), b.get("name") or ""
            note(at, "OpenStreetMap")
            at.SetUserString("height_m", "%.2f" % up_)
            tags(at, b)
            ids.append(doc.Objects.AddBrep(solid, at))
            counts["buildings"] += 1
        styles = data.get("road_styles") or [data.get("road_style") or "lines"]
        GEOMETRY = {"lines": "Centerlines", "outlines": "Outlines", "surfaces": "Surfaces"}
        road_layer = lambda cls, style: _layer(doc, CONTEXT_LAYER + "::" + ROAD_LAYERS.get(cls, ROAD_LAYERS["minor"])[0] + "::" + GEOMETRY[style],
                                               C.FromArgb(*ROAD_LAYERS.get(cls, ROAD_LAYERS["minor"])[1]))
        for r in (data.get("roads") or []) if "lines" in styles else []:
            pts = [pt(p) for p in r["pts"]]
            if len(pts) < 2:
                continue
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex, at.Name = road_layer(r.get("class"), "lines"), r.get("name") or r.get("kind") or ""
            note(at, "OpenStreetMap")
            if r.get("kind"):
                at.SetUserString("highway", r["kind"])
            if r.get("width"):
                at.SetUserString("width_m", "%g" % r["width"])
            tags(at, r)
            ids.append(doc.Objects.AddCurve(poly(pts), at))
            counts["paths" if r.get("class") == "path" else "roads"] += 1
        for cls, m in sorted((data.get("road_meshes") or {}).items()):
            mesh = rg.Mesh()
            for v in m.get("v") or []:
                mesh.Vertices.Add(pt(v))
            for f in m.get("f") or []:
                if len(f) == 4:
                    mesh.Faces.AddFace(f[0], f[1], f[2], f[3])
                elif len(f) == 3:
                    mesh.Faces.AddFace(f[0], f[1], f[2])
            if mesh.Faces.Count == 0:
                continue
            mesh.Normals.ComputeNormals()
            if "surfaces" in styles:
                at = Rhino.DocObjects.ObjectAttributes()
                at.LayerIndex, at.Name = road_layer(cls, "surfaces"), ROAD_LAYERS.get(cls, ROAD_LAYERS["minor"])[0]
                note(at, "OpenStreetMap")
                ids.append(doc.Objects.AddMesh(mesh, at))
                counts["surfaces"] += 1
            if "outlines" not in styles:
                continue
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex = road_layer(cls, "outlines")
            note(at, "OpenStreetMap")
            # Outlines: the roads' surfaces seen from above, merged where they meet (Rhino's mesh outline), then laid
            # back onto the surfaces, so each outline follows the ground as its road does.
            flat = mesh.DuplicateMesh()
            flat.Transform(rg.Transform.PlanarProjection(ground))
            for loop in mesh.GetOutlines(ground) or []:
                pts = []
                for p in loop:
                    mp = flat.ClosestMeshPoint(p, 0.0)
                    pts.append(mesh.PointAt(mp) if mp is not None else p)
                line = rg.Polyline(pts)
                if line.Count < 4:
                    continue
                line.ReduceSegments(0.005 * scale)
                at.Name = "outline"
                ids.append(doc.Objects.AddCurve(rg.PolylineCurve(line), at))
                counts["outlines"] += 1
        for r in data.get("railways") or []:
            pts = [pt(p) for p in r["pts"]]
            if len(pts) < 2:
                continue
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex, at.Name = _layer(doc, CONTEXT_LAYER + "::Railways", C.FromArgb(120, 75, 60)), r.get("name") or r.get("kind") or ""
            note(at, "OpenStreetMap")
            at.SetUserString("railway", r.get("kind") or "")
            tags(at, r)
            ids.append(doc.Objects.AddCurve(poly(pts), at))
            counts["railways"] += 1
        for w in data.get("water") or []:
            pts = [pt(p) for p in w["pts"]]
            if len(pts) < (3 if w.get("closed") else 2):
                continue
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex, at.Name = _layer(doc, CONTEXT_LAYER + "::Water", C.FromArgb(70, 130, 200)), w.get("name") or w.get("kind") or ""
            note(at, "OpenStreetMap")
            at.SetUserString("water", w.get("kind") or "")
            if w.get("island"):
                at.SetUserString("island", "yes")
            tags(at, w)
            ids.append(doc.Objects.AddCurve(poly(pts, bool(w.get("closed"))), at))
            counts["water"] += 1
        for lot in data.get("parcels") or []:             # lot lines, on the ground; their address and number as user text
            pts = [pt(p) for p in lot["pts"]]
            if len(pts) < 3:
                continue
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex, at.Name = _layer(doc, CONTEXT_LAYER + "::Parcels", C.FromArgb(215, 120, 40)), lot.get("address") or lot.get("id") or ""
            note(at, "parcels")
            for k, v in (lot.get("tags") or {}).items():
                try:
                    at.SetUserString("parcel:" + str(k), str(v))
                except Exception:
                    pass
            ids.append(doc.Objects.AddCurve(poly(pts, True), at))
            counts["parcels"] += 1
        step = data.get("contour_interval") or 0
        for c in data.get("contours") or []:
            pts = [pt(p) for p in c["pts"]]
            if len(pts) < 2:
                continue
            e = float(c.get("elevation", 0.0))
            major = step and abs(e / (5 * step) - round(e / (5 * step))) < 1e-6          # every fifth line
            at = Rhino.DocObjects.ObjectAttributes()
            at.LayerIndex = _layer(doc, CONTEXT_LAYER + ("::Contours::Index" if major else "::Contours"), C.FromArgb(110, 90, 60) if major else C.FromArgb(160, 140, 110))
            at.Name = "%g m" % e
            note(at, "Terrain Tiles (Mapzen, AWS Open Data)")
            at.SetUserString("elevation_m", "%g" % e)
            ids.append(doc.Objects.AddCurve(rg.Polyline(pts).ToNurbsCurve(), at))
            counts["contours"] += 1
        ids = [i for i in ids if i != System.Guid.Empty]
        if ids:
            doc.Groups.Add("EarthLink context", System.Array[System.Guid](ids))
        doc.Layers[_layer(doc, CONTEXT_LAYER, C.FromArgb(120, 120, 120))].SetUserString("attribution", data.get("attribution", ""))
    finally:
        doc.EndUndoRecord(undo)
    doc.Views.Redraw()
    many = lambda n, one, more=None: "%d %s" % (n, one if n == 1 else (more or one + "s"))
    parts = []
    if counts["terrain"]:
        parts.append("terrain (%d faces)" % counts["terrain"])
    if counts["buildings"]:
        parts.append(many(counts["buildings"], "building"))
    if counts["footprints"]:
        parts.append(many(counts["footprints"], "building footprint"))
    if counts["roads"]:
        parts.append(many(counts["roads"], "road line"))
    if counts["paths"]:
        parts.append(many(counts["paths"], "path line"))
    if counts["outlines"]:
        parts.append(many(counts["outlines"], "road outline"))
    if counts["surfaces"]:
        parts.append(many(counts["surfaces"], "road surface"))
    if counts["railways"]:
        parts.append(many(counts["railways"], "railway line"))
    if counts["water"]:
        parts.append(many(counts["water"], "water outline"))
    if counts["parcels"]:
        parts.append(many(counts["parcels"], "parcel"))
    if counts["contours"]:
        parts.append(many(counts["contours"], "contour line"))
    text = ("added " + ", ".join(parts) + " on layer '%s'" % CONTEXT_LAYER) if parts else "nothing was found in that rectangle"
    return text + ("; " + data["parcel_note"] if data.get("parcel_note") else "")


# ----------------------------------------------------------------- lights
_LIGHT_KINDS = {"WorldPoint": "point", "WorldSpot": "spot", "WorldDirectional": "directional",
                "WorldRectangular": "rect", "WorldLinear": "linear"}


def lights_info(doc):
    """The document's lights that are on, for the viewer: positions and sizes in metres east/north/up of the model
    base point (the frame the exported geometry is in), colours as Rhino shows them (0..1), Rhino's own intensity and
    attenuation. The sun and the skylight are not in this table; they follow the viewer's time of day."""
    if not anchor_ok(doc):
        return []
    xf = enu_transform(doc)
    scale = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Meters)
    r = lambda v: round(float(v), 4)

    def point(p):
        q = rg.Point3d(p)
        q.Transform(xf)
        return [r(q.X * scale), r(q.Y * scale), r(q.Z * scale)]

    def vector(v, unit=False):
        w = rg.Vector3d(v)
        w.Transform(xf)
        if unit:
            if not w.Unitize():
                return [0.0, 0.0, -1.0]
            return [round(w.X, 5), round(w.Y, 5), round(w.Z, 5)]
        return [r(w.X * scale), r(w.Y * scale), r(w.Z * scale)]

    out = []
    for lo in doc.Lights:
        try:
            lg = lo.LightGeometry
            kind = _LIGHT_KINDS.get(str(lg.LightStyle))
            if kind is None or lo.IsDeleted or not lg.IsEnabled or not lo.Visible:
                continue
            c = lg.Diffuse
            a = lg.AttenuationVector
            item = {"id": str(lo.Id), "name": lo.Name or "", "kind": kind, "pos": point(lg.Location),
                    "dir": vector(lg.Direction, True), "color": [round(c.R / 255.0, 4), round(c.G / 255.0, 4), round(c.B / 255.0, 4)],
                    "intensity": r(lg.Intensity),
                    # 1 / (a0 + a1 d + a2 d^2) with d in model units, rewritten for metres
                    "att": [r(a.X), round(a.Y / scale, 6), round(a.Z / (scale * scale), 8)],
                    "att_type": str(lg.AttenuationType), "shadow": r(lg.ShadowIntensity)}
            if kind == "spot":
                item["angle"] = r(lg.SpotAngleRadians)          # half the cone
                item["exp"] = r(lg.SpotExponent)                 # the fade from the axis is cos^exp (Rhino's "hot spot")
            if kind in ("rect", "linear"):
                item["length"] = vector(lg.Length)
                item["width"] = vector(lg.Width)
            out.append(item)
        except Exception:
            continue                                             # an odd light never stops the others
    out.sort(key=lambda x: x["id"])
    return out


def publish_lights(doc, lights=None):
    """Make live/meta.json carry the document's lights. No geometry is exported. Returns True when meta changed."""
    meta = load_meta()
    if not meta.get("sets") or meta.get("project") != project_id(doc):
        return False
    lights = lights_info(doc) if lights is None else lights
    if (meta.get("lights") or []) == lights:
        return False
    meta["lights"] = lights
    meta["version"] = int(meta.get("version", 0)) + 1
    env.write_json(os.path.join(env.live_dir(), "meta.json"), meta)
    return True


def _copy_texture_mappings(src, dst, xform):
    """Carry an object's texture mappings (box, planar, ...) to its copy, which was moved by `xform`.
    Without them a mapped texture falls back to the surface's own UVs: the wrong size and direction."""
    try:
        import clr
        for ch in src.GetTextureChannels():
            own = clr.Reference[rg.Transform]()
            mapping = src.GetTextureMapping(ch, own)     # also returns how the object moved since it was mapped
            if mapping is not None:
                dst.SetTextureMapping(ch, mapping, xform * own.Value)
    except Exception:
        pass


def _legacy_key(m):
    """Equal for material-table materials that look the same: Rhino keeps a copy per object of such a material."""
    try:
        argb = lambda c: c.ToArgb()
        tex = tuple(sorted((str(t.TextureType), t.FileName or "") for t in m.GetTextures()))
        return "legacy:%r" % ((m.Name, argb(m.DiffuseColor), argb(m.EmissionColor), argb(m.SpecularColor), argb(m.ReflectionColor),
                               argb(m.TransparentColor), round(m.Transparency, 4), round(m.Shine, 4), round(m.Reflectivity, 4),
                               round(m.IndexOfRefraction, 4), tex),)
    except Exception:
        return "legacy:%d" % m.Index


def _legacy_copy(tmp, material, mats, doc=None, textures=None):
    """A render material made from a material-table material, added to the export document once."""
    key = _legacy_key(material)
    if key not in mats:
        try:
            c = Rhino.Render.RenderMaterial.CreateBasicMaterial(material, tmp)
            if doc is not None:
                _viewer_textures(doc, c, {} if textures is None else textures)
            tmp.RenderMaterials.Add(c)
            mats[key] = c
        except Exception:
            mats[key] = None
    return mats[key]


def _viewer_texture(doc, path):
    """A copy of the image at `path` no larger than geometry.VIEWER_TEXTURE_PX on its longer side, kept in
    EarthLink's texture cache, or `path` itself when it is already small or cannot be read.

    Rhino's glTF writer re-saves every texture as a full-size PNG: a set of 4K maps (colour, roughness, height)
    becomes 50-100 MB per material, and writing it holds Rhino for many minutes. The viewer shows the same
    textures at its own scale from 1K copies, which Rhino writes in a second."""
    try:
        if not path:
            return path
        if not os.path.exists(path):              # embedded in the .3dm: Rhino unpacks it
            found = Rhino.Render.Utilities.FindFile(doc, path)
            if not found or not os.path.exists(found):
                return path
            path = found
        st = os.stat(path)
        out = os.path.join(env.data_dir(), "textures",
                           geometry.viewer_texture_name(path, st.st_size, st.st_mtime))
        if os.path.exists(out):
            return out
        import Eto.Drawing as ed
        src = ed.Bitmap(path)
        try:
            w, h = src.Width, src.Height
            nw, nh = geometry.viewer_texture_size(w, h)
            if (nw, nh) == (w, h):
                return path
            dst = ed.Bitmap(nw, nh, ed.PixelFormat.Format32bppRgba)
            try:
                g = ed.Graphics(dst)
                try:
                    g.ImageInterpolation = ed.ImageInterpolation.High
                    g.DrawImage(src, 0, 0, nw, nh)
                finally:
                    g.Dispose()
                os.makedirs(os.path.dirname(out), exist_ok=True)
                tmp = out + ".tmp"
                dst.Save(tmp, ed.ImageFormat.Jpeg if out.lower().endswith(".jpg") else ed.ImageFormat.Png)
                os.replace(tmp, out)
            finally:
                dst.Dispose()
        finally:
            src.Dispose()
        return out
    except Exception:
        return path                               # the full-size texture still exports, only slowly


def _viewer_textures(doc, material, done):
    """Point every image texture inside `material` (a copy made for the export) at its viewer-size copy."""
    def walk(content):
        child = content.FirstChild
        while child is not None:
            fn = getattr(child, "Filename", None) if isinstance(child, Rhino.Render.RenderTexture) else None
            if fn:
                if fn not in done:
                    done[fn] = _viewer_texture(doc, fn)
                if done[fn] != fn:
                    try:
                        child.Filename = done[fn]
                    except Exception:
                        pass
            walk(child)
            child = child.NextSibling
    try:
        material.BeginChange(Rhino.Render.RenderContent.ChangeContexts.Program)
        try:
            walk(material)
        finally:
            material.EndChange()
    except Exception:
        pass


def _export_glb(doc, objs, path, xf=None):
    """Write `objs`, re-oriented to east/north/up, to a GLB. Returns their bounding box (model units, ENU)."""
    xf = enu_transform(doc) if xf is None else xf
    tmp = Rhino.RhinoDoc.CreateHeadless(None)
    bbox = rg.BoundingBox.Empty
    try:
        tmp.ModelUnitSystem = doc.ModelUnitSystem
        try:
            tmp.SetCustomMeshingParameters(doc.GetMeshingParameters(doc.MeshingParameterStyle))
            tmp.MeshingParameterStyle = Rhino.Geometry.MeshingParameterStyle.Custom
        except Exception:
            pass
        mats, textures = {}, {}

        def add(geo, src_obj, parent=None, moved=None):
            if not isinstance(geo, _MESHABLE):
                return
            g = geo.Duplicate()
            g.Transform(xf)
            attrs = Rhino.DocObjects.ObjectAttributes()
            rm = _effective_material(src_obj, parent)
            legacy = _legacy_material(src_obj, parent) if rm is None else None
            if rm is not None:
                key = str(rm.Id)
                if key not in mats:
                    c = rm.MakeCopy()
                    _viewer_textures(doc, c, textures)
                    tmp.RenderMaterials.Add(c)
                    mats[key] = c
                attrs.RenderMaterial = mats[key]
            elif legacy is not None and _legacy_copy(tmp, legacy, mats, doc, textures) is not None:
                attrs.RenderMaterial = _legacy_copy(tmp, legacy, mats, doc, textures)
            else:
                attrs.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
                attrs.ObjectColor = _display_color(doc, src_obj, parent)
            oid = tmp.Objects.Add(g, attrs)
            if oid != System.Guid.Empty:
                bbox.Union(g.GetBoundingBox(True))
                _copy_texture_mappings(src_obj, tmp.Objects.FindId(oid), xf if moved is None else xf * moved)

        for o in objs:
            if isinstance(o, Rhino.DocObjects.InstanceObject):
                res = o.Explode(True)
                pieces, pattrs, pxf = [r for r in res if not isinstance(r, bool)][-3:]
                for piece, t in zip(pieces, pxf):
                    g = piece.Geometry.Duplicate()
                    g.Transform(t)
                    add(g, piece, o, t)
            else:
                add(o.Geometry, o)

        opt = Rhino.FileIO.FileGltfWriteOptions()
        opt.MapZToY = True
        opt.ExportMaterials = True
        opt.UseDracoCompression = False
        if not Rhino.FileIO.FileGltf.Write(path, tmp, opt) or not os.path.exists(path):
            raise RuntimeError("glTF export failed")
    finally:
        tmp.Dispose()
    return bbox


# ----------------------------------------------------------------- publish
def _set_dir(name):
    return "set_" + env.safe_name(name, "set").replace(" ", "_")


def _write_earthpro(live, meta):
    ep_dir = os.path.join(live, "earthpro")
    os.makedirs(ep_dir, exist_ok=True)
    a = meta["anchor"]
    mode = "absolute" if a["zero"] == "MeanSeaLevel" else "relativeToGround"
    marks = []
    for name, s in sorted(meta["sets"].items()):
        if not s.get("dae"):
            continue
        p = (s.get("unplaced") and s.get("placement")) or {"rot": 0.0, "t": [0.0, 0.0, 0.0]}   # the EarthLink placement
        lat, lon = geometry.placed_location(a["lat"], a["lon"], p["t"])
        marks.append("""<Placemark><name>{n}</name><description>v{v}, sent {t}</description>
<Model><altitudeMode>{mode}</altitudeMode>
<Location><longitude>{lon:.9f}</longitude><latitude>{lat:.9f}</latitude><altitude>{alt:.3f}</altitude></Location>
<Orientation><heading>{heading:.6f}</heading><tilt>0</tilt><roll>0</roll></Orientation><Scale><x>1</x><y>1</y><z>1</z></Scale>
<Link><href>../{dae}</href></Link></Model></Placemark>""".format(
            n=_xml(name), v=s["version"], t=s["sent_at"], mode=mode, lon=lon, lat=lat, alt=a["elev"] + p["t"][2],
            heading=p["rot"] % 360.0, dae=s["dae"]))
    with open(os.path.join(ep_dir, "model.kml"), "w", encoding="utf-8") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>%s</name>\n%s\n</Document></kml>'
                 % (_xml(meta["name"]), "\n".join(marks)))
    master = os.path.join(ep_dir, "EarthLink.kml")
    with open(master, "w", encoding="utf-8") as fh:
        fh.write("""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document><name>EarthLink (live from Rhino)</name>
<LookAt><longitude>{lon:.7f}</longitude><latitude>{lat:.7f}</latitude><altitude>0</altitude>
<heading>0</heading><tilt>60</tilt><range>350</range><altitudeMode>relativeToGround</altitudeMode></LookAt>
<NetworkLink><name>Rhino model</name><flyToView>0</flyToView><refreshVisibility>0</refreshVisibility>
<Link><href>model.kml</href><refreshMode>onInterval</refreshMode><refreshInterval>2</refreshInterval></Link>
</NetworkLink></Document></kml>""".format(lon=a["lon"], lat=a["lat"]))
    return master


def _xml(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def load_meta():
    try:
        with open(os.path.join(env.live_dir(), "meta.json")) as fh:
            return json.load(fh)
    except Exception:
        return {}


def send_set(doc, name, to_earthpro=False):
    """Export one set and publish it. Returns (meta, messages, earthpro_master_kml or None)."""
    objs = set_objects(doc, name)
    if not objs:
        raise RuntimeError("set '%s' has no objects left" % name)
    live = env.live_dir()
    pid = project_id(doc)
    meta = load_meta()
    if meta.get("project") != pid:          # another file was showing: start fresh, as this file was left
        meta = {"version": meta.get("version", 0), "sets": {}}
        restore_state(doc)
    version = int(meta.get("version", 0)) + 1
    sd = _set_dir(name)
    vd_rel = "%s/v%05d" % (sd, version)
    vd = os.path.join(live, sd, "v%05d" % version)
    os.makedirs(vd, exist_ok=True)
    bbox = _export_glb(doc, objs, os.path.join(vd, "model.glb"))
    try:            # one piece per material: the browser draws tens, not tens of thousands, of pieces per frame
        geometry.merge_glb(os.path.join(vd, "model.glb"))
    except Exception:
        pass        # the unmerged file still displays, only slower
    try:            # glass and other see-through materials: Rhino writes them in a form real-time viewers ignore
        geometry.screen_materials(os.path.join(vd, "model.glb"))
    except Exception:
        pass
    scale = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Meters)
    entry = {"glb": vd_rel + "/model.glb", "version": version, "objects": len(objs),
             "bbox_m": [[bbox.Min.X * scale, bbox.Min.Y * scale, bbox.Min.Z * scale],
                        [bbox.Max.X * scale, bbox.Max.Y * scale, bbox.Max.Z * scale]] if bbox.IsValid else None,
             "sent_at": time.strftime("%Y-%m-%d %H:%M:%S"),
             "live": bool(get_sets(doc).get(name, {}).get("live")),
             "unplaced": True,     # the geometry is where it is in Rhino; the viewer applies "placement"
             "format": EXPORT_FORMAT}
    if get_sets(doc).get(name, {}).get("placement"):
        entry["placement"] = placement(doc, name)
    msgs, master = [], None
    try:
        mesh = geometry.derive(os.path.join(vd, "model.glb"))
        env.write_json(os.path.join(vd, "geometry.json"), mesh)
        entry["geometry"] = vd_rel + "/geometry.json"
    except Exception as ex:
        entry["geometry_error"] = str(ex)
        msgs.append("Cutout unavailable for this export")
    if to_earthpro:
        try:
            tris = collada.glb_to_dae(os.path.join(vd, "model.glb"), vd)
            entry["dae"] = vd_rel + "/model.dae"
            msgs.append("Earth Pro updated (%d triangles)" % tris)
        except Exception as ex:
            msgs.append("Earth Pro export failed: %s" % ex)
    elif meta.get("sets", {}).get(name, {}).get("dae"):
        entry["dae"] = meta["sets"][name]["dae"]   # keep showing the last Earth Pro version

    meta.update(version=version, project=pid, name=project_name(doc), anchor=anchor_info(doc),
                sent_at=entry["sent_at"], lights=lights_info(doc))
    meta.setdefault("sets", {})[name] = entry
    if entry.get("dae") or any(s.get("dae") for s in meta["sets"].values()):
        master = _write_earthpro(live, meta)
    env.write_json(os.path.join(live, "meta.json"), meta)   # atomic: the viewer only sees complete files
    _prune(live, sd)
    return meta, msgs, master


def set_pending_base(doc, base):
    """The base point chosen for a first placement (None: forget it). It becomes the model base point of the
    EarthAnchorPoint when the spot on the map is applied."""
    _put(doc, "pending_base", None if base is None else [base.X, base.Y, base.Z])


def pending_base(doc):
    v = _get(doc, "pending_base")
    try:
        return rg.Point3d(float(v[0]), float(v[1]), float(v[2])) if v else None
    except Exception:
        return None


def export_preview(doc, ids, base=None):
    """The model as it will stand on the spot picked on the map, for a file that has no site yet: the same export as
    a send, around the point that will sit on that spot (`base`; without one the bottom centre of the objects, or
    EarthAnchorPoint's base point when it has one). Returns {"glb": path under live/, "bbox_m": ...} or None."""
    objs = []
    for i in ids or []:
        try:
            o = doc.Objects.FindId(System.Guid(str(i)))
        except Exception:
            o = None
        if o is not None and not o.IsDeleted and o.Visible:
            objs.append(o)
    if not objs:
        return None
    ep = doc.EarthAnchorPoint
    if base is None:
        base = ep.ModelBasePoint
        if base.DistanceTo(rg.Point3d.Origin) < 1e-9:
            base = base_point_for(doc, ids) or base
    n = ep.ModelNorth
    alpha = math.atan2(-n.X, n.Y) if not n.IsZero else 0.0
    xf = rg.Transform.Rotation(-alpha, rg.Vector3d.ZAxis, rg.Point3d.Origin) * rg.Transform.Translation(rg.Point3d.Origin - base)
    d = os.path.join(env.live_dir(), "preview")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    name = "model_%d.glb" % int(time.time() * 1000)
    path = os.path.join(d, name)
    bbox = _export_glb(doc, objs, path, xf)
    for fix in (geometry.merge_glb, geometry.screen_materials):
        try:
            fix(path)
        except Exception:
            pass
    scale = Rhino.RhinoMath.UnitScale(doc.ModelUnitSystem, Rhino.UnitSystem.Meters)
    return {"glb": "preview/" + name,
            "bbox_m": [[bbox.Min.X * scale, bbox.Min.Y * scale, bbox.Min.Z * scale],
                       [bbox.Max.X * scale, bbox.Max.Y * scale, bbox.Max.Z * scale]] if bbox.IsValid else None}


def remove_set_from_viewer(name):
    meta = load_meta()
    if name in meta.get("sets", {}):
        meta["sets"].pop(name)
        meta["version"] = int(meta.get("version", 0)) + 1
        env.write_json(os.path.join(env.live_dir(), "meta.json"), meta)
        shutil.rmtree(os.path.join(env.live_dir(), _set_dir(name)), ignore_errors=True)
        if meta.get("anchor"):
            _write_earthpro(env.live_dir(), meta)


def _prune(live, sd):
    for old in sorted(glob.glob(os.path.join(live, sd, "v[0-9]*")))[:-KEEP_VERSIONS]:
        shutil.rmtree(old, ignore_errors=True)
