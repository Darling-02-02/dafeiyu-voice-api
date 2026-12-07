# DaFeiYu Voice API

给大肥鱼音色包 [dafeiyu-voice-model](https://github.com/HeXiaoShu520/dafeiyu-voice-model)（只有 4 个模型文件）套一层 HTTP：

```
说话 → IndexTTS-2.5     唱歌 → Applio / RVC v2     外壳 → FastAPI + API Key
```

实测（RTX 4060 8G）：冷启动首句 ~250s，之后说话 **~4s/句**，唱歌 **~17s/首**。

## 1. 跑起来

| 步骤 | 做什么 |
|---|---|
| ① 模型 | 4 个文件放**纯英文**目录 `F:\dafeiyu-voice-models\`（2 wav / 1 pth / 1 index） |
| ② 环境 | `index-tts`(.venv) 管说话、`Applio`(env) 管唱歌，版本见 [DEPLOY.md](DEPLOY.md) |
| ③ 启动 | 见下 |

```bat
mklink /J F:\dafeiyu-voice\index-tts <index-tts 仓库路径>
set HF_ENDPOINT=https://hf-mirror.com
set DAFEIYU_HOST=0.0.0.0
F:\dafeiyu-voice\index-tts\.venv\Scripts\python.exe -u server.py
```

> 必须从**英文路径**启动（junction），中文路径会让 kaldifst 打不开 FST。

## 2. 调用

鉴权一律带 key（`api_key.txt`，首次自动生成）：`X-API-Key: <key>` 或 `Authorization: Bearer <key>`。

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/v1/health` | 探活，**免鉴权** |
| GET | `/v1/models` | OpenAI 格式模型列表 |
| POST | `/v1/tts` | `{"text":"..."}` → `{"audio_url"}`；`?raw=1` 直接回 wav |
| POST | `/v1/audio/speech` | OpenAI 兼容：`{"model":"dafeiyu","input":"..."}` → wav |
| POST | `/v1/sing` | multipart 干声 `vocal` + pitch/index_rate/protect/f0_method |
| GET | `/audio/<file>` | 下载生成结果 |

```bash
curl -X POST 'http://127.0.0.1:8000/v1/tts?raw=1' \
  -H 'Authorization: Bearer <key>' -H 'Content-Type: application/json' \
  -d '{"text":"你好呀"}' -o out.wav
```

## 3. 手机 / 局域网

电脑放行一次防火墙（管理员跑 `open-firewall-8000.bat`），手机填：

| 字段 | 值 |
|---|---|
| 请求地址 | `http://<PC-IP>:8000/v1/tts?raw=1` |
| 方法 | POST |
| 请求头 | `Authorization: Bearer <key>` ← `Bearer ` 前缀不能省 |
| 请求体 | `{"text": "{text}"}` |
| 音频字段 | 留空 |

同网段直连 `172.x`，外网走 Tailscale 的 `100.x.x.x`。超时给 300s（首句要加载模型）。

## 4. 出问题先看

[DEPLOY.md](DEPLOY.md) —— 完整步骤 + 6 个真踩过的坑（中文路径 / torch 版本 / onnxruntime / 权重残包 / 首句慢 / 401 不是网络问题）。

## 贡献者

- **大肥鱼** — 音色设计、接口形态与全部实测数据
- [Darling-02-02](https://github.com/Darling-02-02) — 部署与工程实现
