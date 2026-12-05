# Matthew homie mod for Saints Row 2 (Steam PC) - Windows installer.
# Usage: run "Install Matthew mod.bat" / "Uninstall Matthew mod.bat" from inside the
# Matthew_Homie_Mod folder, which must sit inside the Saints Row 2 game folder.
# Every original is kept as <name>.before-matthew-mod; the uninstaller puts them back.
param([string]$Action = 'install', [string]$Game = '', [switch]$NoPause)

$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Data = Join-Path $Here 'data'
$BK = '.before-matthew-mod'
$MARK = 'matthew_mod_installed.txt'
$FILES = @('patch.vpp_pc', 'audio.vpp_pc', 'music4.vpp_pc', 'voice_pc')

function Align([long]$x, [long]$a) { return [long]([math]::Ceiling($x / $a) * $a) }
function U32([byte[]]$b, [int]$o) { return [long][BitConverter]::ToUInt32($b, $o) }
function PutU32([byte[]]$b, [int]$o, [long]$v) { [Array]::Copy([BitConverter]::GetBytes([uint32]$v), 0, $b, $o, 4) }
function Hex([byte[]]$b) { return ([BitConverter]::ToString($b) -replace '-', '') }
function Sha([byte[]]$b) { return Hex ([Security.Cryptography.SHA256]::Create().ComputeHash($b)) }

$script:buf = New-Object byte[] (4MB)
function CopyRange($src, $dst, [long]$offset, [long]$len, $sha) {
    $src.Position = $offset
    $left = $len
    while ($left -gt 0) {
        $n = $src.Read($script:buf, 0, [int][math]::Min([long]$script:buf.Length, $left))
        if ($n -le 0) { throw 'Unexpected end of file while copying' }
        $dst.Write($script:buf, 0, $n)
        if ($sha) { [void]$sha.TransformBlock($script:buf, 0, $n, $null, 0) }
        $left -= $n
    }
}
function WriteBytes($dst, [byte[]]$b, [long]$off, [long]$len, $sha) {
    $dst.Write($b, [int]$off, [int]$len)
    if ($sha) { [void]$sha.TransformBlock($b, [int]$off, [int]$len, $null, 0) }
}

# Reads a packfile's directory: prefix bytes (header+directory+names) and every entry.
function ReadVpp([string]$path) {
    $fs = [IO.File]::OpenRead($path)
    try {
        $br = New-Object IO.BinaryReader($fs)
        $head = $br.ReadBytes(2048)
        if ((U32 $head 0) -ne 0x51890ACE -or (U32 $head 4) -ne 4) { throw "$(Split-Path $path -Leaf) does not look like a Saints Row 2 packfile." }
        $flags = U32 $head 0x14C; $nfiles = U32 $head 0x154
        $dirsize = U32 $head 0x15C; $namesize = U32 $head 0x160; $extsize = U32 $head 0x164
        if ($flags -band 1) { throw "$(Split-Path $path -Leaf) is compressed; this installer only handles the normal game files." }
        $nameOff = Align (2048 + $dirsize) 2048
        $extOff  = Align ($nameOff + $namesize) 2048
        $dataOff = Align ($extOff + $extsize) 2048
        $fs.Position = 0; $prefix = $br.ReadBytes([int]$dataOff)
        $ents = New-Object System.Collections.ArrayList
        for ($i = 0; $i -lt $nfiles; $i++) {
            $e = 2048 + 28 * $i
            $no = $nameOff + (U32 $prefix $e); $eo = $extOff + (U32 $prefix ($e + 4))
            $n1 = [Array]::IndexOf($prefix, [byte]0, [int]$no); $n2 = [Array]::IndexOf($prefix, [byte]0, [int]$eo)
            $name = [Text.Encoding]::ASCII.GetString($prefix, $no, $n1 - $no) + '.' + [Text.Encoding]::ASCII.GetString($prefix, $eo, $n2 - $eo)
            [void]$ents.Add(@{ name = $name; ent = $e; start = (U32 $prefix ($e + 12)); size = (U32 $prefix ($e + 16)) })
        }
        return @{ path = $path; prefix = $prefix; nfiles = $nfiles; dataOff = $dataOff; entries = $ents; fileLen = $fs.Length }
    } finally { $fs.Close() }
}
function FindEntry($v, [string]$name) {
    for ($i = 0; $i -lt $v.nfiles; $i++) { if ($v.entries[$i].name -ieq $name) { return $i } }
    throw "$name is not inside $(Split-Path $v.path -Leaf)."
}
function ReadEntry($v, $e, [long]$n = -1) {
    if ($n -lt 0) { $n = $e.size }
    $fs = [IO.File]::OpenRead($v.path)
    try { $fs.Position = $v.dataOff + $e.start; $b = New-Object byte[] $n; [void]$fs.Read($b, 0, [int]$n); return ,$b } finally { $fs.Close() }
}

# Writes $dst = packfile $v with entry #$idx replaced by $newSize bytes produced by $writer.
function ReplaceOne($v, [int]$idx, [long]$newSize, [scriptblock]$writer, [string]$dst, [string]$expectSha) {
    $prefix = [byte[]]$v.prefix.Clone()
    $e = $v.entries[$idx]; $oldSize = $e.size; $start = $e.start
    $delta = Align ($newSize - $oldSize) 2048
    if ($delta -lt 0) { $delta = 0 }
    PutU32 $prefix ($e.ent + 16) $newSize
    if ((U32 $prefix ($e.ent + 20)) -ne 4294967295) { PutU32 $prefix ($e.ent + 20) $newSize }
    for ($i = 0; $i -lt $v.nfiles; $i++) {
        $o = $v.entries[$i]
        if ($i -ne $idx -and $o.start -gt $start) { PutU32 $prefix ($o.ent + 12) ($o.start + $delta) }
    }
    PutU32 $prefix 0x158 ((U32 $prefix 0x158) + $delta)
    if ((U32 $prefix 0x168) -ne 4294967295) { PutU32 $prefix 0x168 ((U32 $prefix 0x168) + $delta) }
    if ((U32 $prefix 0x16C) -ne 4294967295) { PutU32 $prefix 0x16C ((U32 $prefix 0x16C) + $delta) }
    $tAbs = $v.dataOff + $start
    $in = [IO.File]::OpenRead($v.path); $out = [IO.File]::Create($dst)
    try {
        $out.Write($prefix, 0, $prefix.Length)
        CopyRange $in $out $v.dataOff ($tAbs - $v.dataOff) $null
        $sha = [Security.Cryptography.SHA256]::Create()
        $before = $out.Position
        & $writer $in $out $tAbs $sha
        [void]$sha.TransformFinalBlock((New-Object byte[] 0), 0, 0)
        if (($out.Position - $before) -ne $newSize) { throw 'Internal size mismatch while writing.' }
        $pad = $oldSize + $delta - $newSize
        if ($pad -gt 0) { $out.Write((New-Object byte[] ([int]$pad)), 0, [int]$pad) }
        CopyRange $in $out ($tAbs + $oldSize) ($v.fileLen - $tAbs - $oldSize) $null
    } finally { $out.Close(); $in.Close() }
    if ((Hex $sha.Hash) -ne $expectSha) { Remove-Item -LiteralPath $dst; throw "The rebuilt $(Split-Path $v.path -Leaf) did not check out. Nothing was changed." }
}

# Rebuilds patch.vpp_pc with the files in $add (name -> bytes) added or replaced; everything else kept.
function MergePatch([string]$path, [string]$dst, $add) {
    $v = ReadVpp $path
    $all = [IO.File]::ReadAllBytes($path)
    $names = New-Object System.Collections.ArrayList; $blobs = @{}
    foreach ($e in $v.entries) {
        $b = New-Object byte[] $e.size; [Array]::Copy($all, $v.dataOff + $e.start, $b, 0, $e.size)
        [void]$names.Add($e.name); $blobs[$e.name.ToLower()] = $b
    }
    foreach ($k in $add.Keys) {
        if (-not $blobs.ContainsKey($k.ToLower())) { [void]$names.Add($k) }
        $blobs[$k.ToLower()] = $add[$k]
    }
    $enc = [Text.Encoding]::GetEncoding(28591)
    $nameTbl = New-Object IO.MemoryStream; $extTbl = New-Object IO.MemoryStream
    $nOff = New-Object System.Collections.Hashtable ([StringComparer]::Ordinal); $eOff = New-Object System.Collections.Hashtable ([StringComparer]::Ordinal)
    foreach ($x in ($names | ForEach-Object { $_.Substring($_.LastIndexOf('.') + 1) } | Sort-Object -Unique -CaseSensitive)) {
        $eOff[$x] = $extTbl.Length; $bb = $enc.GetBytes($x + [char]0); $extTbl.Write($bb, 0, $bb.Length)
    }
    $dir = New-Object IO.MemoryStream; $data = New-Object IO.MemoryStream
    foreach ($n in $names) {
        $dot = $n.LastIndexOf('.'); $base = $n.Substring(0, $dot); $x = $n.Substring($dot + 1)
        if (-not $nOff.ContainsKey($base)) { $nOff[$base] = $nameTbl.Length; $bb = $enc.GetBytes($base + [char]0); $nameTbl.Write($bb, 0, $bb.Length) }
        $b = $blobs[$n.ToLower()]; $start = $data.Length
        $data.Write($b, 0, $b.Length)
        $p = (Align $data.Length 16) - $data.Length; if ($p -gt 0) { $data.Write((New-Object byte[] $p), 0, $p) }
        foreach ($val in @($nOff[$base], $eOff[$x], 0, $start, $b.Length, 4294967295, 0)) { $dir.Write([BitConverter]::GetBytes([uint32]$val), 0, 4) }
    }
    function Pad2k($ms) { $p = (Align $ms.Length 2048) - $ms.Length; if ($p -gt 0) { $ms.Write((New-Object byte[] $p), 0, $p) } }
    $dirLen = $dir.Length; $nameLen = $nameTbl.Length; $extLen = $extTbl.Length
    Pad2k $dir; Pad2k $nameTbl; Pad2k $extTbl
    $hdr = New-Object byte[] 2048; [Array]::Copy($v.prefix, 0, $hdr, 0, 2048)
    $vals = @(2, 0, $names.Count, (2048 + $dir.Length + $nameTbl.Length + $extTbl.Length + $data.Length), $dirLen, $nameLen, $extLen, $data.Length, 4294967295)
    for ($i = 0; $i -lt 9; $i++) { PutU32 $hdr (0x14C + 4 * $i) $vals[$i] }
    $out = [IO.File]::Create($dst)
    try { $out.Write($hdr, 0, 2048); foreach ($ms in @($dir, $nameTbl, $extTbl, $data)) { $ms.WriteTo($out) } } finally { $out.Close() }
    $chk = ReadVpp $dst
    foreach ($k in $add.Keys) {
        $e = $chk.entries[(FindEntry $chk $k)]
        if ((Sha (ReadEntry $chk $e)) -ne (Sha $add[$k])) { Remove-Item -LiteralPath $dst; throw 'The rebuilt patch.vpp_pc did not check out. Nothing was changed.' }
    }
}

function FindGame {
    if ($Game) { $g = $Game } else { $g = Split-Path -Parent $Here }
    if (-not (Test-Path -LiteralPath (Join-Path $g 'SR2_pc.exe'))) {
        $def = 'C:\Program Files (x86)\Steam\steamapps\common\Saints Row 2'
        if (-not $Game -and (Test-Path -LiteralPath (Join-Path $def 'SR2_pc.exe'))) { return $def }
        throw "Could not find Saints Row 2 at $g. Put the Matthew_Homie_Mod folder inside the game folder (Steam > Saints Row 2 > Manage > Browse local files)."
    }
    return $g
}

function Install($g) {
    if (Test-Path -LiteralPath (Join-Path $g $MARK)) { throw 'Matthew is already installed. Run the uninstaller first if you want to reinstall.' }
    foreach ($n in $FILES) { if (Test-Path -LiteralPath (Join-Path $g ($n + $BK))) { throw "$($n + $BK) already exists from an earlier attempt. Run the uninstaller first." } }
    $man = Get-Content -Raw -LiteralPath (Join-Path $Data 'manifest.json') | ConvertFrom-Json

    $blob = [IO.File]::ReadAllBytes((Join-Path $Data 'Matthew_voice_bank.mtv2'))
    if ([Text.Encoding]::ASCII.GetString($blob, 0, 4) -ne 'MTV2') { throw 'data\Matthew_voice_bank.mtv2 is damaged.' }
    $osz = [BitConverter]::ToInt64($blob, 4); $nsz = [BitConverter]::ToInt64($blob, 12)
    $owo = [long][BitConverter]::ToUInt32($blob, 20); $nwo = [long][BitConverter]::ToUInt32($blob, 24); $tl = [long][BitConverter]::ToUInt32($blob, 28)
    $h1 = New-Object byte[] 32; [Array]::Copy($blob, 32, $h1, 0, 32); $shaOrigHdr = Hex $h1
    $h2 = New-Object byte[] 32; [Array]::Copy($blob, 64, $h2, 0, 32); $shaNew = Hex $h2

    $music = ReadVpp (Join-Path $g 'music4.vpp_pc'); $mi = FindEntry $music 'SR2_VOC_SP.xwb'; $me = $music.entries[$mi]
    if ($me.size -ne $osz -or (Sha (ReadEntry $music $me $owo)) -ne $shaOrigHdr) { throw 'music4.vpp_pc is not the original game file (already modded?). Nothing was changed.' }
    $audio = ReadVpp (Join-Path $g 'audio.vpp_pc'); $ai = FindEntry $audio 'SR2_VOC_SP.xsb'
    if ((Sha (ReadEntry $audio $audio.entries[$ai])) -ne $man.xsb_orig_sha) { throw 'audio.vpp_pc is not the original game file (already modded?). Nothing was changed.' }
    $newXsb = [IO.File]::ReadAllBytes((Join-Path $Data 'SR2_VOC_SP.xsb'))
    $newVoice = [IO.File]::ReadAllBytes((Join-Path $Data 'voice_pc'))
    if ((Sha $newXsb) -ne $man.xsb_new_sha -or (Sha $newVoice) -ne $man.voice_pc_new_sha) { throw "The mod's data folder is damaged. Download it again." }
    if ((Sha ([IO.File]::ReadAllBytes((Join-Path $g 'voice_pc')))) -ne $man.voice_pc_orig_sha) { throw 'voice_pc is not the original game file (already modded?). Nothing was changed.' }
    $add = @{}
    foreach ($n in $man.patch_files) { $add[$n] = [IO.File]::ReadAllBytes((Join-Path (Join-Path $Data 'patch_files') $n)) }

    $need = $music.fileLen + $audio.fileLen + 200MB
    $drive = New-Object IO.DriveInfo((Split-Path $g -Qualifier))
    if ($drive.AvailableFreeSpace -lt $need) { throw "Not enough free disk space on $($drive.Name) (need about $([math]::Round($need/1GB,1)) GB free)." }

    Write-Host 'Building music4.vpp_pc (about 800 MB, takes a minute)...'
    $wMusic = {
        param($in, $out, $tAbs, $sha)
        WriteBytes $out $blob 96 $nwo $sha
        CopyRange $in $out ($tAbs + $owo) ($osz - $owo) $sha
        WriteBytes $out $blob (96 + $nwo) $tl $sha
    }
    ReplaceOne $music $mi $nsz $wMusic (Join-Path $g 'music4.vpp_pc.new') $shaNew
    Write-Host 'Building audio.vpp_pc (about 400 MB)...'
    $wAudio = { param($in, $out, $tAbs, $sha) WriteBytes $out $newXsb 0 $newXsb.Length $sha }
    ReplaceOne $audio $ai $newXsb.Length $wAudio (Join-Path $g 'audio.vpp_pc.new') $man.xsb_new_sha
    Write-Host 'Building patch.vpp_pc...'
    MergePatch (Join-Path $g 'patch.vpp_pc') (Join-Path $g 'patch.vpp_pc.new') $add
    [IO.File]::WriteAllBytes((Join-Path $g 'voice_pc.new'), $newVoice)

    foreach ($n in $FILES) {
        Rename-Item -LiteralPath (Join-Path $g $n) -NewName ($n + $BK)
        Rename-Item -LiteralPath (Join-Path $g ($n + '.new')) -NewName $n
    }
    Set-Content -LiteralPath (Join-Path $g $MARK) -Value "Matthew homie mod $($man.version) installed. Run the uninstaller to remove it."
    Write-Host ''
    Write-Host "Done! Matthew is installed. He unlocks together with Troy (finish Troy's Fight Club)." -ForegroundColor Green
}

function Uninstall($g) {
    $found = $false
    foreach ($n in $FILES) {
        $b = Join-Path $g ($n + $BK)
        if (Test-Path -LiteralPath $b) {
            $found = $true
            if (Test-Path -LiteralPath (Join-Path $g $n)) { Remove-Item -LiteralPath (Join-Path $g $n) }
            Rename-Item -LiteralPath $b -NewName $n
        }
        $t = Join-Path $g ($n + '.new'); if (Test-Path -LiteralPath $t) { Remove-Item -LiteralPath $t }
    }
    if (Test-Path -LiteralPath (Join-Path $g $MARK)) { Remove-Item -LiteralPath (Join-Path $g $MARK) }
    if ($found) { Write-Host 'Done! The game is back to how it was before Matthew.' -ForegroundColor Green } else { Write-Host 'Matthew was not installed; nothing to undo.' }
}

$g = $null
try {
    $g = FindGame
    if (Get-Process -Name 'SR2_pc' -ErrorAction SilentlyContinue) { throw 'Saints Row 2 is running. Close the game first.' }
    if ($Action -eq 'uninstall') { Uninstall $g } else { Install $g }
} catch {
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    if ($g) { foreach ($n in $FILES) { $t = Join-Path $g ($n + '.new'); if ((Test-Path -LiteralPath $t) -and (Test-Path -LiteralPath (Join-Path $g $n))) { Remove-Item -LiteralPath $t } } }
}
Write-Host ''
if (-not $NoPause) { Read-Host 'Press Enter to close' }
