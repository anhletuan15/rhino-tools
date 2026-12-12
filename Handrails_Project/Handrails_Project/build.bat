@echo off
setlocal
cd /d "%~dp0"

where dotnet >nul 2>nul
if errorlevel 1 goto nodotnet

set "YAK="
if exist "%ProgramFiles%\Rhino 8\System\Yak.exe" set "YAK=%ProgramFiles%\Rhino 8\System\Yak.exe"
if not defined YAK if exist "%ProgramFiles%\Rhino 8 WIP\System\Yak.exe" set "YAK=%ProgramFiles%\Rhino 8 WIP\System\Yak.exe"

if exist dist rmdir /s /q dist
dotnet build Handrails.csproj -c Release
if errorlevel 1 goto builderr

mkdir dist
for %%F in (net48 net7.0-windows) do call :stage %%F
copy /y manifest.yml dist\ >nul

if not defined YAK goto noyak
pushd dist
"%YAK%" build --platform win
if errorlevel 1 "%YAK%" build
popd
echo.
echo XONG. File .yak va .rhp nam trong thu muc dist\
goto end

:stage
mkdir "dist\%1"
copy /y "bin\Release\%1\Handrails.rhp" "dist\%1\" >nul
copy /y "bin\Release\%1\Handrails.py" "dist\%1\" >nul
exit /b 0

:noyak
echo Khong tim thay Yak.exe. Chi tao duoc file .rhp trong dist\
goto end

:nodotnet
echo Chua cai .NET SDK. Tai tai: https://dotnet.microsoft.com/download
goto end

:builderr
echo Build bi loi. Xem thong bao o tren.

:end
pause
