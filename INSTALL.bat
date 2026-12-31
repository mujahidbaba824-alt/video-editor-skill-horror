@echo off
setlocal
set "SRC=%~dp0video-editor-skill-horror"
set "DST=%USERPROFILE%\.claude\skills\video-editor-skill-horror"
if not exist "%SRC%\SKILL.md" (
  echo.
  echo  Please EXTRACT the zip first: right click on the zip, "Extract All", then run INSTALL.bat again.
  echo.
  if not defined NOPAUSE pause
  exit /b 1
)
robocopy "%SRC%" "%DST%" /E /NFL /NDL /NJH /NJS >nul
if errorlevel 8 (
  echo  The files could not be copied.
  if not defined NOPAUSE pause
  exit /b 1
)
echo.
echo  DONE. The skill is installed.
echo  1. Close Claude completely and open it again.
echo  2. In the Code tab write:  horror video banao
echo.
if not defined NOPAUSE pause
exit /b 0
