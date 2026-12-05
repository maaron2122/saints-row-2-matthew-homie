@echo off
title Uninstall Matthew homie mod
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0matthew_installer.ps1" uninstall
