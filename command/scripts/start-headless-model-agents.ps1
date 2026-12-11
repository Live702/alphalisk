param(
    [Parameter(Mandatory = $true)]
    [string] $RepoPath   # WSL path of the repo to open, e.g. /mnt/c/Users/<you>/source/repos/myrepo
)

$ErrorActionPreference = "Stop"
$Name = Split-Path -Leaf $RepoPath

function Start-AgentWindow {
    param(
        [Parameter(Mandatory = $true)]
        [string] $Title,

        [Parameter(Mandatory = $true)]
        [string] $Command
    )

    $bashCommand = "cd '$RepoPath' && $Command"
    $escaped = $bashCommand.Replace("'", "'\''")

    Start-Process powershell.exe -ArgumentList @(
        "-NoExit",
        "-Command",
        "`${Host}.UI.RawUI.WindowTitle = '$Title'; wsl.exe bash -lc '$escaped'"
    )
}

Start-AgentWindow -Title "Claude - $Name" -Command "claude"
Start-AgentWindow -Title "Codex - $Name" -Command "codex"

