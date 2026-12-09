@echo off
setlocal
echo MODELGLOT UPDATE
set "MODELGLOT_UPDATE_DRY_RUN="
if /i "%~1"=="--dry-run" set "MODELGLOT_UPDATE_DRY_RUN=--dry-run"
set "MODELGLOT_INSTALL_REF="
set "MODELGLOT_INSTALLER_CORE_ONLY=1"
rem The installer replaces this file, so everything that must survive the
rem replacement is parsed as a single block up front. Percent expansion inside
rem the block therefore happens at parse time, before the replacement.
rem `call exit %%errorlevel%%` re-evaluates the current code at call time;
rem `exit /b` would silently drop the code inside a parenthesized block.
(
  powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; & ([scriptblock]::Create((Invoke-RestMethod 'https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.ps1'))) -Update -Ref ''" %*
  if errorlevel 1 call exit %%errorlevel%%
  if not exist "%USERPROFILE%\.modelglot\logs" mkdir "%USERPROFILE%\.modelglot\logs" >nul 2>&1
  if exist "%~dp0modelglot-optimizers.exe" (
    "%~dp0modelglot-optimizers.exe" update %MODELGLOT_UPDATE_DRY_RUN%
  ) else (
    modelglot-optimizers.exe update %MODELGLOT_UPDATE_DRY_RUN%
  )
  if errorlevel 1 (
    if errorlevel 9009 echo error: modelglot-optimizers was not found after the ModelGlot update. 1>&2
    > "%USERPROFILE%\.modelglot\logs\last-update.json" echo {"components": "failed", "core": "ok"}
    call exit %%errorlevel%%
  )
  > "%USERPROFILE%\.modelglot\logs\last-update.json" echo {"components": "ok", "core": "ok"}
  exit /b 0
)
