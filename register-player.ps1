param([string]$Executable = (Join-Path $PSScriptRoot 'dist\ThePlayer\ThePlayer.exe'))

$ErrorActionPreference = 'Stop'
$exe = (Get-Item -LiteralPath $Executable).FullName
if ([IO.Path]::GetFileName($exe) -ne 'ThePlayer.exe') { throw 'Expected ThePlayer.exe' }
$command = '"{0}" "%1"' -f $exe
$icon = '"{0}",0' -f $exe
$app = 'Software\Classes\Applications\ThePlayer.exe'
$cap = 'Software\ThePlayer\Capabilities'
$extensions = '.mp4 .mkv .m4v .mov .avi .wmv .webm .flv .mpg .mpeg .ts .m2ts .mts .vob .ogv .3gp .asf .mxf .mp3 .m4a .aac .flac .wav .ogg .opus .wma .aiff .ac3 .ape'.Split(' ')

function Set-PlayerRegistrationValue([string]$KeyPath, [string]$Name, [string]$Data) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($KeyPath)
    try { $key.SetValue($Name, $Data, [Microsoft.Win32.RegistryValueKind]::String) }
    finally { $key.Dispose() }
}

# Register candidates only. The Windows settings UI owns the user's defaults.
Set-PlayerRegistrationValue $app 'FriendlyAppName' 'ThePlayer'
Set-PlayerRegistrationValue "$app\DefaultIcon" '' $icon
Set-PlayerRegistrationValue "$app\shell\open\command" '' $command
Set-PlayerRegistrationValue $cap 'ApplicationName' 'ThePlayer'
Set-PlayerRegistrationValue $cap 'ApplicationDescription' 'ThePlayer - video and audio player with AI subtitles'
Set-PlayerRegistrationValue $cap 'ApplicationIcon' $icon
foreach ($ext in $extensions) {
    $id = "ThePlayer$ext"
    $type = "Software\Classes\$id"
    Set-PlayerRegistrationValue $type '' ($ext.Substring(1).ToUpperInvariant() + ' (ThePlayer)')
    Set-PlayerRegistrationValue "$type\DefaultIcon" '' $icon
    Set-PlayerRegistrationValue "$type\shell\open\command" '' $command
    Set-PlayerRegistrationValue "$type\Application" 'ApplicationName' 'ThePlayer'
    Set-PlayerRegistrationValue "$type\Application" 'ApplicationIcon' $icon
    Set-PlayerRegistrationValue "$app\SupportedTypes" $ext ''
    Set-PlayerRegistrationValue "Software\Classes\$ext\OpenWithProgids" $id ''
    Set-PlayerRegistrationValue "$cap\FileAssociations" $ext $id
}
Set-PlayerRegistrationValue 'Software\RegisteredApplications' 'ThePlayer' $cap
if (-not ('ThePlayer.Shell' -as [type])) {
    Add-Type -Namespace ThePlayer -Name Shell -MemberDefinition @'
    [System.Runtime.InteropServices.DllImport("shell32.dll")]
    public static extern void SHChangeNotify(int change, uint flags, IntPtr item1, IntPtr item2);
'@
}
[ThePlayer.Shell]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
Write-Output "ThePlayer registered for $($extensions.Count) file types."
