<#
.SYNOPSIS
  Turn a TCGCollector collection CSV into CollectHolo-ready order batches
  WITHOUT spending any MCP calls.

.DESCRIPTION
  - Derives externalProductId as <setId>-<number> from data/sets-en.csv
    (works for English-catalog cards: International region, any Western language).
  - Maps TCGCollector variant / condition / language names to CollectHolo codes.
  - Merges duplicate rows, splits raw cards from graded slabs.
  - Writes batch-NNN.json files, each a ready `lines` array for manage_order create
    (max 100 lines per call is the server limit; default batch is 50).
  - Everything it cannot map with certainty goes to unmapped.csv with a reason.
    NOTHING is guessed silently, because the server accepts fake ids and variants.

  The script never talks to CollectHolo. Validate ids afterwards (see SKILL.md step 3).

.EXAMPLE
  .\prepare-import.ps1 -Csv C:\data\collection.csv -NameRegex 'Psyduck' -OutDir .\out
#>
param(
  [Parameter(Mandatory = $true)][string]$Csv,
  [string]$NameRegex = '.',
  [string]$Region = 'International',
  [string]$SetsCsv = '',
  [string]$OutDir = '.\out',
  [int]$BatchSize = 50,
  [switch]$UsePriceAsCost
)

$ErrorActionPreference = 'Stop'
if (-not $SetsCsv) {
  $here = Split-Path -Parent $MyInvocation.MyCommand.Path
  $SetsCsv = Join-Path $here '..\data\sets-en.csv'
}
if ($BatchSize -gt 100) { throw 'BatchSize cannot exceed 100 (manage_order limit).' }
New-Item -ItemType Directory -Force $OutDir | Out-Null

$dash = [string][char]0x2014
$sets = @{}
Import-Csv -Path $SetsCsv -Encoding UTF8 | ForEach-Object { $sets[$_.name.ToLower()] = $_.id }

# TCGCollector expansion name -> CollectHolo set name
$alias = @{
  'scarlet & violet 151'          = '151'
  'triumphant'                    = "HS${dash}Triumphant"
  'undaunted'                     = "HS${dash}Undaunted"
  'unleashed'                     = "HS${dash}Unleashed"
  'wizards of the coast promos'   = 'Wizards Black Star Promos'
  'sun & moon promos'             = 'SM Black Star Promos'
  'mega evolution promos'         = 'Mega Evolution Black Star Promos'
  'scarlet & violet promos'       = 'Scarlet & Violet Black Star Promos'
  'sword & shield promos'         = 'SWSH Black Star Promos'
  'black & white promos'          = 'BW Black Star Promos'
  'xy promos'                     = 'XY Black Star Promos'
  'diamond & pearl promos'        = 'DP Black Star Promos'
  'heartgold & soulsilver promos' = 'HGSS Black Star Promos'
  'nintendo promos'               = 'Nintendo Black Star Promos'
}

# sets whose "Normal" print is called `unlimited` (they also have `firstEdition`)
$unlimitedSets = @('base1','base2','base3','base4','base5','gym1','gym2','neo1','neo2','neo3','neo4','si1')

$langMap = @{
  'English'='en'; 'German'='de'; 'French'='fr'; 'Italian'='it'; 'Spanish'='es'; 'Portuguese'='pt'
  'Dutch'='nl'; 'Polish'='pl'; 'Japanese'='ja'; 'Korean'='ko'; 'Chinese (S)'='zh'
  'Chinese (T)'='zh-hant'; 'Thai'='th'; 'Indonesian'='id'
}
$westernLang = @('en','de','fr','it','es','pt')   # share the English catalog id

$condMap = @{
  'Near Mint'='Near Mint'; 'Lightly Played'='Light Played'; 'Moderately Played'='Played'
  'Heavily Played'='Poor'; 'Damaged'='Poor'
}

function Get-Variant([string]$v, [string]$setId) {
  switch -regex ($v) {
    '^Normal$'                       { if ($unlimitedSets -contains $setId) { return 'unlimited' } else { return 'normal' } }
    '^Reverse Holo$'                 { return 'reverseHolofoil' }
    '^Normal Holo$'                  { return 'holofoil' }
    '^1st Edition$'                  { return 'firstEdition' }
    '^WOTC Stamp$'                   { return 'wStamp' }
    '^Energy Reverse Holo$'          { return 'energyReverseHolofoil' }
    '^Love Ball Reverse Holo$'       { return 'loveBallReverseHolofoil' }
    '^Pok.{1,2}\s?Ball Reverse Holo$' { return 'pokeBallReverseHolofoil' }
    '^Master Ball Reverse Holo$'     { return 'masterBallReverseHolofoil' }
    # pattern-derived (NOT individually verified): <x>Ball -> <x>BallReverseHolofoil. Verify before bulk import.
    '^([A-Za-z]+) Ball Reverse Holo$' { return ($Matches[1].ToLower() + 'BallReverseHolofoil') }
    # single-print promos: verified basep-20 = normal only, mep-7 = holofoil only
    '^(Promo|Non-holo)$'             { return 'normal' }
    '^(Holo|Cosmos Holo)$'           { return 'holofoil' }
    '^Play!.*Cosmos Holo$'           { return 'playPokemonStampHolofoil' }
    '^Play!.*Non-holo$'              { return 'playPokemonStamp' }
    default                          { return $null }
  }
}

$rows = Import-Csv -Path $Csv -Encoding UTF8 | Where-Object { $_.'Card name' -match $NameRegex }
$rows = @($rows | Where-Object { $Region -eq 'All' -or $_.'TCG region' -eq $Region })

$lines  = @{}      # merge key -> line
$graded = New-Object System.Collections.ArrayList
$unmapped = New-Object System.Collections.ArrayList

function Add-Unmapped($r, $reason) {
  [void]$unmapped.Add([pscustomobject]@{
    reason = $reason; name = $r.'Card name'; number = $r.'Card number'; expansion = $r.Expansion
    variant = $r.'Card variant'; language = $r.'Card language'; condition = $r.'Card condition'; quantity = $r.Quantity
  })
}

foreach ($r in $rows) {
  $lang = $langMap[$r.'Card language']
  if (-not $lang) { Add-Unmapped $r 'unknown-language'; continue }
  if ($lang -notin $westernLang -or $r.'TCG region' -ne 'International') { Add-Unmapped $r 'needs-search (non-English catalog id)'; continue }

  $exp = $r.Expansion.Trim()
  $key = $exp.ToLower()
  if ($alias.ContainsKey($key)) { $key = $alias[$key].ToLower() }
  elseif (-not $sets.ContainsKey($key) -and $key -match '^ex ') { $key = $key.Substring(3) }
  if (-not $sets.ContainsKey($key)) { Add-Unmapped $r 'set-not-in-sets-en.csv'; continue }
  $setId = $sets[$key]

  $num = ($r.'Card number' -split '/')[0].Trim()
  if (-not $num) { Add-Unmapped $r 'no-card-number'; continue }
  if ($num -match '^\d+$') { $num = [string][int]$num }
  $id = "$setId-$num"

  $variant = Get-Variant $r.'Card variant' $setId
  if (-not $variant) { Add-Unmapped $r "variant-unmapped: $($r.'Card variant')"; continue }

  $qty = [int]$r.Quantity
  $price = $null
  if ($UsePriceAsCost -and $r.Price -match '^\$([\d.]+)') { $price = [double]$Matches[1] }

  $cond = $r.'Card condition'
  if ($cond -match '^(PSA|CGC|BGS|TAG|SGC|ACE)\s*([\d.]+)') {
    $gk = "$id|$lang|$variant|$cond"
    $hit = $graded | Where-Object { $_.key -eq $gk } | Select-Object -First 1
    if ($hit) { $hit.quantityOrdered += $qty; continue }
    [void]$graded.Add([pscustomobject]@{
      key = $gk; externalProductId = $id; languageCode = $lang; variantKindCode = $variant
      company = $Matches[1]; grade = [double]$Matches[2]; quantityOrdered = $qty; source = $cond
    })
    continue
  }
  $c = $condMap[$cond]
  if (-not $c -and $cond -ne 'Unspecified') { Add-Unmapped $r "condition-unmapped: $cond"; continue }

  $mk = "$id|$lang|$variant|$c|$price"
  if ($lines.ContainsKey($mk)) { $lines[$mk].quantityOrdered += $qty; continue }
  $line = [ordered]@{ externalProductId = $id; languageCode = $lang; variantKindCode = $variant; quantityOrdered = $qty }
  if ($c) { $line['condition'] = $c }
  if ($null -ne $price) { $line['unitPrice'] = $price }
  $lines[$mk] = $line
}

$all = @($lines.Values)
$batchDir = Join-Path $OutDir 'batches'
New-Item -ItemType Directory -Force $batchDir | Out-Null
Get-ChildItem $batchDir -Filter 'batch-*.json' -ErrorAction SilentlyContinue | Remove-Item -Force

$n = 0
for ($i = 0; $i -lt $all.Count; $i += $BatchSize) {
  $n++
  $end = [Math]::Min($i + $BatchSize, $all.Count) - 1
  $chunk = @($all[$i..$end])
  $path = Join-Path $batchDir ('batch-{0:000}.json' -f $n)
  (ConvertTo-Json -InputObject $chunk -Depth 5 -Compress) | Set-Content -Path $path -Encoding UTF8
}

$ids = @($all | ForEach-Object { $_.externalProductId } | Sort-Object -Unique)
($ids -join "`n") | Set-Content -Path (Join-Path $OutDir 'distinct-ids.txt') -Encoding UTF8
ConvertTo-Json -InputObject @($graded) -Depth 5 | Set-Content -Path (Join-Path $OutDir 'graded.json') -Encoding UTF8
if ($unmapped.Count -gt 0) { $unmapped | Export-Csv -Path (Join-Path $OutDir 'unmapped.csv') -NoTypeInformation -Encoding UTF8 }

$units = 0
foreach ($l in $all) { $units += $l['quantityOrdered'] }
$summary = [pscustomobject]@{
  csvRowsMatched      = $rows.Count
  orderLines          = $all.Count
  units               = $units
  distinctCardIds     = $ids.Count
  batches             = $n
  batchSize           = $BatchSize
  gradedSlabLines     = $graded.Count
  unmappedRows        = $unmapped.Count
  estimatedMcpCalls   = ($n * 3) + [Math]::Ceiling($ids.Count / 200) + 1   # create+list+confirm per batch, id validation, graded defs
}
$summary | ConvertTo-Json | Set-Content -Path (Join-Path $OutDir 'summary.json') -Encoding UTF8
$summary | Format-List
if ($unmapped.Count -gt 0) {
  Write-Host 'Unmapped reasons:'
  $unmapped | Group-Object { ($_.reason -split ':')[0] } | ForEach-Object { Write-Host ("  {0,4}  {1}" -f $_.Count, $_.Name) }
}
