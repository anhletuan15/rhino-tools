# -*- coding: utf-8 -*-
"""
Section hang loat (RhinoPython) - v8
- Chon nhieu section line (THANG hoac CONG / polyline)
    * Line thang : cat bang mat phang thang dung (chinh xac, giu nguyen curve)
    * Line cong  : tao mat extrude thang dung theo line, cat, roi UNROLL
                   bang Rhino Unroller (giu nguyen loai curve, KHONG rebuild)
                   (x = chieu dai cung doc theo line, y = cao do Z)
- Cat ca doi tuong long trong BLOCK, Brep/Extrusion/Surface/SubD/Mesh
- Mat cat orient ve OXY, xep thanh 1 hang ngang tu diem chon
- Danh so 1..N, ghi chu o 2 dau section line va duoi mat cat
- Curve/hatch nam dung layer + mau cua doi tuong goc
- Tuy chon HuongCat   : tu dong dao chieu line de mat cat luon doc TRAI -> PHAI
                        (line gan thang dung: TREN -> DUOI), khong phu thuoc chieu ve line
- Tuy chon ThuTu      : danh so theo thu tu chon hoac theo vi tri
                        (trai -> phai, bang nhau thi tren -> duoi)
- Tuy chon CatCurve   : cat ca CURVE/LINE -> tao DIEM giao (vd tam ong tron, cap) tai dung vi tri
                        tren mat cat; curve nam trong mat cat thi giu lai thanh curve.
                        Loc theo layer bang CURVE_LAYER_KEYWORDS.
- Tuy chon TranhChong : doi tuong nam trong/giao nhau -> chi hatch phan khac nhau.
                        Vung nho hon (nam tren) duoc uu tien, vung lon hon bi tru phan chong
                        (doi quy tac uu tien trong ham region_priority)
- Tuy chon DongKin    : curve con ho sau khi join -> dong kin (noi 2 dau) de hatch
- Tuy chon DuongCaoDo0 : ve duong ngang tai cao do 0 ngay diem dat mat cat
- Tuy chon OrientLine  : ve lai section line (da duoi thang) tai diem dat
- (Tuy chon) Join + Hatch theo ten layer:
    chua "Beton" -> Ansi31, scale 1.0
    chua "Steel" -> Ansi31, scale 0.5
    con lai      -> Solid, mau 254 (ACI)
"""
import math
import rhinoscriptsyntax as rs
import Rhino
import scriptcontext as sc
import System
from System.Collections.Generic import List

# ---------------------------------------------------------------
# CAU HINH
# ---------------------------------------------------------------
HATCH_ROTATION = 0.0               # radian
SOLID_COLOR = (214, 214, 214)      # ACI 254 = RGB(214,214,214)

LINE_LABEL_FMT = "{n}"             # ghi chu o 2 dau section line
SECTION_LABEL_FMT = "SECTION {n}"  # ghi chu ben duoi mat cat
DATUM_LABEL = u"\u00b10.000"       # ghi chu cao do 0
TEXT_LAYER = None                  # None = layer cua section line; hoac ten layer
START_NUMBER = 1

# Chi cat cac curve nam tren layer co chua 1 trong cac tu khoa nay (khong phan biet hoa/thuong).
# De trong [] = cat tat ca curve hien thi. Vd: ["Cable", "Tendon", "Duct"]
CURVE_LAYER_KEYWORDS = []

UNROLL_SAMPLES = 300               # so doan lay mau tren chieu dai section cong (cang cao cang min)

G = Rhino.Geometry


# ---------------------------------------------------------------
# STYLE (layer + mau)
# ---------------------------------------------------------------
def copy_style(new_id, style):
    """style: dict {'layer': ten layer day du, 'csrc': 0/1, 'color': Color}"""
    rs.ObjectLayer(new_id, style['layer'])
    if style['csrc'] == 1:
        rs.ObjectColorSource(new_id, 1)
        rs.ObjectColor(new_id, style['color'])
    else:
        rs.ObjectColorSource(new_id, 0)


def make_style(att, layer, parent_style):
    csrc = int(att.ColorSource)
    color = att.ObjectColor
    if csrc == 3:                                  # ByParent
        if parent_style is not None:
            csrc, color = parent_style['csrc'], parent_style['color']
        else:
            csrc = 0
    elif csrc != 1:
        csrc = 0
    return {'layer': layer.FullPath, 'csrc': csrc, 'color': color}


def object_style(obj_id):
    rh_obj = sc.doc.Objects.FindId(obj_id)
    layer = sc.doc.Layers[rh_obj.Attributes.LayerIndex]
    return make_style(rh_obj.Attributes, layer, None)


# ---------------------------------------------------------------
# THU THAP DOI TUONG CAN CAT (ho tro block long nhau)
# ---------------------------------------------------------------
IGNORED = (G.Curve, G.Point, G.TextEntity, G.Hatch, G.AnnotationBase,
           G.TextDot, G.Light, G.PointCloud, G.ClippingPlaneSurface)


def to_cuttable(geo):
    """Tra ve Brep/Mesh hoac None."""
    if isinstance(geo, G.Brep) or isinstance(geo, G.Mesh):
        return geo
    if isinstance(geo, G.Extrusion):
        return geo.ToBrep()
    if isinstance(geo, G.Surface):
        return geo.ToBrep()
    if hasattr(G, "SubD") and isinstance(geo, G.SubD):
        try:
            return geo.ToBrep()
        except Exception:
            return None
    return None


def add_object(rh_obj, xform, parent_style, out, key, stats, nested):
    att = rh_obj.Attributes
    layer = sc.doc.Layers[att.LayerIndex]
    if not rs.IsLayerVisible(layer.FullPath):
        return
    geo = rh_obj.Geometry
    style = make_style(att, layer, parent_style)

    # --- BLOCK ---
    if isinstance(geo, G.InstanceReferenceGeometry):
        idef = sc.doc.InstanceDefinitions.FindId(geo.ParentIdefId)
        if idef is None:
            return
        new_x = xform * geo.Xform
        for child in idef.GetObjects():
            add_object(child, new_x, style, out,
                       key + "/" + str(child.Id), stats, True)
        return

    if isinstance(geo, G.Curve):
        if not stats['want_curves']:
            return
        if CURVE_LAYER_KEYWORDS:
            lname = layer.FullPath.lower()
            if not any(k.lower() in lname for k in CURVE_LAYER_KEYWORDS):
                return
        cur = geo
        if not xform.IsIdentity:
            cur = geo.DuplicateCurve()
            cur.Transform(xform)
        out.append({'geo': cur, 'style': style, 'key': key})
        stats['curve'] += 1
        return

    cut = to_cuttable(geo)
    if cut is None:
        if not isinstance(geo, IGNORED):
            n = geo.GetType().Name
            stats['skipped'][n] = stats['skipped'].get(n, 0) + 1
        return

    if not xform.IsIdentity:
        cut = cut.DuplicateGeometry() if hasattr(cut, "DuplicateGeometry") else cut.Duplicate()
        cut.Transform(xform)

    out.append({'geo': cut, 'style': style, 'key': key})
    stats['nested' if nested else 'direct'] += 1


def collect_targets(exclude_ids, want_curves):
    exclude = set(exclude_ids)
    out = []
    stats = {'direct': 0, 'nested': 0, 'curve': 0, 'skipped': {}, 'want_curves': want_curves}
    for o in rs.AllObjects(select=False) or []:
        if o in exclude:
            continue
        if rs.IsObjectHidden(o) or rs.IsObjectLocked(o):
            continue
        rh_obj = sc.doc.Objects.FindId(o)
        if rh_obj is None:
            continue
        add_object(rh_obj, G.Transform.Identity, None, out, str(o), stats, False)
    return out, stats


def targets_z_range(targets):
    zmin, zmax = None, None
    for t in targets:
        bb = t['geo'].GetBoundingBox(True)
        if not bb.IsValid:
            continue
        zmin = bb.Min.Z if zmin is None else min(zmin, bb.Min.Z)
        zmax = bb.Max.Z if zmax is None else max(zmax, bb.Max.Z)
    if zmin is None:
        return 0.0, 1.0
    return zmin, zmax


# ---------------------------------------------------------------
# LINE THANG: mat phang cat
# ---------------------------------------------------------------
def section_plane(crv, tol):
    """Tra ve (plane thang dung, p0, p1) hoac None neu line thang dung/qua ngan."""
    a, b = crv.PointAtStart, crv.PointAtEnd
    p0 = G.Point3d(a.X, a.Y, 0)       # phang hoa: bo qua Z cua line
    p1 = G.Point3d(b.X, b.Y, 0)
    direction = p1 - p0
    if direction.Length < tol:
        return None
    direction.Unitize()
    return G.Plane(p0, direction, G.Vector3d.ZAxis), p0, p1


def clip_curve_to_segment(c, p0, p1, tol):
    """Chi giu phan curve nam giua p0 va p1 (theo chieu dai line)."""
    d = p1 - p0
    L = d.Length
    d.Unitize()

    ts = []
    for pt in (p0, p1):
        bound = G.Plane(pt, d)
        ev = G.Intersect.Intersection.CurvePlane(c, bound, tol)
        if ev:
            for e in ev:
                ts.append(e.ParameterA)

    ts = sorted(set(ts))
    pieces = [c]
    if ts:
        splitted = c.Split(ts)
        pieces = list(splitted) if splitted else [c]

    result = []
    for pc in pieces:
        mid = pc.PointAt(pc.Domain.Mid)
        s = (mid - p0) * d
        if -tol <= s <= L + tol:
            result.append(pc)
    return result


# ---------------------------------------------------------------
# LINE CONG: extrude thang dung + unroll
# ---------------------------------------------------------------
def split_smooth(c):
    """Tach curve tai cac diem gay (khong lien tuc C1)."""
    dom = c.Domain
    ts = []
    t = dom.Min
    while True:
        res = c.GetNextDiscontinuity(G.Continuity.C1_continuous, t, dom.Max)
        ok, t2 = res[0], res[1]
        if not ok:
            break
        ts.append(t2)
        t = t2
    if not ts:
        return [c]
    pieces = c.Split(ts)
    return list(pieces) if pieces else [c]


def make_curve_ctx(crv, zr, tol):
    """Tao mat extrude thang dung theo section line cong."""
    pc = G.Curve.ProjectToPlane(crv, G.Plane.WorldXY)
    if pc is None:
        return None
    pc = pc.DuplicateCurve()
    margin = max(1.0, (zr[1] - zr[0]) * 0.05)
    zlow = zr[0] - margin
    height = (zr[1] - zr[0]) + 2 * margin
    pc.Translate(G.Vector3d(0, 0, zlow))

    breps = []
    for piece in split_smooth(pc):
        srf = G.Surface.CreateExtrusion(piece, G.Vector3d(0, 0, height))
        if srf:
            breps.append(srf.ToBrep())
    if not breps:
        return None

    joined = G.Brep.JoinBreps(List[G.Brep](breps), tol)
    if joined and len(joined) > 0:
        breps = list(joined)

    return {'pc': pc, 'zlow': zlow, 'height': height, 'breps': breps, 'mesh': None,
            'L': pc.GetLength(),
            'unroll_brep': breps[0] if len(breps) == 1 else None,
            'unroll_ok': None}


def ctx_mesh(ctx):
    if ctx['mesh'] is None:
        m = G.Mesh()
        for b in ctx['breps']:
            ms = G.Mesh.CreateFromBrep(b, G.MeshingParameters.QualityRenderMesh)
            if ms:
                for x in ms:
                    m.Append(x)
        ctx['mesh'] = m
    return ctx['mesh']


def curve_section_curves(geo, ctx, tol):
    """Giao doi tuong voi mat extrude (curve 3D nam tren mat extrude)."""
    curves = []
    if isinstance(geo, G.Brep):
        for sb in ctx['breps']:
            res = G.Intersect.Intersection.BrepBrep(geo, sb, tol)
            if res[0] and res[1]:
                curves.extend(res[1])
    elif isinstance(geo, G.Mesh):
        try:
            res = G.Intersect.Intersection.MeshMeshAccurate(geo, ctx_mesh(ctx), tol)
            if res:
                for pl in res:
                    if hasattr(pl, "ToNurbsCurve"):
                        curves.append(pl.ToNurbsCurve())
        except Exception:
            pass
    return curves


def unroll_curve(c, ctx, base_pt, tol):
    """Map curve 3D tren mat extrude -> (s, z) tai base_pt. Tra ve PolylineCurve hoac None."""
    pc = ctx['pc']
    dom_min = pc.Domain.Min
    max_edge = max(ctx['L'] / float(UNROLL_SAMPLES), tol * 5)

    def map_pt(P):
        res = pc.ClosestPoint(G.Point3d(P.X, P.Y, ctx['zlow']))
        t = res[1]
        if t - dom_min < 1e-12:
            s = 0.0
        else:
            s = pc.GetLength(G.Interval(dom_min, t))
        return G.Point3d(base_pt.X + s, base_pt.Y + P.Z, 0)

    pts = []
    for piece in split_smooth(c):
        plen = piece.GetLength()
        n = max(1, int(math.ceil(plen / max_edge)))
        params = piece.DivideByCount(n, True)
        if not params:
            params = [piece.Domain.Min, piece.Domain.Max]
        for t in params:
            p = map_pt(piece.PointAt(t))
            if pts and pts[-1].DistanceTo(p) < tol * 0.1:
                continue
            pts.append(p)

    if len(pts) < 2:
        return None
    if c.IsClosed and len(pts) > 2:
        pts[-1] = pts[0]
    return G.PolylineCurve(List[G.Point3d](pts))


def curve_hits_plane(c, ctx, tol):
    """Giao curve voi mat phang cat (line thang), chi lay phan nam trong doan line.
    Tra ve (list diem, list curve nam trong mat cat)."""
    pts, ovs = [], []
    ev = G.Intersect.Intersection.CurvePlane(c, ctx['plane'], tol)
    if not ev:
        return pts, ovs
    p0, p1 = ctx['p0'], ctx['p1']
    d = p1 - p0
    L = d.Length
    d.Unitize()
    for e in ev:
        if e.IsPoint:
            sdist = (e.PointA - p0) * d
            if -tol <= sdist <= L + tol:
                pts.append(e.PointA)
        elif e.IsOverlap:
            part = c.Trim(e.OverlapA)
            if part:
                for pp in clip_curve_to_segment(part, p0, p1, tol):
                    ovs.append(pp)
    return pts, ovs


def curve_hits_surface(c, ctx, tol):
    """Giao curve voi mat extrude thang dung (line cong)."""
    pts, ovs = [], []
    for b in ctx['breps']:
        for f in b.Faces:
            ev = G.Intersect.Intersection.CurveSurface(c, f, tol, tol)
            if not ev:
                continue
            for e in ev:
                if e.IsPoint:
                    if not any(q.DistanceTo(e.PointA) < tol for q in pts):   # bo diem trung tai cot
                        pts.append(e.PointA)
                elif e.IsOverlap:
                    part = c.Trim(e.OverlapA)
                    if part:
                        ovs.append(part)
    return pts, ovs


def map_point(P, ctx, base_pt):
    """Diem tren mat extrude -> (s, z) tai base_pt (chinh xac, khong can Unroller)."""
    pc = ctx['pc']
    t = pc.ClosestPoint(G.Point3d(P.X, P.Y, ctx['zlow']))[1]
    dom_min = pc.Domain.Min
    sdist = 0.0 if t - dom_min < 1e-12 else pc.GetLength(G.Interval(dom_min, t))
    return G.Point3d(base_pt.X + sdist, base_pt.Y + P.Z, 0)


def try_unroll(curves, ctx, base_pt, tol):
    """Unroll bang Rhino Unroller. Tra ve list curve da orient tai base_pt,
    hoac None neu that bai. (curves = [] dung de kiem tra be mat co unroll duoc khong)"""
    brep = ctx.get('unroll_brep')
    if brep is None:
        return None
    pc = ctx['pc']
    L = ctx['L']
    sS, sE = L * 0.001, L * 0.999
    zmid = ctx['zlow'] + ctx['height'] * 0.5
    ztop = zmid + ctx['height'] * 0.25
    try:
        pS = pc.PointAt(pc.LengthParameter(sS)[1])
        pE = pc.PointAt(pc.LengthParameter(sE)[1])
        S = G.Point3d(pS.X, pS.Y, zmid)      # diem goc (s = sS)
        T = G.Point3d(pS.X, pS.Y, ztop)      # diem chi huong "len" (Z)
        E = G.Point3d(pE.X, pE.Y, zmid)      # diem chi huong "doc theo line"

        u = G.Unroller(brep)
        try:
            u.AbsoluteTolerance = tol
        except Exception:
            pass
        for c in curves:
            u.AddFollowingGeometry(c)
        u.AddFollowingGeometry(S)
        u.AddFollowingGeometry(T)
        u.AddFollowingGeometry(E)
        res = u.PerformUnroll()
        out_curves, out_pts = res[1], res[2]
    except Exception:
        return None

    if out_pts is None or len(out_pts) != 3:
        return None
    if len(curves) != (len(out_curves) if out_curves is not None else 0):
        return None

    uS, uT, uE = out_pts[0], out_pts[1], out_pts[2]
    xdir = uE - uS
    ydir = uT - uS
    if xdir.Length < 1e-9 or ydir.Length < 1e-9:
        return None
    xdir.Unitize()
    ydir.Unitize()
    origin = uS - xdir * sS - ydir * zmid            # vi tri (s=0, z=0) trong khong gian unroll
    src_plane = G.Plane(origin, xdir, ydir)
    dst_plane = G.Plane(base_pt, G.Vector3d.XAxis, G.Vector3d.YAxis)
    xf = G.Transform.PlaneToPlane(src_plane, dst_plane)   # tu xu ly truong hop unroll bi lat guong

    mapped = []
    for oc in out_curves or []:
        oc = oc.DuplicateCurve()
        oc.Transform(xf)
        mapped.append(oc)
    return mapped


def unroll_list(curves, ctx, base_pt, tol):
    """Unroll ca danh sach 1 lan; neu loi thi chia doi de tim curve gay loi.
    Curve khong unroll duoc se dung cach lay mau (fallback). Tra ve (list, so fallback)."""
    if not curves:
        return [], 0
    if ctx.get('unroll_ok') is False:
        return [unroll_curve(c, ctx, base_pt, tol) for c in curves], len(curves)

    res = try_unroll(curves, ctx, base_pt, tol)
    if res is not None:
        return res, 0

    if ctx.get('unroll_ok') is None:                 # be mat co unroll duoc khong?
        ctx['unroll_ok'] = (try_unroll([], ctx, base_pt, tol) is not None)
        if not ctx['unroll_ok']:
            return [unroll_curve(c, ctx, base_pt, tol) for c in curves], len(curves)

    if len(curves) == 1:
        return [unroll_curve(curves[0], ctx, base_pt, tol)], 1

    mid = len(curves) // 2
    a, fa = unroll_list(curves[:mid], ctx, base_pt, tol)
    b, fb = unroll_list(curves[mid:], ctx, base_pt, tol)
    return a + b, fa + fb


# ---------------------------------------------------------------
# JOIN + HATCH
# ---------------------------------------------------------------
def get_hatch_rule(layer_path):
    name = layer_path.lower()
    if "beton" in name:
        return ("Ansi31", 1.0, None)
    if "steel" in name:
        return ("Ansi31", 0.5, None)
    return ("Solid", 1.0, SOLID_COLOR)


_PAT_CACHE = {}


def find_pattern_index(pat_name):
    key = pat_name.lower()
    if key in _PAT_CACHE:
        return _PAT_CACHE[key]
    idx = sc.doc.HatchPatterns.Find(pat_name, True)
    if idx < 0:
        print("Khong tim thay hatch pattern '{}', dung 'Hatch1' thay the".format(pat_name))
        idx = sc.doc.HatchPatterns.Find("Hatch1", True)
        if idx < 0:
            idx = 0
    _PAT_CACHE[key] = idx
    return idx


def hatch_loops(loops, style, tol):
    """Tao hatch tu cac loop kin (loop long nhau -> island). Tra ve so hatch tao ra."""
    pat_name, scale, color = get_hatch_rule(style['layer'])
    pat_index = find_pattern_index(pat_name)
    hatches = G.Hatch.Create(loops, pat_index, HATCH_ROTATION, scale, tol)
    n = 0
    if hatches:
        for h in hatches:
            hid = sc.doc.Objects.AddHatch(h)
            if hid == System.Guid.Empty:
                continue
            copy_style(hid, style)
            if color is not None:
                rs.ObjectColorSource(hid, 1)
                rs.ObjectColor(hid, color)
            n += 1
    return n


def region_priority(item):
    """Khoa uu tien: item co khoa NHO hon se nam TREN (duoc hatch day du),
    item khac bi tru phan chong. Mac dinh: dien tich nho hon thang."""
    return item['area']


def bbox_overlap(a, b, tol):
    return not (a.Max.X < b.Min.X - tol or b.Max.X < a.Min.X - tol or
                a.Max.Y < b.Min.Y - tol or b.Max.Y < a.Min.Y - tol)


def same_region(a, b, tol):
    """2 vung gan nhu trung nhau (cung bbox + cung dien tich)."""
    t = tol * 5
    return (abs(a['bbox'].Min.X - b['bbox'].Min.X) < t and
            abs(a['bbox'].Min.Y - b['bbox'].Min.Y) < t and
            abs(a['bbox'].Max.X - b['bbox'].Max.X) < t and
            abs(a['bbox'].Max.Y - b['bbox'].Max.Y) < t and
            abs(a['area'] - b['area']) <= max(tol * tol * 100, 1e-6 * max(a['area'], b['area'])))


def build_region_items(curves, style, tol):
    """Tu cac curve kin (cung nhom) tao danh sach vung: outer + holes."""
    items = []
    breps = None
    try:
        breps = G.Brep.CreatePlanarBreps(List[G.Curve](curves), tol)
    except Exception:
        breps = None

    if breps:
        for b in breps:
            outer, holes = None, []
            for lp in b.Loops:
                c = lp.To3dCurve()
                if c is None:
                    continue
                if lp.LoopType == G.BrepLoopType.Outer:
                    outer = c
                elif lp.LoopType == G.BrepLoopType.Inner:
                    holes.append(c)
            if outer is None:
                continue
            amp = G.AreaMassProperties.Compute(b)
            items.append({'outer': outer, 'holes': holes, 'style': style,
                          'area': amp.Area if amp else 0.0,
                          'bbox': outer.GetBoundingBox(True)})
    else:
        for c in curves:                      # fallback: moi curve la 1 vung rieng
            amp = G.AreaMassProperties.Compute(c)
            items.append({'outer': c, 'holes': [], 'style': style,
                          'area': amp.Area if amp else 0.0,
                          'bbox': c.GetBoundingBox(True)})
    return items


def hatch_without_overlap(items, tol):
    """Hatch cac vung sao cho khong chong len nhau. Tra ve (so hatch, so vung bi tru)."""
    items = sorted(items, key=region_priority)
    n_hatch, n_trim = 0, 0

    for i, it in enumerate(items):
        subs = list(it['holes'])
        trimmed = False
        for h in items[:i]:                       # cac vung uu tien cao hon
            if not bbox_overlap(it['bbox'], h['bbox'], tol):
                continue
            # bo qua vung trung voi chinh lo rong cua it (tranh tru 2 lan)
            dup = False
            for hole in it['holes']:
                hb = hole.GetBoundingBox(True)
                amp = G.AreaMassProperties.Compute(hole)
                if (amp and abs(hb.Min.X - h['bbox'].Min.X) < tol * 5 and
                        abs(hb.Min.Y - h['bbox'].Min.Y) < tol * 5 and
                        abs(hb.Max.X - h['bbox'].Max.X) < tol * 5 and
                        abs(hb.Max.Y - h['bbox'].Max.Y) < tol * 5 and
                        abs(amp.Area - h['area']) <= 1e-6 * max(amp.Area, h['area'])):
                    dup = True
                    break
            if dup:
                trimmed = True
                continue
            subs.append(h['outer'])
            trimmed = True

        if not subs:
            loops = [it['outer']]
        else:
            try:
                res = G.Curve.CreateBooleanDifference(it['outer'], List[G.Curve](subs), tol)
            except Exception:
                res = None
            if res is None:
                loops = [it['outer']] + it['holes']   # that bai -> hatch day du (khong tru)
                trimmed = False
            else:
                loops = list(res)

        if not loops:                                  # bi phu kin hoan toan
            n_trim += 1
            continue
        if trimmed:
            n_trim += 1
        n_hatch += hatch_loops(loops, it['style'], tol)

    return n_hatch, n_trim


def join_and_hatch(groups, tol, do_hatch, close_open, avoid_overlap):
    """groups: dict key -> {'ids': [...], 'style': style}
    Tra ve (n_join, n_hatch, n_open, n_closed, n_trim)."""
    n_join, n_hatch, n_open, n_closed, n_trim = 0, 0, 0, 0, 0
    region_sets = []                                  # (closed_curves, style)

    for key, g in groups.items():
        ids = g['ids']
        style = g['style']

        joined = list(ids)
        if len(ids) >= 2:
            res = rs.JoinCurves(ids, delete_input=True, tolerance=tol * 2)
            if not res:
                res = rs.JoinCurves(ids, delete_input=True, tolerance=tol * 10)
            if res:
                joined = list(res)

        closed_crvs = []
        for j in joined:
            copy_style(j, style)
            n_join += 1
            c = rs.coercecurve(j)
            if c is None:
                continue
            if c.IsClosed and rs.IsCurvePlanar(j):
                closed_crvs.append(c)
                continue

            # --- curve con ho: dong kin lai ---
            if close_open and rs.IsCurvePlanar(j):
                c2 = c.DuplicateCurve()
                gap = c2.PointAtStart.DistanceTo(c2.PointAtEnd)
                closed_ok = False
                if gap <= tol * 10:
                    closed_ok = c2.MakeClosed(tol * 10)
                elif gap > tol:
                    seg = G.LineCurve(c2.PointAtEnd, c2.PointAtStart)
                    jr = G.Curve.JoinCurves(List[G.Curve]([c2, seg]), tol * 2)
                    if jr and len(jr) == 1 and jr[0].IsClosed:
                        c2 = jr[0]
                        closed_ok = True
                if closed_ok and c2.IsClosed:
                    if sc.doc.Objects.Replace(j, c2):
                        closed_crvs.append(c2)
                        n_closed += 1
                        continue
            n_open += 1

        if closed_crvs:
            region_sets.append((closed_crvs, style))

    if do_hatch and region_sets:
        if avoid_overlap:
            items = []
            for crvs, style in region_sets:
                items.extend(build_region_items(crvs, style, tol))
            n_hatch, n_trim = hatch_without_overlap(items, tol)
        else:
            for crvs, style in region_sets:
                n_hatch += hatch_loops(crvs, style, tol)

    return n_join, n_hatch, n_open, n_closed, n_trim


def add_label(text, pt, height, layer, mode):
    """mode: 'middle' (giua), 'top' (giua, canh tren), 'right' (canh phai, giua)."""
    if mode == "middle":
        just = 2 + 131072
    elif mode == "top":
        just = 2 + 262144
    else:  # right
        just = 4 + 131072
    tid = rs.AddText(text, pt, height, justification=just)
    if tid and layer:
        rs.ObjectLayer(tid, layer)
    return tid


# ---------------------------------------------------------------
# CAT 1 LINE
# ---------------------------------------------------------------
def register_curve(groups, t, part, by_layer):
    """Them curve vao doc + nhom theo doi tuong/layer. Tra ve 1 neu thanh cong."""
    if part is None:
        return 0
    new_id = sc.doc.Objects.AddCurve(part)
    if new_id == System.Guid.Empty:
        return 0
    copy_style(new_id, t['style'])
    key = t['style']['layer'] if by_layer else t['key']
    if key not in groups:
        groups[key] = {'ids': [], 'style': t['style']}
    groups[key]['ids'].append(new_id)
    return 1


def cut_one_line(ctx, base_pt, do_hatch, by_layer, close_open, avoid_overlap, targets, tol):
    """ctx['mode'] = 'plane' (line thang) hoac 'curve' (line cong, unroll).
    Tra ve (so doi tuong, bbox_min, bbox_max, n_hatch, n_open, n_closed, n_trim, n_diem)."""
    groups = {}
    total = 0
    curved = (ctx['mode'] == 'curve')
    pending = []                      # (target, curve 3D) cua line cong
    extra_ids = []                    # diem + curve nam trong mat cat (khong join/hatch)
    n_pts = 0
    pending_extra = []                # (target, curve 3D) overlap cua line cong

    for t in targets:
        geo = t['geo']
        curves = None

        # --- doi tuong la CURVE: lay diem giao (hoac doan nam trong mat cat) ---
        if isinstance(geo, G.Curve):
            if curved:
                pts, ovs = curve_hits_surface(geo, ctx, tol)
                for P in pts:
                    pid = sc.doc.Objects.AddPoint(map_point(P, ctx, base_pt))
                    if pid != System.Guid.Empty:
                        copy_style(pid, t['style'])
                        extra_ids.append(pid)
                        n_pts += 1
                for oc in ovs:
                    pending_extra.append((t, oc))
            else:
                pts, ovs = curve_hits_plane(geo, ctx, tol)
                for P in pts:
                    P2 = G.Point3d(P.X, P.Y, P.Z)
                    P2.Transform(ctx['xform'])
                    pid = sc.doc.Objects.AddPoint(P2)
                    if pid != System.Guid.Empty:
                        copy_style(pid, t['style'])
                        extra_ids.append(pid)
                        n_pts += 1
                for oc in ovs:
                    oc = oc.DuplicateCurve()
                    oc.Transform(ctx['xform'])
                    cid = sc.doc.Objects.AddCurve(oc)
                    if cid != System.Guid.Empty:
                        copy_style(cid, t['style'])
                        extra_ids.append(cid)
            continue

        if curved:
            curves = curve_section_curves(geo, ctx, tol)
        elif isinstance(geo, G.Brep):
            res = G.Intersect.Intersection.BrepPlane(geo, ctx['plane'], tol)
            if res[0]:
                curves = res[1]
        elif isinstance(geo, G.Mesh):
            pls = G.Intersect.Intersection.MeshPlane(geo, ctx['plane'])
            if pls:
                curves = [pl.ToNurbsCurve() for pl in pls]

        if not curves:
            continue

        if curved:
            for c in curves:
                pending.append((t, c))
        else:
            for c in curves:
                for part in clip_curve_to_segment(c, ctx['p0'], ctx['p1'], tol):
                    total += register_curve(groups, t, part, by_layer)

    # --- line cong: unroll bang Rhino Unroller (giu nguyen curve) ---
    if curved and pending:
        mapped, n_fb = unroll_list([c for (_, c) in pending], ctx, base_pt, tol)
        for (t, _), part in zip(pending, mapped):
            total += register_curve(groups, t, part, by_layer)
        if n_fb:
            print("Canh bao: {} curve khong unroll duoc bang Unroller, dung cach lay mau thay the".format(n_fb))

    if curved and pending_extra:
        mapped_x, _ = unroll_list([c for (_, c) in pending_extra], ctx, base_pt, tol)
        for (t, _), part in zip(pending_extra, mapped_x):
            if part is None:
                continue
            cid = sc.doc.Objects.AddCurve(part)
            if cid != System.Guid.Empty:
                copy_style(cid, t['style'])
                extra_ids.append(cid)

    if not total and not extra_ids:
        return 0, None, None, 0, 0, 0, 0, 0

    all_ids = []
    for g in groups.values():
        if not curved:                       # line thang: orient bang transform
            moved = rs.TransformObjects(g['ids'], ctx['xform'], copy=False)
            if moved:
                g['ids'] = list(moved)
        all_ids.extend(g['ids'])

    bb = rs.BoundingBox(all_ids + extra_ids)
    bb_min, bb_max = (bb[0], bb[6]) if bb else (None, None)

    n_hatch, n_open, n_closed, n_trim = 0, 0, 0, 0
    if do_hatch:
        _, n_hatch, n_open, n_closed, n_trim = join_and_hatch(
            groups, tol, True, close_open, avoid_overlap)

    return total + len(extra_ids), bb_min, bb_max, n_hatch, n_open, n_closed, n_trim, n_pts


def flat_tangent(v):
    v = G.Vector3d(v.X, v.Y, 0)
    if v.Length < 1e-9:
        return G.Vector3d(1, 0, 0)
    v.Unitize()
    return v


def fix_direction(crv):
    """Dao chieu line neu can: ngang -> di tu TRAI sang PHAI; gan thang dung -> TREN xuong DUOI.
    Dua theo day cung (chord) da phang hoa. Tra ve (curve, da_dao_chieu)."""
    a, b = crv.PointAtStart, crv.PointAtEnd
    dx, dy = b.X - a.X, b.Y - a.Y
    if abs(dx) >= abs(dy):
        need_reverse = dx < 0          # ngang: start phai o ben trai
    else:
        need_reverse = dy > 0          # doc: start phai o ben tren
    if not need_reverse:
        return crv, False
    c2 = crv.DuplicateCurve()
    c2.Reverse()
    return c2, True


def position_key(line_id):
    """Khoa sap xep theo vi tri: trai -> phai (X tang), bang nhau thi tren -> duoi (Y giam)."""
    c = rs.coercecurve(line_id)
    m = c.PointAt(c.Domain.Mid)
    return (round(m.X, 6), -round(m.Y, 6))


# ---------------------------------------------------------------
# CHUONG TRINH CHINH
# ---------------------------------------------------------------
def section_multi():
    line_ids = rs.GetObjects("Chon cac duong section line (thu tu chon = thu tu danh so)",
                             rs.filter.curve, preselect=True, minimum_count=1)
    if not line_ids:
        return

    opts = rs.GetBoolean("Tuy chon mat cat",
                         (("Hatch", "No", "Yes"),
                          ("GomTheo", "DoiTuong", "Layer"),
                          ("DuongCaoDo0", "No", "Yes"),
                          ("OrientLine", "No", "Yes"),
                          ("HuongCat", "TheoChieuVe", "TraiPhai_TrenDuoi"),
                          ("ThuTu", "ChonTruoc", "ViTri"),
                          ("DongKin", "No", "Yes"),
                          ("TranhChong", "No", "Yes"),
                          ("CatCurve", "No", "Yes")),
                         (True, False, True, False, True, False, True, True, True))
    if opts is None:
        return
    do_hatch, by_layer, draw_datum, orient_line, auto_dir, sort_pos, close_open, avoid_overlap, cut_curves = opts

    if sort_pos:                                   # danh so theo vi tri
        line_ids = sorted(line_ids, key=position_key)

    start_pt = rs.GetPoint("Chon diem dat mat cat dau tien (Enter = goc 0,0,0)")
    if start_pt is None:
        start_pt = G.Point3d(0, 0, 0)
    else:
        start_pt = G.Point3d(start_pt.X, start_pt.Y, 0)

    lengths = [rs.CurveLength(i) for i in line_ids]
    avg_len = sum(lengths) / len(lengths)

    text_h = rs.GetReal("Chieu cao text", avg_len * 0.03, 0.0001)
    if text_h is None:
        return
    gap = rs.GetReal("Khoang cach giua cac mat cat", avg_len * 0.2, 0)
    if gap is None:
        return

    rs.EnableRedraw(False)
    try:
        targets, stats = collect_targets(line_ids, cut_curves)
        print("Doi tuong cat duoc: {} truc tiep + {} nam trong block | {} curve".format(
            stats['direct'], stats['nested'], stats['curve']))
        if stats['skipped']:
            print("Bo qua (khong ho tro): " + ", ".join(
                "{} x{}".format(k, v) for k, v in stats['skipped'].items()))
        if not targets:
            print("Khong tim thay doi tuong de cat")
            return

        tol = sc.doc.ModelAbsoluteTolerance
        zr = targets_z_range(targets)
        if TEXT_LAYER and not rs.IsLayer(TEXT_LAYER):
            rs.AddLayer(TEXT_LAYER)

        x_cursor = start_pt.X
        n_ok, n_empty, n_curved = 0, 0, 0
        sum_hatch, sum_open, sum_closed, sum_trim, sum_pts = 0, 0, 0, 0, 0
        off = text_h * 1.5

        for idx, line_id in enumerate(line_ids):
            number = START_NUMBER + idx
            crv = rs.coercecurve(line_id)
            if auto_dir:
                crv, _ = fix_direction(crv)
            line_layer = TEXT_LAYER if TEXT_LAYER else rs.ObjectLayer(line_id)
            base_pt = G.Point3d(x_cursor, start_pt.Y, 0)
            target_plane = G.Plane(base_pt, G.Vector3d.XAxis, G.Vector3d.YAxis)

            # --- Tao context cat: thang (mat phang) hoac cong (extrude + unroll) ---
            if crv.IsLinear(tol * 10):
                sp = section_plane(crv, tol)
                if sp is None:
                    print("Section {}: line thang dung/qua ngan, bo qua".format(number))
                    continue
                plane, p0, p1 = sp
                ctx = {'mode': 'plane', 'plane': plane, 'p0': p0, 'p1': p1,
                       'xform': G.Transform.PlaneToPlane(plane, target_plane)}
                L = p0.DistanceTo(p1)
            else:
                ctx = make_curve_ctx(crv, zr, tol)
                if ctx is None:
                    print("Section {}: khong tao duoc mat extrude cho line cong".format(number))
                    continue
                ctx['mode'] = 'curve'
                L = ctx['L']
                n_curved += 1

            # --- Ghi chu o 2 dau section line (tren model) ---
            a, b = crv.PointAtStart, crv.PointAtEnd
            ta = flat_tangent(crv.TangentAtStart)
            tb = flat_tangent(crv.TangentAtEnd)
            lbl = LINE_LABEL_FMT.format(n=number)
            for pt in (a - ta * off, b + tb * off):
                add_label(lbl, G.Point3d(pt.X, pt.Y, pt.Z), text_h, line_layer, "middle")

            # --- Cat + orient / unroll ---
            cnt, bb_min, bb_max, n_hatch, n_open, n_closed, n_trim, n_pts = cut_one_line(
                ctx, base_pt, do_hatch, by_layer, close_open, avoid_overlap, targets, tol)

            if cnt == 0:
                n_empty += 1
                print("Section {}: khong cat duoc doi tuong nao".format(number))
                continue

            n_ok += 1
            sum_hatch += n_hatch
            sum_open += n_open
            sum_closed += n_closed
            sum_trim += n_trim
            sum_pts += n_pts
            y_low = bb_min.Y

            # --- Duong goc cao do 0 tai diem dat section ---
            if draw_datum:
                datum_id = rs.AddLine(base_pt, G.Point3d(x_cursor + L, base_pt.Y, 0))
                if datum_id:
                    copy_style(datum_id, object_style(line_id))
                add_label(DATUM_LABEL, G.Point3d(x_cursor - off, base_pt.Y, 0),
                          text_h, line_layer, "right")
                y_low = min(y_low, base_pt.Y)

            # --- Ve lai section line (da duoi thang) ---
            if orient_line:
                y_line = base_pt.Y + a.Z
                lid = rs.AddLine(G.Point3d(x_cursor, y_line, 0),
                                 G.Point3d(x_cursor + L, y_line, 0))
                if lid:
                    copy_style(lid, object_style(line_id))
                add_label(lbl, G.Point3d(x_cursor - off, y_line, 0),
                          text_h, line_layer, "middle")
                add_label(lbl, G.Point3d(x_cursor + L + off, y_line, 0),
                          text_h, line_layer, "middle")
                y_low = min(y_low, y_line)

            # --- Ghi chu ben duoi mat cat ---
            label_pt = G.Point3d(x_cursor + L / 2.0, y_low - off, 0)
            add_label(SECTION_LABEL_FMT.format(n=number), label_pt,
                      text_h, line_layer, "top")

            x_cursor += L + gap
    finally:
        rs.EnableRedraw(True)

    msg = "Hoan tat: {} mat cat ({} mat cat cong da unroll)".format(n_ok, n_curved)
    if cut_curves:
        msg += " | Diem giao curve: {}".format(sum_pts)
    if n_empty:
        msg += " | {} section line khong cat duoc gi".format(n_empty)
    if do_hatch:
        msg += " | Hatch: {}".format(sum_hatch)
        if sum_closed:
            msg += " | Dong kin: {} curve".format(sum_closed)
        if avoid_overlap:
            msg += " | Vung bi tru phan chong: {}".format(sum_trim)
        if sum_open:
            msg += " | Canh bao: {} curve khong kin".format(sum_open)
    print(msg)


section_multi()