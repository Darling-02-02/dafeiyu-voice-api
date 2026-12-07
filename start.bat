@echo off
rem ASCII junction paths are required: kaldifst (wetext) cannot open non-ASCII file paths.
rem   F:\dafeiyu-voice\index-tts  ->  F:\AAA_git项目\plugins\index-tts   (mklink /J)
rem   F:\dafeiyu-voice\applio     ->  F:\AAA_git项目\plugins\Applio      (mklink /J)
set HF_ENDPOINT=https://hf-mirror.com
cd /d "F:\dafeiyu-voice\index-tts"
"F:\dafeiyu-voice\index-tts\.venv\Scripts\python.exe" -u "F:\AAA_git项目\packages\dafeiyu-voice-api\server.py"
