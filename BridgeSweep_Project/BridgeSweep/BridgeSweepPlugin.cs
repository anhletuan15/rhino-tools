using System.Runtime.InteropServices;
using Rhino.PlugIns;

[assembly: Guid("bfd3cdef-52b2-4ae6-b1f1-4099df4c9126")]

namespace BridgeSweep
{
    public class BridgeSweepPlugin : PlugIn
    {
        public BridgeSweepPlugin()
        {
            Instance = this;
        }

        public static BridgeSweepPlugin Instance { get; private set; }
    }
}
