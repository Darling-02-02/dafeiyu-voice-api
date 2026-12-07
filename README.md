# DaFeiYu Voice API

模型包 [dafeiyu-voice-model](https://github.com/HeXiaoShu520/dafeiyu-voice-model)（只有 4 个模型文件）的 HTTP 外壳：
说话走 **IndexTTS-2.5**，唱歌走 **Applio / RVC v2**。

本机实测：RTX 4060 8GB，说话 ~4s/句、唱歌 ~17s/首（服务刚起后首句要加载模型，最长 250s）。

## 快速开始

1. 模型文件放英文目录 `F:\dafeiyu-voice-models\`（4 个文件：2 个 wav、1 个 pth、1 个 index）。
2. 两个环境：`index-tts`（torch 2.8.0+cu128）说话、`Applio`（torch 2.8.0+cu128 + onnxruntime 1.18.1 + numpy 1.26.4 + scipy 1.13.1）唱歌。
3. 用 junction 映到英文路径后启动：

       mklink /J F:\dafeiyu-voice\index-tts F:\AAA_git项目\plugins\index-tts
       set HF_ENDPOINT=https://hf-mirror.com
       set DAFEIYU_HOST=0.0.0.0
       F:\dafeiyu-voice\index-tts\.venv\Scripts\python.exe -u server.py

详细步骤与踩坑见 [DEPLOY.md](DEPLOY.md)。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/v1/health` | 探活（免鉴权） |
| GET | `/v1/models` | OpenAI 格式模型列表（`dafeiyu` / `dafeiyu-sing`） |
| POST | `/v1/tts` | `{"text": "..."}` → `{"audio_url"}`；加 `?raw=1` 直出 wav |
| POST | `/v1/audio/speech` | OpenAI 兼容：`{"model":"dafeiyu","input":"..."}` → wav 字节 |
| POST | `/v1/sing` | multipart `vocal`（干声）+ pitch/index_rate/protect/volume_envelope/f0_method |
| GET | `/audio/<file>` | 下载生成结果 |

鉴权：`X-API-Key: <key>` 或 `Authorization: Bearer <key>`，key 见 `api_key.txt`（首次自动生成）。

    curl -X POST 'http://127.0.0.1:8000/v1/tts?raw=1' \
      -H 'Authorization: Bearer <key>' -H 'Content-Type: application/json' \
      -d '{"text":"你好呀"}' -o out.wav

## 手机 / 局域网

手机 App 字段填法：

| 字段 | 值 |
|---|---|
| 请求地址 | `http://<PC-IP>:8000/v1/tts?raw=1` |
| 方法 | POST |
| 请求头 | `Authorization: Bearer <key>` |
| 请求体 | `{"text": "{text}"}` |
| 音频字段 | 留空 |

电脑端需放行一次：`open-firewall-8000.bat`（管理员）。外网走 Tailscale 的 `100.x.x.x` 即可。
