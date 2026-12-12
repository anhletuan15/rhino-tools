using System.IO;
using Rhino;
using Rhino.Commands;

namespace HandrailsPlugin
{
    // ScriptRunner: bat buoc de goi duoc RhinoApp.RunScript ben trong lenh
    [CommandStyle(Style.ScriptRunner)]
    public class HandrailsCommand : Command
    {
        public const string Version = "1.0.0";

        public HandrailsCommand()
        {
            Instance = this;
        }

        public static HandrailsCommand Instance { get; private set; }

        public override string EnglishName => "Handrails";

        protected override Result RunCommand(RhinoDoc doc, RunMode mode)
        {
            string dir = Path.GetDirectoryName(typeof(HandrailsCommand).Assembly.Location) ?? "";
            string script = Path.Combine(dir, "Handrails.py");

            RhinoApp.WriteLine("Handrails v" + Version + ": đang khởi động script... " + script);

            if (!File.Exists(script))
            {
                RhinoApp.WriteLine("Handrails: không tìm thấy Handrails.py cạnh file .rhp.");
                return Result.Failure;
            }

            bool ok = RhinoApp.RunScript("-_RunPythonScript \"" + script + "\"", false);
            if (!ok)
            {
                RhinoApp.WriteLine("Handrails: không chạy được script. Thử gõ RunPythonScript và chọn file ở dòng trên.");
                return Result.Failure;
            }
            return Result.Success;
        }
    }
}
