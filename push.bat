@echo off
echo ==============================================
echo   Git Auto-Push Script for Windows
echo ==============================================
echo.

:: ===== CONFIGURATION =====
set REPO_URL=https://github.com/onnooffo637/AIBOT.git

:: Read token from token.txt (kept local, NOT uploaded to GitHub)
if not exist "%~dp0token.txt" (
    echo [ERROR] token.txt not found!
    echo Please create a file named 'token.txt' next to push.bat
    echo and paste your GitHub Personal Access Token inside it.
    pause
    exit /b
)
set /p GH_TOKEN=<"%~dp0token.txt"
if "%GH_TOKEN%"=="" (
    echo [ERROR] token.txt is empty! Please add your GitHub token.
    pause
    exit /b
)

set REMOTE_URL=https://%GH_TOKEN%@github.com/onnooffo637/AIBOT.git
:: ==========================

:: Check git is initialized
git status >nul 2>&1
if %errorlevel% neq 0 (
    echo Initializing Git repository...
    git init
    git branch -M main
)

:: Configure git identity
git config user.email "onnooffo637@users.noreply.github.com" >nul 2>&1
git config user.name "onnooffo637" >nul 2>&1

:: Update remote origin URL with token
echo Configuring remote origin...
git remote remove origin >nul 2>&1
git remote add origin %REMOTE_URL%

:: Fetch remote refs first (establishes remote tracking)
echo.
echo Fetching latest refs from GitHub...
git fetch origin >nul 2>&1

:: Stage all changes
echo.
echo Adding all modified and new files...
git add -A

:: Ask for commit message
echo.
set /p commit_msg="Enter commit message (or press ENTER for 'Update bot files'): "
if "%commit_msg%"=="" (
    set commit_msg=Update bot files
)

:: Commit
echo.
echo Committing changes...
git commit -m "%commit_msg%"
if %errorlevel% neq 0 (
    echo [INFO] Nothing new to commit.
)

:: Push
echo.
echo Pushing changes to GitHub...
git push -u origin main
if %errorlevel% neq 0 (
    echo.
    echo [INFO] Trying force push to fix ref conflict...
    git push -u origin main --force
    if %errorlevel% neq 0 (
        echo [ERROR] Push failed! Check your connection or token.
        pause
        exit /b
    )
)

echo.
echo ==============================================
echo   Push completed successfully!
echo ==============================================
pause
