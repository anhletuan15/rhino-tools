using System.Runtime.InteropServices;
using Rhino.PlugIns;

[assembly: Guid("4faad52d-6a84-47ca-983d-63933865b20e")]
[assembly: PlugInDescription(DescriptionType.Organization, "Handrails")]

namespace HandrailsPlugin
{
    public class HandrailsPlugIn : PlugIn
    {
        public HandrailsPlugIn()
        {
            Instance = this;
        }

        public static HandrailsPlugIn Instance { get; private set; }
    }
}
