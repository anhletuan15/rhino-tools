HANDRAILS - plugin Rhino 8 (giao dien tao lan can)
===================================================

YEU CAU
- Rhino 8 (Windows)
- .NET SDK 7 hoac moi hon: https://dotnet.microsoft.com/download
- Co internet lan dau build (de tai goi RhinoCommon tu NuGet)

CACH BUILD
1. Giai nen thu muc nay.
2. Dong Rhino.
3. Chay build.bat (double-click).
4. Ket qua nam trong thu muc dist\
   - dist\*.yak           : goi YAK (cai bang PackageManager hoac keo vao cua so Rhino)
   - dist\net7.0-windows\Handrails.rhp (va net48\) : plugin roi, kem Handrails.py

CACH CAI
- Cach 1 (YAK): keo file .yak vao cua so Rhino, khoi dong lai Rhino.
- Cach 2 (RHP): keo Handrails.rhp vao cua so Rhino. Handrails.py phai nam cung thu muc voi .rhp.
- Mo Rhino, go lenh:  Handrails

CACH KIEM TRA
Dong dau tien phai la:  Handrails v1.0.0: dang khoi dong script...  <duong dan>
Neu khong thay dong do thi Rhino dang dung ban cu, hay go bo plugin cu va cai lai.

NEU KHONG CHAY
- Go lenh RunPythonScript va chon file Handrails.py o dong "Handrails v1.0.0 ..." vua in ra.
  Cach nay cho biet loi nam o plugin hay o script.
- Hoac mo Handrails.py trong ScriptEditor (go ScriptEditor) va bam Run.

SUA THONG TIN GOI
- Ten, tac gia, mo ta, url: sua file manifest.yml truoc khi build.
- Phien ban: sua o manifest.yml, Handrails.csproj va HandrailsCommand.cs.
