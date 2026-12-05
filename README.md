# 小鹿光年

一台会做人生访谈、能记住细节、知道什么时候停下来的 AI 回忆录相机。

本项目是面向松果 CAM 的 clean-room 原型：不包含任何原小程序代码、素材或鉴权绕过，重点复现“长期记忆 + 可追溯回忆 + 语音陪伴”的完整链路。

## 现在能做什么

- 通过松果 CAM 的 O5 Harness 进行实时语音对话。
- 用户讲述第一人称经历后，调用 `remember_moment` 写入长期回忆。
- 按人物、地点、时间和全文检索，返回带原文出处的上下文。
- 生成可追溯的阶段回忆录草稿。
- 在浏览器后台查看时间线、记忆详情和阶段书稿。
- 通过 O5 工具主动取回一个回忆引子，开启下一次对话。

当前版本聚焦“语音对话 + 记忆闭环”。人脸/表情安全、法语/群体模式和完整成书仍是下一步。

## 架构

```text
麦克风 / 摄像头
      │
      ▼
松果 CAM · O5 Harness
MiniCPM-o 5（通过 ModelBest MAP 设备绑定）
      │
      ├── remember_moment      写入长期回忆
      ├── recall_moments       带引用检索
      ├── get_companion_prompt 主动对话引子
      └── list_recent_moments  最近回忆
      │
      ▼
memoir_context · 127.0.0.1:8787
      │
      ├── SQLite 原文与结构化事实
      ├── FTS5 中英文检索
      └── 阶段回忆录与来源引用
```

电脑端的 `8787` 和松果 CAM 板端的 `8787` 是两套独立数据库。设备交互写入板端库；远程查看板端后台需要 SSH 隧道。

## 目录

```text
memoir_context/   Python 记忆服务、HTTP API、SQLite 存储和检索
static/           浏览器后台：时间线、记录、问答、回忆录、设置
pinecam/          O5 配置、板端部署、launcher 应用和 systemd 服务
tests/            存储、HTTP API、O5 配置合并测试
docs/             产品架构、记忆层级和群体对话设计
showcase/         可滚动的项目介绍页
scripts/          截图、图标生成等开发脚本
```

## 本地运行

要求 Python 3.10+，不需要第三方 Python 依赖。

```powershell
python -m memoir_context.server --db data/memoir.db --port 8787
```

打开 http://127.0.0.1:8787/ 。

空库可以在页面里放入示例回忆，也可以直接调用 API：

```powershell
$body = @{
  client_event_id = "demo:2026-12-05:001"
  occurred_at = "1998-06-01"
  title = "第一次坐火车"
  transcript = "妈妈带我去北京，在车上吃了两个茶叶蛋。"
  people = @("妈妈")
  places = @("北京")
  tags = @("旅行", "家庭")
  importance = 0.8
  visibility = "private"
} | ConvertTo-Json -Depth 4

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8787/v1/memories `
  -ContentType "application/json; charset=utf-8" `
  -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

`client_event_id` 用于设备重试去重，同一个 ID 不会写入第二条。

## 松果 CAM 部署

部署前先在设备首页完全退出 O5 Harness，否则旧配置可能在退出时被写回。

```powershell
.\pinecam\deploy.ps1 -BoardIp <板子IP>
```

脚本会：

1. 上传 `memoir_context`、`static` 和 `pinecam` 到 `/root/xiaolu/`。
2. 备份板端 `/root/o5_config.json`。
3. 在保留设备绑定字段的前提下，合并 `pinecam/o5_overlay.json`。
4. 安装并启动 `xiaolu-memoir.service`。
5. 把“小鹿光年”加入松果 CAM 首页。

部署后在设备上重新打开“小鹿光年”。启动器会检查记忆服务，然后直接进入 O5 Harness。

### 查看板端真实后台

板端服务只监听 `127.0.0.1:8787`。在电脑上开 SSH 隧道：

```powershell
ssh -N -L 8788:127.0.0.1:8787 root@<板子IP>
```

保持这个终端窗口不要关闭，然后打开：

http://127.0.0.1:8788/

这里显示的才是松果 CAM 的真实记忆库。电脑本机的 `8787` 不会自动收到设备记录。

### 验证记忆

对设备说：

> 我刚才和朋友排练时发生了一件小事……

设备应先调用 `remember_moment`，再回答。随后刷新 `8788` 后台即可看到新记录。

如果对话存在但后台没有记录，优先检查：

```bash
journalctl -u xiaolu-memoir --since "10 minutes ago" --no-pager
```

并确认日志里出现了 `POST /v1/tools/remember ... 200`，而不是只有普通助手回复。

## 记忆规则

板端提示词要求：

- 用户讲述第一人称经历、见闻、人物互动、地点、情绪或日常片段时，先调用 `remember_moment`。
- 模型不自行判断“值不值得记”，也不需要用户明确说“记住”。
- `transcript` 保留用户原话和上下文，不写空泛摘要。
- `occurred_at` 只有用户明确说出日期时才填写；不确定就省略。
- 用户问过去时，先调用 `recall_moments`，只根据证据回答。

模型工具调用仍可能受网络、模型输出或设备状态影响；本项目不会把“每句聊天都自动入库”说成已经实现。

## API

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/health` | 健康检查 |
| `GET` | `/v1/memories?limit=50` | 按时间倒序列出回忆 |
| `POST` | `/v1/memories` | 写入回忆，支持 `client_event_id` 幂等 |
| `GET` | `/v1/memories/{id}` | 读取一条回忆 |
| `DELETE` | `/v1/memories/{id}` | 硬删除并清理检索索引 |
| `GET` | `/v1/memoir?limit=100` | 生成阶段回忆录草稿 |
| `POST` | `/v1/context` | 检索并返回带 `[M1]` 引用的上下文 |
| `POST` | `/v1/ask` | 检索、组装上下文并调用兼容 LLM |
| `POST` | `/v1/tools/remember` | 松果 CAM 记忆写入工具 |
| `POST` | `/v1/tools/recall` | 松果 CAM 带引用检索工具 |
| `POST` | `/v1/tools/companion-prompt` | 主动对话引子 |
| `POST` | `/v1/tools/recent` | 最近回忆列表 |

示例：

```powershell
$body = @{
  question = "妈妈第一次带我去北京是什么时候？"
  limit = 6
  audience = "owner"
  max_chars = 6000
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8787/v1/context `
  -ContentType "application/json" `
  -Body ([Text.Encoding]::UTF8.GetBytes($body)) |
  ConvertTo-Json -Depth 8
```

`/v1/context` 不需要大模型，适合先验证召回质量。`/v1/ask` 需要配置 OpenAI 兼容接口：

```powershell
$env:MEMOIR_LLM_BASE_URL = "https://api.openai.com/v1"
$env:MEMOIR_LLM_API_KEY = "你的 key"
$env:MEMOIR_LLM_MODEL = "gpt-4o-mini"
```

未配置密钥时 `/v1/ask` 返回 503，不会伪造答案。

如果服务监听非本机地址，必须先设置访问令牌，否则服务拒绝启动：

```powershell
$env:MEMOIR_API_TOKEN = "一个足够长的随机令牌"
python -m memoir_context.server --host 0.0.0.0 --port 8787
```

## 展示材料

```powershell
python -m http.server 8796 --bind 127.0.0.1 --directory showcase
```

- 项目介绍页：http://127.0.0.1:8796/

## 测试

```powershell
python -m unittest discover -s tests -v
```

当前测试覆盖：

- 中英文回忆写入、检索、引用和字符预算。
- `client_event_id` 幂等与删除清理。
- O5 工具接口和单数字时间格式兼容。
- O5 配置合并时保留模板工具和设备字段。
- 静态页面与路径穿越防护。

## 隐私边界

- `data/`、`*.db`、`*.db-wal` 和 `*.db-shm` 已在 `.gitignore` 中排除。
- 仓库不包含设备密码、MAP 凭证、个人 API Key 或真实回忆数据库。
- `pinecam/o5_overlay.json` 只包含提示词和工具定义，不包含扫码绑定凭证。
- 板端服务默认只监听 `127.0.0.1`，不要把无鉴权的 SQLite 服务直接暴露到公网。
- 如果要接云端后台，建议让板端主动通过 HTTPS 出站同步，而不是做公网端口映射。

## 当前限制

- 当前保存的是转写文字和结构化元数据，不保存音频/视频原片。
- O5 只在模型调用工具时入库；模型未调用时不会产生记录。
- 板端后台需要手动 SSH 隧道，尚未实现云端实时同步和页面自动刷新。
- 人脸/表情安全、法语识别、群体回忆录和完整成书仍在后续设计中。
- 模型、MAP 绑定和 O5 Harness 版本可能随平台升级变化，部署前请对照官方文档。

## 设计文档

- [产品与记忆架构](docs/memoir-companion-product-architecture.md)
- [当前服务架构](docs/architecture.md)
- [多语言与群体记忆](docs/multilingual-group-memory-architecture.md)
- [松果 CAM 集成说明](pinecam/README.md)

## 第三方平台

- [松果 CAM 开发文档](https://github.com/TheNight-Watch/pineacam-docs)
- [MiniCPM 文档](https://openbmb.cn/docs/)
- [ModelBest MAP 平台](https://platform.modelbest.cn)

本项目是独立黑客松原型，不代表上述平台的官方产品。
