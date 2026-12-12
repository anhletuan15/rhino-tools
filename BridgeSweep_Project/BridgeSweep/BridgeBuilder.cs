using System;
using System.Collections.Generic;
using Rhino;
using Rhino.Commands;
using Rhino.DocObjects;
using Rhino.Geometry;

namespace BridgeSweep
{
    /// <summary>Loi dung chung cho lenh co giao dien: rai mat cat theo goc bat ky (90 do = vuong goc) roi Loft.</summary>
    internal static class BridgeBuilder
    {
        internal static readonly string[] LoftNames = { "Normal", "Loose", "Straight" };
        internal static readonly LoftType[] LoftTypes = { LoftType.Normal, LoftType.Loose, LoftType.Straight };

        internal static Result Build(RhinoDoc doc, Curve align, Curve section, Point3d anchor,
                                     double spacing, double angleDeg, bool keepWidth, bool cap, int loftIndex)
        {
            double tol = doc.ModelAbsoluteTolerance;

            double length = align.GetLength();
            int n = Math.Max(1, (int)Math.Ceiling(length / spacing - 1e-9));
            if (n > 5000)
            {
                RhinoApp.WriteLine("Quá nhiều mặt cắt ({0}). Hãy tăng khoảng cách.", n);
                return Result.Failure;
            }
            double[] ts = align.DivideByCount(n, true);
            if (ts == null || ts.Length < 2)
            {
                RhinoApp.WriteLine("Không chia được alignment.");
                return Result.Failure;
            }

            Plane src = GetSourcePlane(section, anchor, tol, out string planeName);
            RhinoApp.WriteLine("Mặt cắt nằm trên mặt phẳng {0}, góc {1:F2}°, {2} mặt cắt.", planeName, angleDeg, ts.Length);

            double theta = angleDeg * Math.PI / 180.0;
            double k = keepWidth ? 1.0 / Math.Sin(theta) : 1.0;

            var curves = new List<Curve>(ts.Length);
            foreach (double t in ts)
            {
                Point3d pt = align.PointAt(t);
                Vector3d tan = align.TangentAt(t);
                tan.Z = 0.0;
                if (tan.Length < 1e-6)
                {
                    RhinoApp.WriteLine("Alignment có đoạn thẳng đứng, không dựng được mặt cắt.");
                    return Result.Failure;
                }
                tan.Unitize();

                Vector3d xAxis = tan;
                xAxis.Rotate(-theta, Vector3d.ZAxis); // quay theo chieu kim dong ho; 90 do = vuong goc
                var target = new Plane(pt, xAxis, Vector3d.ZAxis);

                Curve c = section.DuplicateCurve();
                if (Math.Abs(k - 1.0) > 1e-9)
                    c.Transform(Transform.Scale(src, k, 1.0, 1.0));
                c.Transform(Transform.PlaneToPlane(src, target));
                curves.Add(c);
            }

            Brep[] lofts = Brep.CreateFromLoft(curves, Point3d.Unset, Point3d.Unset, LoftTypes[loftIndex], false);
            if (lofts == null || lofts.Length == 0)
            {
                RhinoApp.WriteLine("Loft thất bại. Thử đổi kiểu Loft hoặc tăng khoảng cách.");
                return Result.Failure;
            }

            if (cap && !section.IsClosed)
                RhinoApp.WriteLine("Mặt cắt chưa đóng kín nên không thể đóng nắp thành solid.");

            foreach (Brep b in lofts)
            {
                Brep brep = b;
                if (cap && section.IsClosed)
                {
                    Brep capped = brep.CapPlanarHoles(tol);
                    if (capped != null) brep = capped;
                }
                if (brep.IsSolid && brep.SolidOrientation == BrepSolidOrientation.Inward)
                    brep.Flip();

                doc.Objects.AddBrep(brep);

                if (brep.IsSolid)
                {
                    VolumeMassProperties vmp = VolumeMassProperties.Compute(brep);
                    if (vmp != null)
                    {
                        double s = RhinoMath.UnitScale(doc.ModelUnitSystem, UnitSystem.Meters);
                        RhinoApp.WriteLine("Solid: thể tích ≈ {0:F3} m³", Math.Abs(vmp.Volume) * s * s * s);
                    }
                }
                else
                {
                    RhinoApp.WriteLine("Đã tạo bề mặt loft, chưa phải solid.");
                }
            }

            doc.Views.Redraw();
            return Result.Success;
        }

        /// <summary>Do goc (do) giua mot duong ve va alignment tren mat bang, theo chieu kim dong ho tu huong tien alignment.</summary>
        internal static bool TryMeasureAngle(Curve align, Curve line, out double degrees)
        {
            degrees = 90.0;
            Transform proj = Transform.PlanarProjection(Plane.WorldXY);
            Curve a = align.DuplicateCurve();
            Curve l = line.DuplicateCurve();
            a.Transform(proj);
            l.Transform(proj);

            if (!a.ClosestPoints(l, out Point3d pa, out Point3d pl)) return false;
            if (!a.ClosestPoint(pa, out double ta)) return false;
            if (!l.ClosestPoint(pl, out double tl)) return false;

            Vector3d T = a.TangentAt(ta);
            Vector3d U = l.TangentAt(tl);
            T.Z = 0.0;
            U.Z = 0.0;
            if (T.Length < 1e-9 || U.Length < 1e-9) return false;
            T.Unitize();
            U.Unitize();

            double ccw = Vector3d.VectorAngle(T, U, Plane.WorldXY);
            double cw = 2.0 * Math.PI - ccw;
            while (cw >= Math.PI) cw -= Math.PI;
            if (cw < 0.001)
            {
                RhinoApp.WriteLine("Đường được chọn song song với alignment.");
                return false;
            }
            degrees = cw * 180.0 / Math.PI;
            return true;
        }

        /// <summary>
        /// Mat phang nguon theo mat phang chua mat cat:
        /// XY (Top) -> X,Y ; XZ (Front) -> X,Z ; YZ (Right) -> Y,Z.
        /// Truc thu nhat se thanh phuong ngang (ben phai chieu tien), truc thu hai thanh phuong dung.
        /// </summary>
        internal static Plane GetSourcePlane(Curve section, Point3d anchor, double tol, out string name)
        {
            name = "XY (Top)";
            if (section.TryGetPlane(out Plane p, tol))
            {
                Vector3d nrm = p.Normal;
                double ax = Math.Abs(nrm.X), ay = Math.Abs(nrm.Y), az = Math.Abs(nrm.Z);
                if (ay > ax && ay > az)
                {
                    name = "XZ (Front)";
                    return new Plane(anchor, Vector3d.XAxis, Vector3d.ZAxis);
                }
                if (ax > ay && ax > az)
                {
                    name = "YZ (Right)";
                    return new Plane(anchor, Vector3d.YAxis, Vector3d.ZAxis);
                }
            }
            return new Plane(anchor, Vector3d.XAxis, Vector3d.YAxis);
        }
    }
}
