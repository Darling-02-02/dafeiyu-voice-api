# DaFeiYu Voice API

给 [dafeiyu-voice-model](https://github.com/HeXiaoShu520/dafeiyu-voice-model) 模型包套的 HTTP 接口：
说话走 **IndexTTS-2.5**（零样本克隆 + 情绪参考音频），唱歌走 **Applio / RVC v2**。

状态：本机 RTX 4060 8GB 上实测通过（说话 ~4s/句，唱歌 ~17s/首；服务刚起后首句要等模型加载，最长 4 分钟，客户端超时给足 300s）。

## 给客户端填什么（OpenAI 兼容）

支持 OpenAI 的 `/v1/audio/speech`，所以任何"TTS 服务地址 + Key + 模型名"的客户端直接填：

| 字段 | 值 |
|---|---|
| Base URL / 接口地址 | `http://<host>:8000/v1`（有的客户端要根地址，就去掉 `/v1`） |
| API Key | 见 `api_key.txt` |
| 模型 model | `dafeiyu` |

    curl -X POST http://127.0.0.1:8000/v1/audio/speech \
      -H 'Content-Type: application/json' -H 'X-API-Key: <key>' \
      -d '{"model":"dafeiyu","input":"你好呀","voice":"dafeiyu"}' -o out.wav

`GET /v1/models` 返回 OpenAI 格式列表（`data[].id` = `dafeiyu` / `dafeiyu-sing`），客户端拉模型列表不会报错。
唱歌不是 OpenAI 标准接口（要上传干声文件），只能用 `POST /v1/sing`。

## 启动

    start.bat                # 默认 http://127.0.0.1:8000

或手动：

    cd /d F:\dafeiyu-voice\index-tts
    set HF_ENDPOINT=https://hf-mirror.com
    .venv\Scripts\python.exe -u F:\AAA_git项目\packages\dafeiyu-voice-api\server.py

端口/绑定可用 `DAFEIYU_PORT`、`DAFEIYU_HOST` 覆盖（默认 127.0.0.1:8000）。

## 鉴权

- API key：首次启动自动生成在 `api_key.txt`（也可用环境变量 `DAFEIYU_API_KEY` 覆盖）
- 请求头：`X-API-Key: <key>` 或 `Authorization: Bearer <key>`
- 只有 `GET /v1/health` 免鉴权

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | /v1/health | 免鉴权：{ok, tts_loaded, tts_error, rvc_runtime, models} |
| GET | /v1/models | 模型路径与参数 |
| POST | /v1/tts | JSON `{text, lang, emo_alpha, use_emo, duration_factor, use_emo_text, emo_text}` → `{audio_url}`；`?raw=1` 直接回 wav 字节 |
| POST | /v1/sing | multipart `vocal`(wav/mp3/flac/ogg/m4a) + `pitch`(默认0) `index_rate`(0.60) `protect`(0.45) `volume_envelope`(0.50) `f0_method`(rmvpe) → `{audio_url}` |
| GET | /audio/<file> | 下载生成的音频（输出目录 `F:/dafeiyu-voice/api-outputs`） |

示例：

    KEY=$(cat api_key.txt)

    curl -s -X POST http://127.0.0.1:8000/v1/tts \
      -H "Content-Type: application/json" -H "X-API-Key: $KEY" \
      -d '{"text":"哼，本鱼才没有偷吃你的token呢！","emo_alpha":0.65}'

    curl -s -X POST http://127.0.0.1:8000/v1/sing -H "X-API-Key: $KEY" \
      -F "vocal=@伴奏干声.mp3" -F "pitch=0"

## 目录依赖（本机实际布局）

| 用途 | 路径 |
|---|---|
| IndexTTS 推理代码 + uv venv + 2.5 权重 | `F:/dafeiyu-voice/index-tts` → junction 到 `F:/AAA_git项目/plugins/index-tts` |
| Applio 唱歌运行时（env venv） | `F:/dafeiyu-voice/applio` → junction 到 `F:/AAA_git项目/plugins/Applio` |
| 模型文件（英文路径，RVC 的 .index 不能带中文） | `F:/dafeiyu-voice-models` |
| 输出音频 + 日志 | `F:/dafeiyu-voice/api-outputs` |

路径可用 `DAFEIYU_INDEX_TTS_DIR` / `DAFEIYU_APPLIO_DIR` / `DAFEIYU_MODEL_DIR` / `DAFEIYU_OUT_DIR` 覆盖。

> **ASCII 路径是硬要求**：wetext 的 kaldifst（C++）打不开非 ASCII 路径，直接用
> `F:\AAA_git项目\plugins\index-tts` 启动会报
> `[E] Error opening input stream ...wetext\fsts\traditional_to_simple.fst`。
> 所以用 junction 把中文字典映到 `F:\dafeiyu-voice\`，并始终从该路径启动。

## 环境坑（已踩过）

- `torch 2.11+cu128` 在本机 c10.dll 初始化失败 → index-tts 与 Applio 都钉 `torch==2.8.0+cu128`。
- Applio 侧：`onnxruntime 1.18.1` + `numpy 1.26.4` + `scipy 1.13.1`（更新的 numpy/scipy 与 onnxruntime 互相打架）。
- w2v-bert-2.0 权重（2.3G）从 ModelScope 下到 `checkpoints/hf_cache/w2v-bert-2.0/`，注意 modelscope 会先把文件放在 `._____temp`，需手动搬到上层。
- Applio 首次推理要 `rmvpe.pt`(173M) 与 contentvec；hf-mirror 直连不通时用 `HTTPS_PROXY=http://127.0.0.1:7890`。
