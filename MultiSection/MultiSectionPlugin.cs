using System.Runtime.InteropServices;
using Rhino.PlugIns;

[assembly: Guid("47f91671-8f69-45ec-9ff3-e9654e4b3dc6")]

namespace MultiSection
{
    public class MultiSectionPlugin : PlugIn
    {
        public MultiSectionPlugin()
        {
            Instance = this;
        }

        public static MultiSectionPlugin Instance { get; private set; }
    }
}
