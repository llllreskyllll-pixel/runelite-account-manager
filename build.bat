@echo off
setlocal
set "CSC=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo Error: .NET Framework 4.x compiler not found at "%CSC%"
    pause
    exit /b 1
)

if exist "%~dp0app.ico" (
    "%CSC%" /nologo /target:winexe /optimize+ /platform:anycpu ^
        "/win32icon:%~dp0app.ico" ^
        "/out:%~dp0RuneLiteAccountManager.exe" ^
        /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.Web.Extensions.dll /r:System.Core.dll ^
        "%~dp0RuneLiteAccountManager.cs"
) else (
    "%CSC%" /nologo /target:winexe /optimize+ /platform:anycpu ^
        "/out:%~dp0RuneLiteAccountManager.exe" ^
        /r:System.Drawing.dll /r:System.Windows.Forms.dll /r:System.Web.Extensions.dll /r:System.Core.dll ^
        "%~dp0RuneLiteAccountManager.cs"
)

if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)

echo Built RuneLiteAccountManager.exe successfully!
pause
