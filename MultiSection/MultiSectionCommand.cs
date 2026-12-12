using System;
using System.IO;
using System.Linq;
using System.Reflection;
using Rhino;
using Rhino.Commands;
using Rhino.Runtime;

namespace MultiSection
{
    /// <summary>
    /// Lenh MultiSection: chay script Section hang loat (Scripts\MultiSection.py) da duoc nhung san trong plugin.
    /// Script duoc giai nen ra thu muc du lieu cua plugin moi lan chay, nen luon dung ban di kem plugin.
    /// </summary>
    public class MultiSectionCommand : Command
    {
        const string ScriptFile = "MultiSection.py";

        public MultiSectionCommand()
        {
            Instance = this;
        }

        public static MultiSectionCommand Instance { get; private set; }

        public override string EnglishName => "MultiSection";

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            RhinoApp.WriteLine("MultiSection v1.0.1: đang khởi động script...");

            string path;
            try
            {
                path = ExtractScript();
            }
            catch (Exception ex)
            {
                RhinoApp.WriteLine("Không giải nén được script: {0}", ex.Message);
                return Result.Failure;
            }

            if (path == null)
            {
                RhinoApp.WriteLine("Không tìm thấy script {0} trong plugin.", ScriptFile);
                return Result.Failure;
            }
            RhinoApp.WriteLine("Script: {0}", path);

            PythonScript py = null;
            try { py = PythonScript.Create(); } catch (Exception ex)
            {
                RhinoApp.WriteLine("Không tạo được bộ chạy Python: {0}", ex.Message);
            }

            if (py == null)
            {
                // Du phong: chay bang lenh RunPythonScript
                RhinoApp.WriteLine("Chạy bằng lệnh RunPythonScript...");
                RhinoApp.RunScript("-_RunPythonScript \"" + path + "\"", false);
                return Result.Success;
            }

            // Cho print() cua script hien tren dong lenh
            try
            {
                PropertyInfo prop = typeof(PythonScript).GetProperty("Output");
                if (prop != null && prop.PropertyType == typeof(Action<string>))
                    prop.SetValue(py, (Action<string>)(s => RhinoApp.Write(s)));
            }
            catch { }

            try
            {
                bool ok = py.ExecuteFile(path);
                if (!ok)
                    RhinoApp.WriteLine("Script kết thúc với lỗi. Nhấn F2 để xem chi tiết.");
            }
            catch (Exception ex)
            {
                RhinoApp.WriteLine("Lỗi khi chạy script: {0}", ex.Message);
                return Result.Failure;
            }

            RhinoApp.WriteLine("MultiSection: kết thúc.");
            return Result.Success;
        }

        static string ExtractScript()
        {
            Assembly asm = typeof(MultiSectionCommand).Assembly;
            string res = asm.GetManifestResourceNames()
                            .FirstOrDefault(n => n.EndsWith(ScriptFile, StringComparison.OrdinalIgnoreCase));
            if (res == null) return null;

            string dir = null;
            try { dir = MultiSectionPlugin.Instance.SettingsDirectory; } catch { }
            if (string.IsNullOrEmpty(dir))
                dir = Path.Combine(Path.GetTempPath(), "MultiSection");
            Directory.CreateDirectory(dir);

            string path = Path.Combine(dir, ScriptFile);
            using (Stream s = asm.GetManifestResourceStream(res))
            using (FileStream f = File.Create(path))
            {
                s.CopyTo(f);
            }
            return path;
        }
    }
}
