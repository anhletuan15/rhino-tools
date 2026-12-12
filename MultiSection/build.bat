@echo off
setlocal
cd /d "%~dp0"

set "YAK=C:\Program Files\Rhino 8\System\Yak.exe"

echo === 1. Build ===
dotnet build MultiSection.csproj -c Release
if errorlevel 1 goto :err

echo === 2. Gom file ===
if exist dist rmdir /s /q dist
mkdir dist
xcopy /e /i /y "bin\Release\net48" "dist\net48" >nul
xcopy /e /i /y "bin\Release\net7.0-windows" "dist\net7.0-windows" >nul
copy /y manifest.yml dist\ >nul

echo === 3. Dong goi .yak ===
if not exist "%YAK%" (
  echo Khong tim thay Yak.exe tai "%YAK%".
  echo Co the cai thang: keo file dist\net7.0-windows\MultiSection.rhp vao cua so Rhino.
  goto :end
)
pushd dist
"%YAK%" build --platform win
popd
echo.
echo Xong. File .yak nam trong thu muc dist\
goto :end

:err
echo Build that bai. Kiem tra da cai .NET SDK va co ket noi internet de tai goi RhinoCommon.
exit /b 1

:end
endlocal
