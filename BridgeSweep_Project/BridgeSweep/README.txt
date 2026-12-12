BridgeSweep - plugin Rhino 8, lenh: BridgeSweep

Hop thoai gom 2 lua chon:
  - Mat cat vuong goc voi alignment
  - Mat cat goc bat ky (cau xien): nhap goc (do) hoac chon "Lay goc tu mot duong ve";
    tuy chon giu be rong vuong goc (gian mat cat 1/sin goc)
Cung o hop thoai: khoang cach giua cac mat cat, kieu Loft, dong nap thanh solid.
Bam OK roi chon: alignment, mat cat ngang, diem dat (vi tri alignment tren mat cat).

DONG GOI
1. Cai .NET SDK (8 tro len). Can internet de tai goi RhinoCommon (NuGet).
2. Chay build.bat  ->  dist\BridgeSweep-1.0.0-rh8_0-win.yak
3. Dong Rhino. Keo file .yak vao cua so Rhino (hoac: yak install <file>), roi mo lai Rhino.
   Khong co Yak.exe: Options > Plug-ins > Install... chon bin\Release\net7.0-windows\BridgeSweep.rhp
