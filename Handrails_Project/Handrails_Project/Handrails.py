#! python3
# -*- coding: utf-8 -*-
# Handrails - tao lan can voi giao dien (Rhino 8, CPython 3, Eto.Forms)
# Lenh: Handrails
import math
import rhinoscriptsyntax as rs
import Rhino
import Rhino.UI
import Rhino.Geometry as rg
import scriptcontext as sc
import Eto.Forms as forms
import Eto.Drawing as drawing

TOL = sc.doc.ModelAbsoluteTolerance


def up_perp(n):
    """Huong 'len' = truc Z the gioi chieu len mat phang vuong goc n"""
    up = rg.Vector3d.ZAxis
    v = up - n * (up * n)
    if v.Length < 1e-6:
        up = rg.Vector3d.YAxis
        v = up - n * (up * n)
    v.Unitize()
    return v


def pick_curves(msg):
    ids = rs.GetObjects(msg, rs.filter.curve)
    if not ids:
        return None
    return [rs.coercecurve(i) for i in ids]


def source_plane(curves, base_pt):
    ok, pl = curves[0].TryGetPlane()
    if not ok:
        return None
    n = pl.ZAxis
    # Phap tuyen cua TryGetPlane phu thuoc huong curve -> khong on dinh.
    # Ep phap tuyen huong ve phia nguoi nhin (viewport dang active)
    # de truc X cua profile luon la phia "ben phai" nhu tren man hinh.
    cam_dir = sc.doc.Views.ActiveView.ActiveViewport.CameraDirection
    if n * cam_dir > 0:
        n = -n
    yv = up_perp(n)
    xv = rg.Vector3d.CrossProduct(yv, n)
    return rg.Plane(rg.Point3d(base_pt), xv, yv)


def target_plane(p, tan, mode, flip):
    """mode 'Perp': mat phang vuong goc alignment (tiet dien thanh)
       mode 'Parallel': mat phang dung chua alignment (hinh chieu dung ban ma)"""
    if mode == "Perp":
        yv = up_perp(tan)
        xv = rg.Vector3d.CrossProduct(yv, tan)
    else:
        # truc X cua ban ma chay THEO chieu alignment (hinh chieu ngang),
        # truc Y la phuong thang dung -> khong bi lat guong
        yv = rg.Vector3d.ZAxis
        xv = rg.Vector3d(tan.X, tan.Y, 0.0)
        if xv.Length < 1e-6:
            xv = rg.Vector3d.XAxis
        xv.Unitize()
    if flip:
        xv = -xv
    return rg.Plane(p, xv, yv)


def contains(a, b, plane):
    """True neu loop a chua loop b"""
    rel = rg.Curve.PlanarClosedCurveRelationship(a, b, plane, TOL)
    return rel == rg.RegionContainment.BInsideA


def extrude_loop(loop, n, length):
    """Dun 1 loop kin thanh solid, doi xung 2 ben mat phang"""
    bs = rg.Brep.CreatePlanarBreps(loop, TOL)
    if not bs:
        return None
    p0 = loop.PointAtStart
    path = rg.LineCurve(p0, p0 + n * length)
    s = bs[0].Faces[0].CreateExtrusion(path, True)
    if not s:
        return None
    s.Translate(-n * (length / 2.0))
    if s.SolidOrientation == rg.BrepSolidOrientation.Inward:
        s.Flip()
    return s


def build_geometry(curves, tgt, thickness):
    """curves da o tren mat phang tgt. Tra ve list Brep (solid co lo) hoac curve."""
    # 1. ep tat ca curve ve CUNG mot mat phang (tranh lo bi lech mat phang)
    proj = []
    for c in curves:
        pc = rg.Curve.ProjectToPlane(c, tgt)
        if pc:
            proj.append(pc)

    # 2. noi cac doan roi thanh loop kin
    joined = rg.Curve.JoinCurves(proj, TOL)
    loops = [c for c in joined if c.IsClosed]
    if not loops:
        return list(proj)

    # 3. chi bang 0: chi tao mat phang co lo
    if thickness <= 0:
        bs = rg.Brep.CreatePlanarBreps(loops, TOL)
        return list(bs) if bs else list(loops)

    # 4. phan cap long nhau: depth chan = khoi ngoai, depth le = lo
    cnt = len(loops)
    areas = []
    for c in loops:
        amp = rg.AreaMassProperties.Compute(c)
        areas.append(amp.Area if amp else 0.0)
    parent = [None] * cnt
    depth = [0] * cnt
    for i in range(cnt):
        owners = [j for j in range(cnt) if j != i and contains(loops[j], loops[i], tgt)]
        depth[i] = len(owners)
        if owners:
            parent[i] = min(owners, key=lambda j: areas[j])

    n = tgt.ZAxis
    hole_len = thickness * 1.2 + 1.0       # lo dai hon thanh de cat xuyen
    result = []
    for i in range(cnt):
        if depth[i] % 2 != 0:
            continue                        # day la lo, xu ly cung khoi cha
        solid = extrude_loop(loops[i], n, thickness)
        if solid is None:
            continue
        holes = []
        for k in range(cnt):
            if parent[k] == i and depth[k] % 2 == 1:
                h = extrude_loop(loops[k], n, hole_len)
                if h:
                    holes.append(h)
        if holes:
            diff = rg.Brep.CreateBooleanDifference([solid], holes, TOL)
            if diff:
                result.extend(diff)
                continue
            print("Canh bao: khong duc duoc lo, kiem tra lai curve lo.")
        result.append(solid)
    return result


def place(curves, src, tgt, thickness, layer):
    xf = rg.Transform.PlaneToPlane(src, tgt)
    dups = []
    for c in curves:
        d = c.DuplicateCurve()
        d.Transform(xf)
        dups.append(d)

    geos = build_geometry(dups, tgt, thickness)
    ids = []
    for g in geos:
        if isinstance(g, rg.Brep):
            ids.append(sc.doc.Objects.AddBrep(g))
        else:
            ids.append(sc.doc.Objects.AddCurve(g))
    for oid in ids:
        rs.ObjectLayer(oid, layer)
    return ids


def profile_centroid(curves):
    """Tam cua loop kin lon nhat (tam ong); neu khong co thi lay tam bounding box"""
    joined = rg.Curve.JoinCurves(curves, TOL)
    best, best_a = None, -1.0
    for c in joined:
        if c.IsClosed:
            amp = rg.AreaMassProperties.Compute(c)
            if amp and amp.Area > best_a:
                best_a = amp.Area
                best = amp.Centroid
    if best is None:
        bb = rg.BoundingBox.Empty
        for c in curves:
            bb = rg.BoundingBox.Union(bb, c.GetBoundingBox(True))
        best = bb.Center
    return best


def find_hole_centers(curves, plane):
    """Tra ve tam cac lo (loop kin nam trong loop kin khac) cua hinh dang thanh"""
    proj = []
    for c in curves:
        pc = rg.Curve.ProjectToPlane(c, plane)
        if pc:
            proj.append(pc)
    joined = rg.Curve.JoinCurves(proj, TOL)
    loops = [c for c in joined if c.IsClosed]
    centers = []
    for i, li in enumerate(loops):
        depth = 0
        for j, lj in enumerate(loops):
            if j != i and contains(lj, li, plane):
                depth += 1
        if depth % 2 == 1:
            amp = rg.AreaMassProperties.Compute(li)
            if amp:
                centers.append(amp.Centroid)
    return centers


def group_profiles(curves, plane):
    """Tach cac curve da chon thanh tung hinh ong rieng: moi hinh = 1 vong ngoai
    (+ vong trong neu la ong rong). Tra ve list (cac curve, tam vong ngoai)."""
    proj = []
    for c in curves:
        pc = rg.Curve.ProjectToPlane(c, plane)
        if pc:
            proj.append(pc)
    joined = rg.Curve.JoinCurves(proj, TOL)
    loops = [c for c in joined if c.IsClosed]
    n = len(loops)
    areas = []
    for c in loops:
        amp = rg.AreaMassProperties.Compute(c)
        areas.append(amp.Area if amp else 0.0)
    parent = [None] * n
    depth = [0] * n
    for i in range(n):
        owners = [j for j in range(n) if j != i and contains(loops[j], loops[i], plane)]
        depth[i] = len(owners)
        if owners:
            parent[i] = min(owners, key=lambda j: areas[j])
    groups = []
    for i in range(n):
        if depth[i] % 2 != 0:
            continue
        members = [loops[i]]
        for k in range(n):
            if parent[k] == i and depth[k] % 2 == 1:
                members.append(loops[k])
        amp = rg.AreaMassProperties.Compute(loops[i])
        if amp:
            groups.append((members, amp.Centroid))
    return groups


def loft_solid(circles, d0, d1, ext):
    """Loft cac duong tron tai cac tram thanh ong dac (co the keo dai 2 dau)"""
    cs = [c.DuplicateCurve() for c in circles]
    if ext != 0:
        cs[0].Translate(-d0 * ext)
        cs[-1].Translate(d1 * ext)
    lofts = rg.Brep.CreateFromLoft(cs, rg.Point3d.Unset, rg.Point3d.Unset,
                                   rg.LoftType.Straight, False)
    if not lofts:
        return None
    b = lofts[0]
    capped = b.CapPlanarHoles(TOL)
    return capped if capped else b


def make_tubes(planes, cs, src, centroid, ext, layer):
    """Rai hinh ong (cs: vong ngoai + vong trong neu ong rong) tai moi thanh theo
    DUNG phep bien doi cua thanh (PlaneToPlane), roi loft lan luot qua tat ca."""
    pts = []
    for pl in planes:
        ap = rg.Point3d(centroid)
        ap.Transform(rg.Transform.PlaneToPlane(src, pl))
        pts.append(ap)

    idx = [0]
    for i in range(1, len(pts)):
        if pts[i].DistanceTo(pts[idx[-1]]) > TOL:
            idx.append(i)
    if len(idx) < 2:
        return 0

    keep = idx      # loft lan luot qua TAT CA cac tram -> ong di qua dung tung lo

    d0 = pts[keep[1]] - pts[keep[0]]
    d0.Unitize()
    d1 = pts[keep[-1]] - pts[keep[-2]]
    d1.Unitize()

    per_loop = []
    for c in cs:
        row = []
        for i in keep:
            d = c.DuplicateCurve()
            d.Transform(rg.Transform.PlaneToPlane(src, planes[i]))
            row.append(d)
        per_loop.append(row)

    outer = loft_solid(per_loop[0], d0, d1, ext)
    if outer is None:
        print("Khong loft duoc ong.")
        return 0
    result = [outer]
    if len(per_loop) > 1:                      # ong rong: tru loi
        holes = []
        for r in per_loop[1:]:
            h = loft_solid(r, d0, d1, ext + 1.0)
            if h:
                holes.append(h)
        if holes:
            diff = rg.Brep.CreateBooleanDifference([outer], holes, TOL)
            if diff:
                result = list(diff)
            else:
                print("Canh bao: khong duc duoc long ong.")
    for br in result:
        oid = sc.doc.Objects.AddBrep(br)
        rs.ObjectLayer(oid, layer)
    return 1




# =====================================================================
#  LOGIC TAO LAN CAN (nhan tham so tu giao dien)
# =====================================================================
def fit_count(x, fit):
    """fit: 0 = Gan nhat, 1 = Rut ngan, 2 = Keo dai"""
    if fit == 1:
        v = int(math.floor(x + 1e-9))
    elif fit == 2:
        v = int(math.ceil(x - 1e-9))
    else:
        v = int(math.floor(x + 0.5))
    return max(v, 0)


def build_handrails(p):
    align = p["align"]
    spacing = p["spacing"]
    base_pt = rg.Point3d(p["base_pt"][0], p["base_pt"][1], p["base_pt"][2])
    flip = p["flip"]
    fit = p["fit"]
    use_s, use_plate, use_tube = p["use_sbar"], p["use_plate"], p["use_tube"]
    bar, bar_t = p["bar"], p["bar_t"]

    # ---------- mat phang goc (dung chung 1 diem dat) ----------
    src_bar = source_plane(bar, base_pt)
    if src_bar is None:
        raise ValueError("Mặt cắt thanh thường phải là curve phẳng.")
    src_sbar = None
    if use_s:
        src_sbar = source_plane(p["sbar"], base_pt)
        if src_sbar is None:
            raise ValueError("Mặt cắt thanh đặc biệt phải là curve phẳng.")
    src_plate = None
    if use_plate:
        src_plate = source_plane(p["plate"], base_pt)
        if src_plate is None:
            raise ValueError("Hình dạng bản mã phải là curve phẳng.")

    # ---------- ong: moi phan tu = (curves, mat phang goc, tam) ----------
    tube_sets = []
    if use_tube:
        if p["tube_mode"] == 0:                       # theo tam lo
            centers = find_hole_centers(bar, src_bar)
            groups = group_profiles(p["tube"], src_bar)
            if not centers:
                raise ValueError("Không tìm thấy lỗ trong mặt cắt thanh thường.")
            if not groups:
                raise ValueError("Mặt cắt ống phải là curve kín.")
            for H in centers:
                if len(groups) == 1:
                    g = groups[0]
                else:
                    g = min(groups, key=lambda x: x[1].DistanceTo(H))
                mv = rg.Transform.Translation(H - g[1])
                cs = []
                for c in g[0]:
                    d = c.DuplicateCurve()
                    d.Transform(mv)
                    cs.append(d)
                tube_sets.append((cs, src_bar, H))
        else:                                          # theo vi tri ve
            src_tube = source_plane(p["tube"], base_pt)
            if src_tube is None:
                raise ValueError("Mặt cắt ống phải là curve phẳng.")
            for members, cen in group_profiles(p["tube"], src_tube):
                tube_sets.append((members, src_tube, cen))

    # ---------- tinh so thanh theo chieu dai ----------
    L = align.GetLength()
    if use_s:
        period = p["step"] + 1
        n_start, n_end = p["n_start"], p["n_end"]
        ratio = (L / spacing - n_start - n_end) / float(period)
        k = fit_count(ratio, fit)
        last_sp = n_start + k * period
        total = last_sp + n_end + 1
    else:
        period, n_start, n_end, last_sp = 1, 0, 0, -1
        total = fit_count(L / spacing, fit) + 1

    used = (total - 1) * spacing
    offset = (L - used) / 2.0                   # >0: rut ngan, <0: keo dai moi dau

    crv = align
    s0 = max(offset, 0.0)
    if offset < -TOL:
        ext = -offset
        c1 = align.Extend(rg.CurveEnd.Start, ext, rg.CurveExtensionStyle.Line)
        c2 = c1.Extend(rg.CurveEnd.End, ext, rg.CurveExtensionStyle.Line) if c1 else None
        if c2:
            crv = c2
        s0 = 0.0

    Lc = crv.GetLength()
    params = []
    for i in range(total):
        s = min(max(s0 + i * spacing, 0.0), Lc)
        ok, t = crv.LengthParameter(s)
        if not ok:
            t = crv.Domain.Min if s <= 0 else crv.Domain.Max
        params.append(t)

    layer_bar = "Handrails_Bars"
    layer_sbar = "Handrails_SpecialBars"
    layer_plate = "Handrails_Plates"
    layer_tube = "Handrails_Tubes"
    for l in (layer_bar, layer_sbar, layer_plate, layer_tube):
        if not rs.IsLayer(l):
            rs.AddLayer(l)

    # ---------- dat thanh / ban ma ----------
    n_bar = n_special = 0
    station_planes = []
    for i, t in enumerate(params):
        pt = crv.PointAt(t)
        tan = crv.TangentAt(t)
        tan.Unitize()
        tgt = target_plane(pt, tan, "Perp", flip)
        station_planes.append(tgt)

        special = use_s and (i >= n_start and i <= last_sp and (i - n_start) % period == 0)
        if special:
            place(p["sbar"], src_sbar, tgt, p["sbar_t"], layer_sbar)
            n_special += 1
            if use_plate:
                mode = "Parallel" if p["plate_mode"] == 0 else "Perp"
                tgt_p = target_plane(pt, tan, mode, flip)
                place(p["plate"], src_plate, tgt_p, p["plate_t"], layer_plate)
        else:
            place(bar, src_bar, tgt, bar_t, layer_bar)
            n_bar += 1

    # ---------- ong: rai tai tung thanh roi loft lan luot ----------
    n_tube = 0
    for ts in tube_sets:
        n_tube += make_tubes(station_planes, ts[0], ts[1], ts[2], p["tube_ext"], layer_tube)

    sc.doc.Views.Redraw()
    if offset > TOL:
        msg = "alignment được RÚT NGẮN {:.2f} ở mỗi đầu".format(offset)
    elif offset < -TOL:
        msg = "alignment được KÉO DÀI {:.2f} ở mỗi đầu".format(-offset)
    else:
        msg = "khớp chính xác chiều dài alignment"
    return "Đã đặt {} thanh thường + {} thanh đặc biệt (tổng {}), {} ống, khoảng cách {}, {}.".format(
        n_bar, n_special, total, n_tube, spacing, msg)


# =====================================================================
#  TRANG THAI (nho gia tri giua cac lan chay lenh)
# =====================================================================
STICKY_KEY = "Handrails_UI_State_v1"
INT_KEYS = ("step", "n_start", "n_end")

DEFAULTS = {
    "align": None, "base_pt": None,
    "bar": [], "sbar": [], "plate": [], "tube": [],
    "spacing": 100.0, "n_start": 3, "n_end": 3, "fit": 0, "flip": False,
    "bar_t": 10.0,
    "use_sbar": True, "sbar_t": 10.0, "step": 6,
    "use_plate": False, "plate_t": 8.0, "plate_mode": 0,
    "use_tube": False, "tube_mode": 0, "tube_ext": 0.0,
}


def get_state():
    st = sc.sticky.get(STICKY_KEY)
    if st is None:
        st = dict(DEFAULTS)
        for k in ("bar", "sbar", "plate", "tube"):
            st[k] = []
        sc.sticky[STICKY_KEY] = st
    # bo cac doi tuong da bi xoa khoi file
    if st["align"] is not None and not rs.IsObject(st["align"]):
        st["align"] = None
    for k in ("bar", "sbar", "plate", "tube"):
        st[k] = [i for i in st[k] if rs.IsObject(i)]
    return st


# =====================================================================
#  GIAO DIEN (Eto)
# =====================================================================
def make_label(text):
    lb = forms.Label()
    lb.Text = text
    lb.VerticalAlignment = forms.VerticalAlignment.Center
    return lb


def make_button(text, handler):
    b = forms.Button()
    b.Text = text
    b.Click += handler
    return b


def make_group(title, layout):
    g = forms.GroupBox()
    g.Text = title
    g.Content = layout
    return g


def make_layout():
    lay = forms.DynamicLayout()
    lay.DefaultSpacing = drawing.Size(8, 6)
    lay.Padding = drawing.Padding(8)
    return lay


class HandrailsDialog(forms.Dialog[bool]):
    def __init__(self, st):
        super().__init__()
        self.st = st
        self.action = None
        self.status = {}
        self.nums = {}
        self.drops = {}
        self.checks = {}
        self.group_ctrls = {}

        self.Title = "Handrails – Tạo lan can"
        self.Padding = drawing.Padding(12)
        self.Resizable = False
        self._build()
        self._apply_enable()
        self._refresh()

    # ----- tao cac dong -----
    def _pick_row(self, lay, text, key, act):
        btn = make_button("Chọn…", lambda s, e, a=act: self._finish(a))
        stat = make_label("")
        self.status[key] = stat
        lay.AddRow(make_label(text), btn, stat)
        return btn

    def _num_row(self, lay, text, key, dec=2):
        n = forms.NumericStepper()
        n.DecimalPlaces = dec
        n.MinValue = 0.0
        n.MaxValue = 1.0e9
        n.Value = float(self.st[key])
        self.nums[key] = n
        lay.AddRow(make_label(text), n)
        return n

    def _drop_row(self, lay, text, key, items):
        d = forms.DropDown()
        for t in items:
            it = forms.ListItem()
            it.Text = t
            d.Items.Add(it)
        d.SelectedIndex = int(self.st[key])
        self.drops[key] = d
        lay.AddRow(make_label(text), d)
        return d

    def _check_row(self, lay, text, key):
        cb = forms.CheckBox()
        cb.Text = text
        cb.Checked = bool(self.st[key])
        cb.CheckedChanged += lambda s, e: self._apply_enable()
        self.checks[key] = cb
        lay.AddRow(cb)
        return cb

    # ----- dung giao dien -----
    def _build(self):
        outer = forms.DynamicLayout()
        outer.DefaultSpacing = drawing.Size(8, 8)

        # 1. Alignment & diem dat
        l1 = make_layout()
        self._pick_row(l1, "Alignment", "align", "align")
        self._pick_row(l1, "Điểm đặt chung", "base_pt", "base")
        outer.AddRow(make_group("1. Alignment & điểm đặt", l1))

        # 2. Bo tri
        l2 = make_layout()
        self._num_row(l2, "Khoảng cách giữa các thanh", "spacing")
        self.n_start_ctrl = self._num_row(l2, "Số thanh thường ở đầu", "n_start", 0)
        self.n_end_ctrl = self._num_row(l2, "Số thanh thường ở cuối", "n_end", 0)
        self._drop_row(l2, "Khi chiều dài không chia vừa", "fit",
                       ["Gần nhất", "Rút ngắn", "Kéo dài"])
        self._check_row(l2, "Đảo mặt trái/phải", "flip")
        outer.AddRow(make_group("2. Bố trí thanh", l2))

        # 3. Thanh thuong
        l3 = make_layout()
        self._pick_row(l3, "Mặt cắt thanh thường", "bar", "bar")
        self._num_row(l3, "Chiều dày thanh", "bar_t")
        outer.AddRow(make_group("3. Thanh thường", l3))

        # 4. Thanh dac biet
        l4 = make_layout()
        self._check_row(l4, "Bật thanh đổi tiết diện", "use_sbar")
        b4 = self._pick_row(l4, "Mặt cắt thanh đặc biệt", "sbar", "sbar")
        c4a = self._num_row(l4, "Chiều dày thanh đặc biệt", "sbar_t")
        c4b = self._num_row(l4, "Sau bao nhiêu thanh thường", "step", 0)
        self.group_ctrls["use_sbar"] = [b4, c4a, c4b, self.n_start_ctrl, self.n_end_ctrl]
        outer.AddRow(make_group("4. Thanh đặc biệt (đổi tiết diện)", l4))

        # 5. Ban ma
        l5 = make_layout()
        self._check_row(l5, "Bật bản mã liên kết", "use_plate")
        b5 = self._pick_row(l5, "Hình dạng bản mã", "plate", "plate")
        c5a = self._num_row(l5, "Chiều dày bản mã", "plate_t")
        c5b = self._drop_row(l5, "Mặt phẳng vẽ bản mã", "plate_mode",
                             ["Song song alignment", "Vuông góc alignment"])
        self.group_ctrls["use_plate"] = [b5, c5a, c5b]
        outer.AddRow(make_group("5. Bản mã liên kết (đặt ở thanh đặc biệt)", l5))

        # 6. Ong
        l6 = make_layout()
        self._check_row(l6, "Bật ống đi qua lỗ", "use_tube")
        b6 = self._pick_row(l6, "Mặt cắt ống (đường tròn)", "tube", "tube")
        c6a = self._drop_row(l6, "Cách đặt ống", "tube_mode",
                             ["Theo tâm lỗ (tự động)", "Theo vị trí đã vẽ"])
        c6b = self._num_row(l6, "Ống nhô ra ở mỗi đầu", "tube_ext")
        self.group_ctrls["use_tube"] = [b6, c6a, c6b]
        outer.AddRow(make_group("6. Ống", l6))

        # Nut
        run_btn = make_button("Tạo lan can", lambda s, e: self._finish("run"))
        close_btn = make_button("Đóng", lambda s, e: self._finish("cancel"))
        self.DefaultButton = run_btn
        self.AbortButton = close_btn
        outer.AddSeparateRow(None, run_btn, close_btn)

        self.Content = outer

    # ----- trang thai -----
    def _apply_enable(self):
        for key, ctrls in self.group_ctrls.items():
            flag = bool(self.checks[key].Checked)
            for c in ctrls:
                c.Enabled = flag
        # so thanh dau/cuoi chi co nghia khi co thanh dac biet
        # (da gom trong group use_sbar o tren)

    def _set_status(self, key, ok, text):
        lb = self.status[key]
        lb.Text = text
        lb.TextColor = drawing.Colors.Green if ok else drawing.Colors.Red

    def _refresh(self):
        st = self.st
        self._set_status("align", st["align"] is not None,
                         "✔ đã chọn" if st["align"] is not None else "✘ chưa chọn")
        bp = st["base_pt"]
        self._set_status("base_pt", bp is not None,
                         "✔ ({:.1f}, {:.1f}, {:.1f})".format(bp[0], bp[1], bp[2]) if bp else "✘ chưa chọn")
        for k in ("bar", "sbar", "plate", "tube"):
            n = len(st[k])
            self._set_status(k, n > 0, "✔ {} curve".format(n) if n else "✘ chưa chọn")

    def _collect(self):
        for k, n in self.nums.items():
            v = float(n.Value)
            self.st[k] = int(math.floor(v + 0.5)) if k in INT_KEYS else v
        for k, d in self.drops.items():
            self.st[k] = int(d.SelectedIndex)
        for k, c in self.checks.items():
            self.st[k] = bool(c.Checked)

    def _finish(self, act):
        self._collect()
        self.action = act
        self.Close(True)


# =====================================================================
#  CHON DOI TUONG TREN MAN HINH (dialog dong lai, chon xong mo lai)
# =====================================================================
PICK_MSG = {
    "bar": "Chọn MẶT CẮT thanh thường (curve ngoài + lỗ nếu có)",
    "sbar": "Chọn MẶT CẮT thanh đặc biệt (đổi tiết diện)",
    "plate": "Chọn HÌNH DẠNG bản mã (chọn tất cả bản mã trên/dưới cùng lúc)",
    "tube": "Chọn MẶT CẮT ống (đường tròn; ống rỗng chọn thêm vòng trong)",
}


def do_pick(act, st):
    if act == "align":
        gid = rs.GetObject("Chọn ALIGNMENT của handrails", rs.filter.curve)
        if gid:
            st["align"] = gid
    elif act == "base":
        pt = rs.GetPoint("Chọn ĐIỂM ĐẶT chung (vị trí alignment so với bản vẽ mặt cắt)")
        if pt:
            st["base_pt"] = (pt.X, pt.Y, pt.Z)
    elif act in PICK_MSG:
        ids = rs.GetObjects(PICK_MSG[act], rs.filter.curve)
        if ids:
            st[act] = list(ids)
    rs.UnselectAllObjects()


def run_build(st):
    missing = []
    if st["align"] is None:
        missing.append("Alignment")
    if st["base_pt"] is None:
        missing.append("Điểm đặt chung")
    if not st["bar"]:
        missing.append("Mặt cắt thanh thường")
    if st["use_sbar"] and not st["sbar"]:
        missing.append("Mặt cắt thanh đặc biệt")
    if st["use_plate"] and not st["plate"]:
        missing.append("Hình dạng bản mã")
    if st["use_tube"] and not st["tube"]:
        missing.append("Mặt cắt ống")
    if st["spacing"] <= 0:
        missing.append("Khoảng cách phải lớn hơn 0")
    if missing:
        rs.MessageBox("Còn thiếu:\n- " + "\n- ".join(missing), 48, "Handrails")
        return False

    p = dict(st)
    p["align"] = rs.coercecurve(st["align"])
    for k in ("bar", "sbar", "plate", "tube"):
        p[k] = [c for c in (rs.coercecurve(i) for i in st[k]) if c is not None]

    sn = sc.doc.BeginUndoRecord("Handrails")
    try:
        msg = build_handrails(p)
    except ValueError as e:
        rs.MessageBox(str(e), 48, "Handrails")
        return False
    except Exception as e:
        rs.MessageBox("Lỗi: {}".format(e), 48, "Handrails")
        return False
    finally:
        sc.doc.EndUndoRecord(sn)

    Rhino.RhinoApp.WriteLine(msg)
    return True


def main():
    st = get_state()
    while True:
        dlg = HandrailsDialog(st)
        dlg.ShowModal(Rhino.UI.RhinoEtoApp.MainWindow)
        act = dlg.action
        if act is None or act == "cancel":
            return
        if act == "run":
            if run_build(st):
                return
            continue
        do_pick(act, st)


main()
