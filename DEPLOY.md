# dafeiyu-voice-model 本机部署记录

一句话：仓库里只有 4 个模型文件、没有代码，所以用 **IndexTTS-2.5（说话）** + **Applio/RVC v2（唱歌）** 两个开源引擎加载它，外面包一层 FastAPI 提供 HTTP + API key。

本机环境：RTX 4060 8G / Windows / CUDA 12.8 / Python 3.11（IndexTTS）+ 3.12（Applio）。

## 1. 模型文件

仓库 `HeXiaoShu520/dafeiyu-voice-model` 里 4 个文件复制到**纯英文目录**（RVC 的 .index 路径不能含中文）：

    F:\dafeiyu-voice-models\
      dafeiyu_ref_merged.wav                      # 音色母带（IndexTTS 音色参考）
      dafeiyu_emo_lively.wav                      # 情绪母带（emo_alpha 参考）
      my_dafeiyu_v8_pure_balanced_50e_2050s.pth   # RVC v2 权重（53M）
      my_dafeiyu_v8_pure_balanced.index           # FAISS index（66M）

## 2. 两个推理环境

| 用途 | 代码 | venv | 关键包 |
|---|---|---|---|
| 说话 | `index-tts`（官方） | `.venv` | torch 2.8.0+cu128、transformers 4.52.1 |
| 唱歌 | `Applio` 3.7.2 | `env` | torch 2.8.0+cu128、onnxruntime 1.18.1、numpy 1.26.4、scipy 1.13.1 |

IndexTTS-2.5 权重（4G）用 ModelScope 下到 `index-tts/checkpoints`：

    uv tool run --from modelscope modelscope download \
      --model IndexTeam/IndexTTS-2.5 --local_dir <index-tts>/checkpoints

Applio 需要 `rvc/models/predictors/rmvpe.pt`(173M) 与 `embedders/contentvec/*`：

    curl -L -o rvc/models/predictors/rmvpe.pt \
      https://huggingface.co/IAHispano/Applio/resolve/main/Resources/predictors/rmvpe.pt

## 3. 启动

    cd /d F:\dafeiyu-voice\index-tts
    set HF_ENDPOINT=https://hf-mirror.com
    set DAFEIYU_HOST=0.0.0.0
    .venv\Scripts\python.exe -u F:\AAA_git项目\packages\dafeiyu-voice-api\server.py

首次调用 /v1/tts 会懒加载模型：本机冷启动实测 **251.7s** 才返回首句，之后 ~4s/句；唱歌 ~17s/首。
客户端（含手机 App）超时务必给到 300s，否则首句必被掐断。

## 4. 接口

- `GET /v1/health`（免鉴权）
- `POST /v1/tts` JSON `{text, lang, emo_alpha=0.65, use_emo}` → `{audio_url}`，`?raw=1` 回 wav
- `POST /v1/sing` multipart `vocal` + `pitch/index_rate=0.60/protect=0.45/volume_envelope=0.50/f0_method=rmvpe`
- `GET /audio/<file>`
- 鉴权：`X-API-Key` 或 `Authorization: Bearer`，key 在 `api_key.txt`（首次自动生成）

## 5. 五个坑（踩过才知道）

1. **中文路径直接死**：wetext 里的 kaldifst 是 C++，打开非 ASCII 路径报
   `[E] Error opening input stream ...\wetext\fsts\traditional_to_simple.fst`。
   → 用 junction 把整套映到英文路径，并从 junction 启动：
   `mklink /J F:\dafeiyu-voice\index-tts F:\AAA_git项目\plugins\index-tts`（Applio 同理）。
   注意 MSYS bash 的 `cd` 会把 junction 解析回真实中文路径，要用 PowerShell/CMD 启动。
2. **torch 2.11+cu128 起不来**：`OSError [WinError 1114] ... c10.dll`。两个环境都降到 2.8.0+cu128。
3. **onnxruntime 装最新会 DLL 初始化失败**，且新版 numpy/scipy 与它互斥：
   钉 onnxruntime 1.18.1 + numpy 1.26.4 + scipy 1.13.1。
4. **w2v-bert-2.0 权重残包**：modelscope 把文件先放 `._____temp`，可能只落一部分（83M/2.3G），
   加载报 `SafetensorError: MetadataIncompleteBuffer`。→ 重新下完整文件并 `cp ._____temp/* .` 或硬链进去。
5. **hf-mirror 有时不通**：加 `HTTPS_PROXY=http://127.0.0.1:7890` 直连 huggingface 下载。
6. **手机端 401 不是网络问题**：能收到 `{"detail":"Invalid or missing API key..."}` 说明隧道和防火墙都已通，
   只是请求头少了 `Bearer ` 前缀（只贴了 key 本体）。正确写法：`Authorization: Bearer <key>`。

## 6. 手机 / 局域网访问

- 服务绑 `0.0.0.0`（`DAFEIYU_HOST`），手机用电脑的局域网 IP：
  `http://172.29.1.192:8000`；装了 Tailscale 的话 `http://100.88.241.51:8000` 在外网也能用。
- Windows 防火墙默认挡入站：管理员身份跑一次
  `netsh advfirewall firewall add rule name="DaFeiYu Voice API 8000" dir=in action=allow protocol=TCP localport=8000`
  （或双击 `open-firewall-8000.bat`）。
- 公网暴露前务必改掉 API key（`DAFEIYU_API_KEY`），这东西没有限流。
