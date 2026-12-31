# Installs what is missing for the horror video skill. Everything goes to E:\horror-video (or the home folder without an E: drive).
# About 25 GB of downloads the first time. Run again after an interruption: it continues.
$ErrorActionPreference = 'Stop'
$H = if (Test-Path 'E:\') { 'E:\horror-video' } else { "$HOME\horror-video" }
'models\klein\scheduler','models\klein\text_encoder','models\klein\tokenizer','models\klein\transformer','models\klein\vae','music','sfx','fonts','tmp' | ForEach-Object { New-Item -ItemType Directory -Force "$H\$_" | Out-Null }
$env:TEMP = "$H\tmp"; $env:TMP = "$H\tmp"; $env:PIP_CACHE_DIR = "$H\tmp\pip"
$ff = 'C:\Tools\ffmpeg\bin\ffmpeg.exe'; if (-not (Test-Path $ff) -and -not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { winget install --id Gyan.FFmpeg -e --silent --accept-source-agreements --accept-package-agreements | Out-Null }
$py = "$H\venv\Scripts\python.exe"
if (-not (Test-Path $py)) { 
  $own = 'C:\Tools\Python312\python.exe', "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "$env:ProgramFiles\Python312\python.exe"      # the 'python' in WindowsApps is only a link to the store
  if (-not ($own | Where-Object { Test-Path $_ })) { winget install --id Python.Python.3.12 -e --silent --accept-source-agreements --accept-package-agreements | Out-Null }
  $base = $own | Where-Object { Test-Path $_ } | Select-Object -First 1; if (-not $base) { throw 'Python 3.12 could not be installed. Install it from python.org and run this again.' }
  & $base -m venv "$H\venv"
}
# libraries first, big models after: together they starve each other of bandwidth
$sp = "$H\venv\Lib\site-packages"
if (-not (Test-Path "$sp\torch")) { & $py -m pip install --no-input torch --index-url https://download.pytorch.org/whl/cu126 }
if (-not (Test-Path "$sp\diffusers")) { & $py -m pip install --no-input --only-binary :all: --retries 8 numpy pillow diffusers transformers accelerate safetensors opencv-python-headless onnxruntime skia-python truststore requests faster-whisper }
function Get-Big($url, $out, $size) {
  if ((Test-Path $out) -and ((Get-Item $out).Length -ge $size)) { return }
  foreach ($try in 1..30) {                              # a dropped connection continues where it stopped
    $ErrorActionPreference = 'Continue'; curl.exe -sfL -C - --connect-timeout 20 --speed-limit 1000 --speed-time 30 -o $out $url; $code = $LASTEXITCODE; $ErrorActionPreference = 'Stop'
    if ((Test-Path $out) -and ((Get-Item $out).Length -ge $size) -and ($code -eq 0)) { Write-Output "ok $(Split-Path $out -Leaf)"; return }
    Start-Sleep 4
  }
  throw "Download failed: $url"
}
$B = 'https://huggingface.co/black-forest-labs/FLUX.2-klein-4B/resolve/main'
foreach ($f in 'LICENSE.md','model_index.json','scheduler/scheduler_config.json','text_encoder/config.json','text_encoder/generation_config.json','text_encoder/model.safetensors.index.json','tokenizer/added_tokens.json','tokenizer/chat_template.jinja','tokenizer/merges.txt','tokenizer/special_tokens_map.json','tokenizer/tokenizer.json','tokenizer/tokenizer_config.json','tokenizer/vocab.json','transformer/config.json','vae/config.json') { if (-not (Test-Path "$H\models\klein\$f")) { Get-Big "$B/$f" "$H\models\klein\$f" 1 } }
Get-Big "$B/vae/diffusion_pytorch_model.safetensors" "$H\models\klein\vae\diffusion_pytorch_model.safetensors" 168120878
Get-Big "$B/transformer/diffusion_pytorch_model.safetensors" "$H\models\klein\transformer\diffusion_pytorch_model.safetensors" 7751109744
Get-Big "$B/text_encoder/model-00001-of-00002.safetensors" "$H\models\klein\text_encoder\model-00001-of-00002.safetensors" 4967215360
Get-Big "$B/text_encoder/model-00002-of-00002.safetensors" "$H\models\klein\text_encoder\model-00002-of-00002.safetensors" 3077766632
Get-Big 'https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-general-bb_swin_v1_tiny-epoch_232.onnx' "$H\models\birefnet-lite.onnx" 200000000
$G = 'https://raw.githubusercontent.com/google/fonts/main'
Get-Big "$G/apache/ultra/Ultra-Regular.ttf" "$H\fonts\Ultra-Regular.ttf" 1000
Get-Big "$G/ofl/notonastaliqurdu/NotoNastaliqUrdu%5Bwght%5D.ttf" "$H\fonts\NotoNastaliqUrdu.ttf" 1000
foreach ($t in 'Long Note Four','Lightless Dawn','Echoes of Time v2','Lost Frontier','Ossuary 6 - Air','Dark Walk','Unseen Horrors','Gathering Darkness','Interloper','Static Motion','Heartbreaking','Sad Trio','Dark Times','Despair and Triumph') { Get-Big ('https://incompetech.com/music/royalty-free/mp3-royaltyfree/' + [uri]::EscapeDataString($t) + '.mp3') "$H\music\$t.mp3" 100000 }
& $py "$PSScriptRoot\sfx.py" fetch                    # real sound effects (CC0)
& $py -c "from huggingface_hub import snapshot_download as d; import os; d('Systran/faster-whisper-large-v3', cache_dir=os.path.join(r'$H', 'models', 'hub'))"      # speech in any language
Write-Output "READY $H"
