# Rhino Tools

Plugin Rhino 8 tự viết (C# + Python nhúng), phục vụ dựng hình cầu và kết cấu.

| Plugin | Lệnh | Mô tả |
|---|---|---|
| `BridgeSweep_Project/BridgeSweep` | BridgeSweep | Dựng cầu bằng sweep theo tuyến |
| `Handrails_Project/Handrails_Project` | Handrails | Tạo lan can |
| `MultiSection` | MultiSection | Cắt mặt cắt hàng loạt, xếp lên mặt phẳng XY, hatch theo layer, đánh số |

Chi tiết từng plugin xem `README.txt` trong thư mục của nó.

## Build

Cài .NET SDK 8+, chạy `build.bat` trong thư mục plugin để ra file `.yak` trong `dist/`.

## Cài đặt

Tải `.yak` hoặc bộ cài `BridgeTools_Rhino8_Setup_*.exe` ở mục **Releases**.
