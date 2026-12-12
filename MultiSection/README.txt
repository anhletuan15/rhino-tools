MultiSection - plugin Rhino 8, lenh: MultiSection

Section hang loat: chon nhieu section line (thang hoac cong), cat moi doi tuong (ca trong block),
orient mat cat ve OXY xep thanh hang ngang, hatch theo layer, danh so, ghi chu.
Chi tiet cac tuy chon: xem phan mo ta o dau file Scripts\MultiSection.py

DONG GOI
1. Cai .NET SDK (8 tro len). Can internet de tai goi RhinoCommon (NuGet).
2. Chay build.bat  ->  dist\MultiSection-1.0.1-rh8_0-win.yak
3. Dong Rhino. Keo file .yak vao cua so Rhino (hoac: yak install <file>), roi mo lai Rhino.
   Khong co Yak.exe: Options > Plug-ins > Install... chon bin\Release\net7.0-windows\MultiSection.rhp

SUA TINH NANG
Sua file Scripts\MultiSection.py (script duoc nhung vao .rhp) roi chay lai build.bat.
Script cau hinh o dau file: HATCH_ROTATION, CURVE_LAYER_KEYWORDS, TEXT_LAYER...

NEU LENH KHONG PHAN HOI / BAO LOI
Lenh in ra "MultiSection v1.0.1: dang khoi dong script..." va duong dan script. Nhan F2 de xem toan bo lich su lenh.
Kiem tra rieng script: go lenh RunPythonScript, chon file duoc in ra o dong "Script: ..." de xem co chay duoc khong.
