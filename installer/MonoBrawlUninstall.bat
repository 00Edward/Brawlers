<# : Mono Brawl uninstall. Double-click this file (or use Settings > UNINSTALL in the game).
@echo off
set "SETUP_FILE=%~f0"
powershell -NoProfile -STA -ExecutionPolicy Bypass -Command "iex ((Get-Content -LiteralPath $env:SETUP_FILE) -join [char]10)"
exit /b %errorlevel%
#>

# ---------------------------------------------------------------------------
# PowerShell from here on. Shows a classic uninstall window, then:
#   1. waits for the game to close (when started from the game's Settings)
#   2. copies your music, voice recordings and settings to Documents (optional)
#   3. removes the desktop shortcut, if it points at this copy of the game
#   4. removes pygame-ce (optional, off by default: other things may use it)
#   5. sends the game folder to the Recycle Bin, so it can still be restored
# Python itself is left alone.
# ---------------------------------------------------------------------------

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName Microsoft.VisualBasic
[System.Windows.Forms.Application]::EnableVisualStyles()

$Auto = $env:MONOBRAWL_UNINSTALL_AUTO -eq "1"
# Which copy of the game: given by the game, or the folder this file sits in.
$folder = $env:MONOBRAWL_FOLDER
if (-not $folder) { $folder = Split-Path (Split-Path $env:SETUP_FILE) }
$folder = [IO.Path]::GetFullPath($folder)
$waitFor = [int]("0" + $env:MONOBRAWL_WAIT_PID)

# Never run from inside the folder being removed: carry on from a copy in TEMP.
if ($env:SETUP_FILE.StartsWith($folder, [StringComparison]::OrdinalIgnoreCase)) {
    $copy = Join-Path $env:TEMP "MonoBrawlUninstall.bat"
    Copy-Item -LiteralPath $env:SETUP_FILE -Destination $copy -Force
    $env:MONOBRAWL_FOLDER = $folder
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c `"$copy`"" -WorkingDirectory $env:TEMP -WindowStyle Hidden
    return
}

$looksRight = (Test-Path (Join-Path $folder "main.py")) -and (Test-Path (Join-Path $folder "game\sim.py"))
$isGit = Test-Path (Join-Path $folder ".git")
$saveTo = $env:MONOBRAWL_SAVE_TO
if (-not $saveTo) { $saveTo = Join-Path ([Environment]::GetFolderPath("MyDocuments")) "Mono Brawl saved" }
$script:busy = $false

# ------------------------------------------------------------------ window
$form = New-Object System.Windows.Forms.Form
$form.Text = "Mono Brawl Uninstall"
$form.ClientSize = New-Object System.Drawing.Size(560, 430)
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false
$form.StartPosition = "CenterScreen"
$form.Font = New-Object System.Drawing.Font("Segoe UI", 9)

$banner = New-Object System.Windows.Forms.Panel
$banner.Dock = "Top"
$banner.Height = 64
$banner.BackColor = [System.Drawing.Color]::FromArgb(44, 30, 62)
$form.Controls.Add($banner)
$title = New-Object System.Windows.Forms.Label
$title.Text = "MONO BRAWL"
$title.ForeColor = [System.Drawing.Color]::FromArgb(255, 214, 64)
$title.Font = New-Object System.Drawing.Font("Segoe UI", 18, [System.Drawing.FontStyle]::Bold)
$title.AutoSize = $true
$title.Location = New-Object System.Drawing.Point(16, 8)
$banner.Controls.Add($title)
$subtitle = New-Object System.Windows.Forms.Label
$subtitle.Text = "Uninstall removes the game from this PC."
$subtitle.ForeColor = [System.Drawing.Color]::FromArgb(250, 240, 220)
$subtitle.AutoSize = $true
$subtitle.Location = New-Object System.Drawing.Point(19, 42)
$banner.Controls.Add($subtitle)

$what = New-Object System.Windows.Forms.Label
$what.Location = New-Object System.Drawing.Point(16, 76)
$what.Size = New-Object System.Drawing.Size(528, 48)
$what.Text = "This sends the game folder to the Recycle Bin and removes its desktop shortcut:`n$folder"
$form.Controls.Add($what)

$keepBox = New-Object System.Windows.Forms.CheckBox
$keepBox.Text = "Keep my music, voice recordings and settings (copied to Documents\Mono Brawl saved)"
$keepBox.Checked = $true
$keepBox.AutoSize = $true
$keepBox.Location = New-Object System.Drawing.Point(16, 128)
$form.Controls.Add($keepBox)

$pygameBox = New-Object System.Windows.Forms.CheckBox
$pygameBox.Text = "Also remove pygame-ce (only if nothing else on this PC uses it)"
$pygameBox.Checked = $false
$pygameBox.AutoSize = $true
$pygameBox.Location = New-Object System.Drawing.Point(16, 150)
$form.Controls.Add($pygameBox)

$warning = New-Object System.Windows.Forms.Label
$warning.Location = New-Object System.Drawing.Point(16, 174)
$warning.Size = New-Object System.Drawing.Size(528, 34)
$warning.ForeColor = [System.Drawing.Color]::FromArgb(170, 40, 40)
if (-not $looksRight) {
    $warning.Text = "This folder does not look like Mono Brawl, so nothing will be removed."
} elseif ($isGit) {
    $warning.Text = "This folder is a Git copy. Any changes not pushed to GitHub go to the Recycle Bin with it."
}
$form.Controls.Add($warning)

$bar = New-Object System.Windows.Forms.ProgressBar
$bar.Location = New-Object System.Drawing.Point(16, 212)
$bar.Size = New-Object System.Drawing.Size(528, 22)
$bar.Maximum = 1000
$form.Controls.Add($bar)

$log = New-Object System.Windows.Forms.ListBox
$log.Location = New-Object System.Drawing.Point(16, 242)
$log.Size = New-Object System.Drawing.Size(528, 140)
$log.HorizontalScrollbar = $true
$form.Controls.Add($log)

$goButton = New-Object System.Windows.Forms.Button
$goButton.Text = "Uninstall"
$goButton.Location = New-Object System.Drawing.Point(358, 392)
$goButton.Size = New-Object System.Drawing.Size(90, 28)
$goButton.Enabled = $looksRight
$form.Controls.Add($goButton)

$closeButton = New-Object System.Windows.Forms.Button
$closeButton.Text = "Cancel"
$closeButton.Location = New-Object System.Drawing.Point(454, 392)
$closeButton.Size = New-Object System.Drawing.Size(90, 28)
$form.Controls.Add($closeButton)
$form.CancelButton = $closeButton

function Pump { [System.Windows.Forms.Application]::DoEvents() }
function Write-Log($message, $value) {
    $log.Items.Add($message) | Out-Null
    $log.TopIndex = [Math]::Max(0, $log.Items.Count - 1)
    if ($null -ne $value) {
        if ($value -lt 1000) { $bar.Value = $value + 1 } else { $bar.Maximum = 1001; $bar.Value = 1001; $bar.Maximum = 1000 }
        $bar.Value = $value
    }
    Pump
}

function Find-Python {
    foreach ($candidate in @((Get-Command py -ErrorAction SilentlyContinue), (Get-Command python -ErrorAction SilentlyContinue))) {
        if ($candidate -and $candidate.Source -notlike "*WindowsApps*") { return $candidate.Source }
    }
    return $null
}

function Remove-Game {
    # 1. Wait for the game to close.
    if ($waitFor) {
        Write-Log "Waiting for Mono Brawl to close..." 50
        $game = Get-Process -Id $waitFor -ErrorAction SilentlyContinue
        $deadline = (Get-Date).AddSeconds(30)
        while ($game -and -not $game.HasExited -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 100; Pump }
    }
    # 2. Keep the player's own files.
    if ($keepBox.Checked) {
        Write-Log "Saving your music, recordings and settings to $saveTo..." 150
        New-Item -ItemType Directory -Force -Path $saveTo | Out-Null
        foreach ($name in "music", "scenes", "callouts", "settings.json") {
            $source = Join-Path $folder $name
            if (Test-Path $source) {
                Copy-Item -LiteralPath $source -Destination $saveTo -Recurse -Force
                Write-Log "  saved $name"
            }
        }
    }
    # 3. The shortcut, only if it opens this copy.
    Write-Log "Removing the desktop shortcut..." 400
    $shortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "Mono Brawl.lnk"
    if (Test-Path $shortcut) {
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
        if ($link.WorkingDirectory -and ([IO.Path]::GetFullPath($link.WorkingDirectory).TrimEnd("\") -ieq $folder.TrimEnd("\"))) {
            [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile($shortcut, "OnlyErrorDialogs", "SendToRecycleBin")
            Write-Log "  removed (it is in the Recycle Bin)"
        } else {
            Write-Log "  left alone: it opens a different copy of the game"
        }
    } else {
        Write-Log "  there was none"
    }
    # 4. pygame-ce, if asked.
    if ($pygameBox.Checked) {
        Write-Log "Removing pygame-ce..." 550
        $python = Find-Python
        if ($python) {
            & $python -m pip uninstall -y pygame-ce 2>&1 | ForEach-Object { Write-Log "  $_" }
        } else {
            Write-Log "  Python was not found, so pygame-ce was left alone"
        }
    }
    # 5. The game folder, to the Recycle Bin.
    Write-Log "Moving the game folder to the Recycle Bin..." 700
    [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory($folder, "OnlyErrorDialogs", "SendToRecycleBin")
    Write-Log "Mono Brawl has been uninstalled. Restore it from the Recycle Bin if you change your mind." 1000
    if ($keepBox.Checked) { Write-Log "Your saved files are in $saveTo" }
}

$goButton.Add_Click({
    if ($script:busy) { return }
    if (-not $Auto) {
        $answer = [System.Windows.Forms.MessageBox]::Show(
            "Uninstall Mono Brawl from`n$folder ?", "Mono Brawl Uninstall", "YesNo", "Question")
        if ($answer -ne "Yes") { return }
    }
    $script:busy = $true
    $goButton.Enabled = $false
    $keepBox.Enabled = $false
    $pygameBox.Enabled = $false
    $closeButton.Enabled = $false
    try {
        Remove-Game
        $closeButton.Text = "Close"
    } catch {
        Write-Log ("Problem: " + $_.Exception.Message)
        if (-not $Auto) {
            [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, "Mono Brawl Uninstall", "OK", "Warning") | Out-Null
        }
        $global:MonoBrawlUninstallFailed = $true
    } finally {
        $script:busy = $false
        $closeButton.Enabled = $true
        if ($Auto) { $form.Close() }
    }
})
$closeButton.Add_Click({ if (-not $script:busy) { $form.Close() } })

if ($Auto) { $form.Add_Shown({ $goButton.PerformClick(); if (-not $looksRight) { $form.Close() } }) }
[void]$form.ShowDialog()
if ($Auto) {
    $log.Items | ForEach-Object { Write-Output $_ }
    if ($global:MonoBrawlUninstallFailed -or -not $looksRight) { [Environment]::Exit(1) }
}
