using Eto.Drawing;
using Eto.Forms;

namespace BridgeSweep
{
    internal class BridgeOptions
    {
        public bool Skew;                 // false = vuong goc, true = goc bat ky
        public double AngleDeg = 90.0;
        public bool AngleFromLine;
        public bool KeepWidth;
        public double Spacing;
        public int LoftIndex;
        public bool Cap = true;
    }

    internal class BridgeSweepDialog : Dialog<bool>
    {
        readonly RadioButtonList _mode;
        readonly NumericStepper _angle;
        readonly CheckBox _fromLine;
        readonly CheckBox _keepWidth;
        readonly NumericStepper _spacing;
        readonly DropDown _loft;
        readonly CheckBox _cap;

        public BridgeOptions Options { get; private set; }

        public BridgeSweepDialog(BridgeOptions start, string[] loftNames, string unitName)
        {
            Options = start;

            Title = "BridgeSweep - Rải mặt cắt cầu";
            Resizable = false;
            Padding = new Padding(14);
            MinimumSize = new Size(440, 0);

            _mode = new RadioButtonList
            {
                Orientation = Orientation.Vertical,
                DataStore = new[] { "Mặt cắt vuông góc với alignment", "Mặt cắt góc bất kỳ (cầu xiên)" },
                SelectedIndex = start.Skew ? 1 : 0
            };

            _angle = new NumericStepper { MinValue = 1, MaxValue = 179, DecimalPlaces = 2, Increment = 1, Value = start.AngleDeg };
            _fromLine = new CheckBox { Text = "Lấy góc từ một đường vẽ (chọn sau khi bấm OK)", Checked = start.AngleFromLine };
            _keepWidth = new CheckBox { Text = "Giữ bề rộng vuông góc với alignment (giãn mặt cắt 1/sin góc)", Checked = start.KeepWidth };

            _spacing = new NumericStepper { MinValue = 0.001, DecimalPlaces = 3, Value = start.Spacing, Increment = start.Spacing / 10.0 };
            _loft = new DropDown { DataStore = loftNames, SelectedIndex = start.LoftIndex };
            _cap = new CheckBox { Text = "Đóng nắp hai đầu thành solid", Checked = start.Cap };

            _mode.SelectedIndexChanged += (s, e) => UpdateEnabled();
            _fromLine.CheckedChanged += (s, e) => UpdateEnabled();
            UpdateEnabled();

            var ok = new Button { Text = "OK" };
            var cancel = new Button { Text = "Hủy" };
            ok.Click += (s, e) =>
            {
                Options = new BridgeOptions
                {
                    Skew = _mode.SelectedIndex == 1,
                    AngleDeg = _angle.Value,
                    AngleFromLine = _fromLine.Checked == true,
                    KeepWidth = _keepWidth.Checked == true,
                    Spacing = _spacing.Value,
                    LoftIndex = _loft.SelectedIndex,
                    Cap = _cap.Checked == true
                };
                Close(true);
            };
            cancel.Click += (s, e) => Close(false);
            DefaultButton = ok;
            AbortButton = cancel;

            var layout = new DynamicLayout { Spacing = new Size(8, 8) };
            layout.AddRow(new Label { Text = "Kiểu mặt cắt:", Font = new Font(SystemFont.Bold) });
            layout.AddRow(_mode);
            layout.AddRow(new Label { Text = "Góc xiên (độ):" }, _angle);
            layout.AddRow(new Label { Text = "Góc đo từ hướng tiến của alignment, quay theo chiều kim đồng hồ. 90° = vuông góc." });
            layout.AddRow(_fromLine);
            layout.AddRow(_keepWidth);
            layout.AddRow(new Label { Text = "Khoảng cách giữa các mặt cắt (" + unitName + "):" }, _spacing);
            layout.AddRow(new Label { Text = "Kiểu Loft:" }, _loft);
            layout.AddRow(_cap);
            layout.AddSeparateRow(null, ok, cancel);
            Content = layout;
        }

        void UpdateEnabled()
        {
            bool skew = _mode.SelectedIndex == 1;
            _fromLine.Enabled = skew;
            _keepWidth.Enabled = skew;
            _angle.Enabled = skew && _fromLine.Checked != true;
        }
    }
}
