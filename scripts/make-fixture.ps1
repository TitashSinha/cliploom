$ErrorActionPreference = 'Stop'
$fixtureDirectory = Join-Path (Split-Path $PSScriptRoot -Parent) 'data/fixtures'
New-Item -ItemType Directory -Force $fixtureDirectory | Out-Null
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.Rate = -1
$voice.SetOutputToWaveFile((Join-Path $fixtureDirectory 'speech.wav'))
$voice.Speak('The secret to making a useful short video is surprisingly simple. Start with one complete thought. Give your audience enough context to understand it, and finish with something worth remembering. You do not need a complicated timeline to get started. First, choose a recording you already have. Then listen for a moment that makes you stop and think. Why does that moment matter? Because a clear idea is more useful than a random cut. Here is the mistake people make. They try to fit the whole conversation into thirty seconds. Instead, let one small story do the work. Read the captions carefully, adjust your framing, and make sure the ending feels complete. The best clip is the one that says something clearly. Now export your video and share it with someone who will find it useful.')
$voice.Dispose()
ffmpeg -v error -y -f lavfi -i 'color=c=0x57445f:s=640x360:r=24' -i (Join-Path $fixtureDirectory 'speech.wav') -vf "drawbox=x=40:y=40:w=560:h=280:color=0xedd0c0:t=2,drawtext=fontfile='C\:/Windows/Fonts/arial.ttf':text='CLIPLOOM':fontcolor=0xedd0c0:fontsize=42:x=(w-tw)/2:y=120,drawtext=fontfile='C\:/Windows/Fonts/arial.ttf':text='Studio soundcheck - synthesized speech':fontcolor=white:fontsize=18:x=(w-tw)/2:y=200" -c:v libx264 -preset fast -c:a aac -shortest (Join-Path $fixtureDirectory 'studio-soundcheck.mp4')
if ($LASTEXITCODE -ne 0) { throw 'Fixture generation failed.' }
Write-Host (Join-Path $fixtureDirectory 'studio-soundcheck.mp4')
