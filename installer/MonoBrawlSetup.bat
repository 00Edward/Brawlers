<# : Mono Brawl setup. Double-click this file to install the game.
@echo off
set "SETUP_FILE=%~f0"
powershell -NoProfile -STA -ExecutionPolicy Bypass -Command "iex ((Get-Content -LiteralPath $env:SETUP_FILE) -join [char]10)"
exit /b %errorlevel%
#>

# ---------------------------------------------------------------------------
# Everything below is PowerShell (built into Windows); the lines above only
# start it. It shows a classic setup window and installs, in order:
#   1. Python, if this PC does not have Python 3.10 or newer
#   2. the game itself (with git if it is installed, so UPDATE works; otherwise
#      the ZIP from GitHub)
#   3. pygame-ce, the one library the game needs
#   4. a desktop shortcut
# Nothing needs administrator rights: Python is installed just for this user.
# ---------------------------------------------------------------------------

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$PythonVersion = "3.13.1"
$PythonUrl = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-amd64.exe"
$RepoGit = "https://github.com/00Edward/Brawlers.git"
$RepoZip = "https://github.com/00Edward/Brawlers/archive/refs/heads/main.zip"
$DefaultFolder = Join-Path $env:LOCALAPPDATA "Mono Brawl"

# For testing the installer without touching a real install.
$Auto = $env:MONOBRAWL_SETUP_AUTO -eq "1"
if ($env:MONOBRAWL_SETUP_FOLDER) { $DefaultFolder = $env:MONOBRAWL_SETUP_FOLDER }

$script:cancelled = $false
$script:busy = $false
$script:gameFolder = $null
$script:python = $null

# ------------------------------------------------------------------ window
$form = New-Object System.Windows.Forms.Form
$form.Text = "Mono Brawl Setup"
$form.ClientSize = New-Object System.Drawing.Size(560, 420)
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
$subtitle.Text = "Setup installs the game and everything it needs."
$subtitle.ForeColor = [System.Drawing.Color]::FromArgb(250, 240, 220)
$subtitle.AutoSize = $true
$subtitle.Location = New-Object System.Drawing.Point(19, 42)
$banner.Controls.Add($subtitle)

$folderLabel = New-Object System.Windows.Forms.Label
$folderLabel.Text = "Install to:"
$folderLabel.AutoSize = $true
$folderLabel.Location = New-Object System.Drawing.Point(16, 80)
$form.Controls.Add($folderLabel)

$folderBox = New-Object System.Windows.Forms.TextBox
$folderBox.Text = $DefaultFolder
$folderBox.Location = New-Object System.Drawing.Point(16, 100)
$folderBox.Size = New-Object System.Drawing.Size(430, 23)
$form.Controls.Add($folderBox)

$browse = New-Object System.Windows.Forms.Button
$browse.Text = "Browse..."
$browse.Location = New-Object System.Drawing.Point(454, 99)
$browse.Size = New-Object System.Drawing.Size(90, 25)
$browse.Add_Click({
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = "Choose where to install Mono Brawl"
    if ($dialog.ShowDialog() -eq "OK") { $folderBox.Text = Join-Path $dialog.SelectedPath "Mono Brawl" }
})
$form.Controls.Add($browse)

$shortcutBox = New-Object System.Windows.Forms.CheckBox
$shortcutBox.Text = "Put a Mono Brawl shortcut on the desktop"
$shortcutBox.Checked = -not $Auto
$shortcutBox.AutoSize = $true
$shortcutBox.Location = New-Object System.Drawing.Point(16, 132)
$form.Controls.Add($shortcutBox)

$step = New-Object System.Windows.Forms.Label
$step.Text = "Ready to install."
$step.AutoSize = $false
$step.Size = New-Object System.Drawing.Size(528, 20)
$step.Location = New-Object System.Drawing.Point(16, 162)
$form.Controls.Add($step)

$bar = New-Object System.Windows.Forms.ProgressBar
$bar.Location = New-Object System.Drawing.Point(16, 184)
$bar.Size = New-Object System.Drawing.Size(528, 22)
$bar.Maximum = 1000
$form.Controls.Add($bar)

$log = New-Object System.Windows.Forms.ListBox
$log.Location = New-Object System.Drawing.Point(16, 214)
$log.Size = New-Object System.Drawing.Size(528, 160)
$log.HorizontalScrollbar = $true
$form.Controls.Add($log)

$installButton = New-Object System.Windows.Forms.Button
$installButton.Text = "Install"
$installButton.Location = New-Object System.Drawing.Point(358, 384)
$installButton.Size = New-Object System.Drawing.Size(90, 28)
$form.Controls.Add($installButton)
$form.AcceptButton = $installButton

$closeButton = New-Object System.Windows.Forms.Button
$closeButton.Text = "Cancel"
$closeButton.Location = New-Object System.Drawing.Point(454, 384)
$closeButton.Size = New-Object System.Drawing.Size(90, 28)
$form.Controls.Add($closeButton)

# ------------------------------------------------------------------ helpers
function Pump { [System.Windows.Forms.Application]::DoEvents() }

function Write-Log($message) {
    $log.Items.Add($message) | Out-Null
    $log.TopIndex = [Math]::Max(0, $log.Items.Count - 1)
    Pump
}

function Set-Bar($value) {
    # Windows slides the bar slowly toward a new value; stepping one past it
    # and back makes it jump straight there, so it never lags behind.
    $value = [Math]::Max(0, [Math]::Min(1000, [int]$value))
    $bar.Style = "Continuous"
    if ($value -lt 1000) { $bar.Value = $value + 1 } else { $bar.Maximum = 1001; $bar.Value = 1001; $bar.Maximum = 1000 }
    $bar.Value = $value
}

function Set-Step($message, $from) {
    $step.Text = $message
    Set-Bar $from
    Write-Log $message
}

function Set-Progress($value) {
    Set-Bar $value
    Pump
}

function Stop-IfCancelled { if ($script:cancelled) { throw "Setup was cancelled." } }

function Get-File($url, $target, $label, $from, $to) {
    # Downloads in chunks so the window keeps moving and shows how far along it is.
    $request = [Net.HttpWebRequest]::Create($url)
    $request.UserAgent = "MonoBrawlSetup"
    $response = $request.GetResponse()
    $total = $response.ContentLength
    $stream = $response.GetResponseStream()
    $file = [IO.File]::Create($target)
    $buffer = New-Object byte[] 65536
    $done = 0
    $lastShown = -1
    try {
        while (($read = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
            Stop-IfCancelled
            $file.Write($buffer, 0, $read)
            $done += $read
            $mb = [Math]::Round($done / 1MB, 1)
            if ($total -gt 0) {
                $share = $done / $total
                Set-Progress ($from + ($to - $from) * $share)
                $percent = [int]($share * 100)
                if ($percent -ne $lastShown) {
                    $step.Text = "Downloading $label... $mb of $([Math]::Round($total / 1MB, 1)) MB ($percent%)"
                    $lastShown = $percent
                }
            } else {
                $step.Text = "Downloading $label... $mb MB"
                Set-Progress ($from + ($to - $from) * [Math]::Min(0.95, $done / 12MB))
            }
            Pump
        }
    } finally {
        $file.Close()
        $stream.Close()
        $response.Close()
    }
    Write-Log "Downloaded $label ($([Math]::Round($done / 1MB, 1)) MB)."
}

function Invoke-Watched($exe, $arguments, $label, $workingFolder) {
    # Runs a program, showing its output in the list as it goes.
    $out = [IO.Path]::GetTempFileName()
    $err = [IO.Path]::GetTempFileName()
    $process = Start-Process -FilePath $exe -ArgumentList $arguments -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput $out -RedirectStandardError $err `
        -WorkingDirectory $(if ($workingFolder) { $workingFolder } else { $env:TEMP })
    $null = $process.Handle  # keeps the exit code readable once it finishes
    $bar.Style = "Marquee"
    $seen = 0
    $seenErr = 0
    while (-not $process.HasExited) {
        if ($script:cancelled) { try { $process.Kill() } catch {} ; throw "Setup was cancelled." }
        $seen = Show-NewLines $out $seen
        $seenErr = Show-NewLines $err $seenErr  # git and pip report progress here
        Start-Sleep -Milliseconds 80
        Pump
    }
    $process.WaitForExit()
    $seen = Show-NewLines $out $seen
    $seenErr = Show-NewLines $err $seenErr
    $bar.Style = "Continuous"
    $code = $process.ExitCode
    if ($code -ne 0) {
        throw "$label did not finish (code $code). The lines above say why."
    }
    Remove-Item -LiteralPath $out, $err -ErrorAction SilentlyContinue
}

function Show-NewLines($path, $seen) {
    try {
        $lines = @(Get-Content -LiteralPath $path -ErrorAction Stop)
    } catch { return $seen }
    for ($i = $seen; $i -lt $lines.Count; $i++) {
        if ($lines[$i].Trim()) { Write-Log ("  " + $lines[$i].Trim()) }
    }
    return $lines.Count
}

function Test-Python($exe) {
    # A usable Python is 3.10 or newer (the Microsoft Store stub does not count).
    try {
        $version = & $exe -c "import sys; print('%d.%d' % sys.version_info[:2]); print(sys.executable)" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $version) { return $null }
        $parts = $version[0].Split(".")
        if ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 10) { return $version[1].Trim() }
    } catch {}
    return $null
}

function Find-Python {
    $candidates = @()
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) { $candidates += $launcher.Source }
    $onPath = Get-Command python -ErrorAction SilentlyContinue
    if ($onPath -and $onPath.Source -notlike "*WindowsApps*") { $candidates += $onPath.Source }
    $candidates += Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA "Programs\Python\Python3*\python.exe") `
        -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object FullName
    foreach ($candidate in $candidates) {
        $found = Test-Python $candidate
        if ($found) { return $found }
    }
    return $null
}

# ------------------------------------------------------------------ the install
function Install-Game {
    $folder = $folderBox.Text.Trim()
    if (-not $folder) { throw "Choose a folder to install into." }
    $script:gameFolder = $folder

    # 1. Python
    Set-Step "Looking for Python 3.10 or newer..." 0
    $script:python = Find-Python
    if ($script:python) {
        Write-Log "Found Python: $($script:python)"
    } else {
        $installer = Join-Path $env:TEMP "python-$PythonVersion-amd64.exe"
        Set-Step "Downloading Python $PythonVersion from python.org..." 20
        Get-File $PythonUrl $installer "Python $PythonVersion" 20 300
        Set-Step "Installing Python $PythonVersion (for this user only)..." 300
        Invoke-Watched $installer @("/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_test=0",
                                    "Include_doc=0", "Include_launcher=0") "The Python installer" $null
        $script:python = Find-Python
        if (-not $script:python) { throw "Python was installed but could not be found. Restart the PC and run setup again." }
        Write-Log "Installed Python: $($script:python)"
    }
    Stop-IfCancelled

    # 2. The game
    $git = Get-Command git -ErrorAction SilentlyContinue
    if (Test-Path (Join-Path $folder ".git")) {
        Set-Step "Updating the game in $folder..." 400
        if ($git) { Invoke-Watched $git.Source @("-C", "`"$folder`"", "pull", "--ff-only") "Updating the game" $null }
    } elseif ($git -and -not (Test-Path (Join-Path $folder "main.py"))) {
        Set-Step "Downloading the game from GitHub (with git, so UPDATE works)..." 400
        New-Item -ItemType Directory -Force -Path (Split-Path $folder) | Out-Null
        Invoke-Watched $git.Source @("clone", "--depth", "1", "--progress", $RepoGit, "`"$folder`"") "Downloading the game" $null
    } else {
        $zip = Join-Path $env:TEMP "MonoBrawl-main.zip"
        Set-Step "Downloading the game from GitHub..." 400
        Get-File $RepoZip $zip "the game" 400 620
        Set-Step "Unpacking the game..." 620
        $unpacked = Join-Path $env:TEMP ("MonoBrawl-" + [Guid]::NewGuid().ToString("N"))
        Expand-Archive -LiteralPath $zip -DestinationPath $unpacked -Force
        $inner = Get-ChildItem -LiteralPath $unpacked -Directory | Select-Object -First 1
        New-Item -ItemType Directory -Force -Path $folder | Out-Null
        # Your settings, music and recordings in an existing install are kept.
        Copy-Item -Path (Join-Path $inner.FullName "*") -Destination $folder -Recurse -Force
        Remove-Item -LiteralPath $unpacked -Recurse -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
        Write-Log "Game files are in $folder"
    }
    if (-not (Test-Path (Join-Path $folder "main.py"))) { throw "The game files did not arrive in $folder." }
    Stop-IfCancelled

    # 3. pygame-ce
    Set-Step "Installing pygame-ce (the game's graphics, sound and keyboard library)..." 700
    Invoke-Watched $script:python @("-m", "pip", "install", "--disable-pip-version-check", "--user",
                                    "-r", "requirements.txt") "Installing pygame-ce" $folder
    Stop-IfCancelled

    # 4. Shortcut
    if ($shortcutBox.Checked) {
        Set-Step "Putting a shortcut on the desktop..." 920
        Invoke-Watched $script:python @("tools\make_shortcut.py") "Making the shortcut" $folder
    }
    Set-Step "Done! Mono Brawl is installed. Press Play now." 1000
    Write-Log "Installed in: $folder"
}

$installButton.Add_Click({
    if ($script:busy) { return }
    if ($installButton.Text -eq "Play now") {
        $pythonw = Join-Path (Split-Path $script:python) "pythonw.exe"
        if (-not (Test-Path $pythonw)) { $pythonw = $script:python }
        Start-Process -FilePath $pythonw -ArgumentList "main.py" -WorkingDirectory $script:gameFolder
        $form.Close()
        return
    }
    $script:busy = $true
    $installButton.Enabled = $false
    $folderBox.Enabled = $false
    $browse.Enabled = $false
    $shortcutBox.Enabled = $false
    try {
        Install-Game
        $installButton.Text = "Play now"
        $installButton.Enabled = $true
        $closeButton.Text = "Close"
        if ($Auto) {
            if ($env:MONOBRAWL_SETUP_SNAPSHOT) {  # a picture of the finished window, for the docs
                $picture = New-Object System.Drawing.Bitmap($form.Width, $form.Height)
                $form.DrawToBitmap($picture, (New-Object System.Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
                $picture.Save($env:MONOBRAWL_SETUP_SNAPSHOT)
            }
            $form.Close()
        }
    } catch {
        $bar.Style = "Continuous"
        $step.Text = "Setup did not finish."
        Write-Log ("Problem: " + $_.Exception.Message)
        if (-not $script:cancelled -and -not $Auto) {
            [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, "Mono Brawl Setup", "OK", "Warning") | Out-Null
        }
        $installButton.Text = "Try again"
        $installButton.Enabled = $true
        $folderBox.Enabled = $true
        $browse.Enabled = $true
        $shortcutBox.Enabled = $true
        $script:cancelled = $false
        if ($Auto) { $global:MonoBrawlSetupFailed = $true; $form.Close() }
    } finally {
        $script:busy = $false
    }
})

$closeButton.Add_Click({
    if ($script:busy) { $script:cancelled = $true } else { $form.Close() }
})

if ($Auto) { $form.Add_Shown({ $installButton.PerformClick() }) }
[void]$form.ShowDialog()
if ($Auto) {
    $log.Items | ForEach-Object { Write-Output $_ }
    if ($global:MonoBrawlSetupFailed) { [Environment]::Exit(1) }
}
