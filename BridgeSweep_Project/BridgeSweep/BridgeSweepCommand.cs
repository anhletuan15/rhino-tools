using System;
using Rhino;
using Rhino.Commands;
using Rhino.DocObjects;
using Rhino.Geometry;
using Rhino.Input;
using Rhino.Input.Custom;
using Rhino.UI;

namespace BridgeSweep
{
    /// <summary>
    /// BridgeSweep: mo hop thoai chon "mat cat vuong goc" hoac "mat cat goc bat ky" va cac thong so,
    /// sau do chon alignment, mat cat, diem dat tren dong lenh.
    /// </summary>
    public class BridgeSweepCommand : Command
    {
        static BridgeOptions _opt;

        public BridgeSweepCommand()
        {
            Instance = this;
        }

        public static BridgeSweepCommand Instance { get; private set; }

        public override string EnglishName => "BridgeSweep";

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            if (_opt == null)
                _opt = new BridgeOptions { Spacing = RhinoMath.UnitScale(UnitSystem.Meters, doc.ModelUnitSystem) };

            // 1. Hop thoai
            string unit = doc.ModelUnitSystem.ToString();
            var dlg = new BridgeSweepDialog(_opt, BridgeBuilder.LoftNames, unit);
            if (!dlg.ShowModal(RhinoEtoApp.MainWindow)) return Result.Cancel;
            _opt = dlg.Options;

            // 2. Alignment
            var goA = new GetObject();
            goA.SetCommandPrompt("Chọn alignment của cầu");
            goA.GeometryFilter = ObjectType.Curve;
            goA.EnablePreSelect(false, true);
            if (goA.Get() != GetResult.Object) return Result.Cancel;
            Curve align = goA.Object(0).Curve();
            Guid alignId = goA.Object(0).ObjectId;
            if (align == null) return Result.Failure;

            // 3. Mat cat ngang
            var goS = new GetObject();
            goS.SetCommandPrompt("Chọn mặt cắt ngang cầu");
            goS.GeometryFilter = ObjectType.Curve;
            goS.EnablePreSelect(false, true);
            if (goS.Get() != GetResult.Object) return Result.Cancel;
            Curve section = goS.Object(0).Curve();
            if (section == null) return Result.Failure;
            if (goS.Object(0).ObjectId == alignId)
            {
                RhinoApp.WriteLine("Mặt cắt và alignment đang là cùng một đường.");
                return Result.Failure;
            }

            // 4. Diem dat (vi tri cua alignment tren mat cat)
            var gp = new GetPoint();
            gp.SetCommandPrompt("Chọn điểm đặt (vị trí của alignment trên mặt cắt ngang)");
            if (gp.Get() != GetResult.Point) return Result.Cancel;
            Point3d anchor = gp.Point();

            // 5. Goc
            double angle = 90.0;
            bool keepWidth = false;
            if (_opt.Skew)
            {
                keepWidth = _opt.KeepWidth;
                if (_opt.AngleFromLine)
                {
                    var goL = new GetObject();
                    goL.SetCommandPrompt("Chọn đường thể hiện phương mặt cắt xiên");
                    goL.GeometryFilter = ObjectType.Curve;
                    goL.EnablePreSelect(false, true);
                    if (goL.Get() != GetResult.Object) return Result.Cancel;
                    Curve line = goL.Object(0).Curve();
                    if (line == null || !BridgeBuilder.TryMeasureAngle(align, line, out angle))
                    {
                        RhinoApp.WriteLine("Không đo được góc từ đường đã chọn.");
                        return Result.Failure;
                    }
                    RhinoApp.WriteLine("Góc xiên đo được: {0:F2}°", angle);
                }
                else
                {
                    angle = _opt.AngleDeg;
                }
            }

            return BridgeBuilder.Build(doc, align, section, anchor, _opt.Spacing, angle, keepWidth, _opt.Cap, _opt.LoftIndex);
        }
    }
}
