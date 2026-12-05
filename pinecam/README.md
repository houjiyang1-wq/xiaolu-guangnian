# 小鹿光年 × 松果 CAM

这个集成不重写 O5 Harness，也不抢摄像头和麦克风。松果 CAM 继续负责实时看、听、说；板上的小鹿记忆服务负责长期回忆、检索、引用和主动对话引子。

## 组成

- O5 Harness：前台 MiniCPM-o 5 负责实时对话，配置来自 `o5_overlay.json`。
- 本地记忆服务：`memoir_context`，监听 `127.0.0.1:8787`，数据在 `/root/xiaolu/data/memoir.db`。
- 四个 Harness 工具：
  - `remember_moment`：保存用户刚讲的一段回忆。
  - `recall_moments`：检索带原文的证据。
  - `get_companion_prompt`：取一个回忆引子，用于“陪我聊聊”。
  - `list_recent_moments`：列出最近保存的回忆。

## 部署

先在电脑上确认板子能 SSH：

```powershell
ssh root@<板子IP>
```

然后在仓库根目录执行：

```powershell
.\pinecam\deploy.ps1 -BoardIp <板子IP>
```

脚本会：

1. 上传 `memoir_context` 和 `pinecam` 到 `/root/xiaolu/`。
2. 备份已有的 `/root/o5_config.json`。
3. 以现有 `/root/o5_config.json` 为基准合并 `o5_overlay.json`，保留后续绑定/调整过的字段；只有首次部署才从 `config.example.json` 初始化。
4. 安装并启动 `xiaolu-memoir.service`。
5. 安装“小鹿光年”首页应用并刷新 launcher。

安装完成后，首页会出现“小鹿光年”图标。点开后会直接启动 O5 Harness，不需要再点第二层按钮；应用会在启动前检查记忆服务。

执行前请先在松果 CAM 首页退出 O5 Harness，否则 Harness 退出时可能把旧配置写回。

如果电脑没有 `scp`，也可以手动执行同等操作：

```bash
ssh root@<板子IP> "mkdir -p /root/xiaolu"
scp -r memoir_context root@<板子IP>:/root/xiaolu/
scp -r static root@<板子IP>:/root/xiaolu/
scp -r pinecam root@<板子IP>:/root/xiaolu/
ssh root@<板子IP> "cd /root/xiaolu && python3 pinecam/setup_on_device.py"
```

## 验证

在板子上：

```bash
systemctl status xiaolu-memoir.service
curl http://127.0.0.1:8787/health
```

查看阶段回忆录和回忆卡片：在电脑上开一个 SSH 隧道，然后打开 `http://127.0.0.1:8787/`：

```powershell
ssh -L 8787:127.0.0.1:8787 root@<板子IP>
```

网页底部有「回忆录」入口。它读取板端 `/root/xiaolu/data/memoir.db`，生成带引用的阶段草稿，不会另存一份记忆。

然后在首页退出并重新打开 O5 Harness，先验证模型：

> 请只回答松果两个字。

再验证记忆：

1. 对设备说：“记住：外婆年轻时在苏州当老师，最喜欢桂花糕。”
2. 问：“外婆喜欢吃什么？”
3. 说：“陪我聊聊。”设备应调用 `get_companion_prompt`，用一个记忆引子开启对话。

也可以从电脑或板子上直接测工具：

```bash
curl -s -X POST http://127.0.0.1:8787/v1/tools/remember \
  -H 'Content-Type: application/json' \
  -d '{"transcript":"外婆年轻时在苏州当老师，最喜欢桂花糕。","people":["外婆"],"places":["苏州"]}'

curl -s -X POST http://127.0.0.1:8787/v1/tools/recall \
  -H 'Content-Type: application/json' \
  -d '{"question":"外婆喜欢吃什么？"}'
```

## 当前边界

- 这个版本保存的是转写文字和结构化元数据，不保存音频/视频原文。长期多媒体记忆需要再接对象存储或本地媒体目录。
- 为降低语音交互延迟，O5 视频默认降到 10fps / JPEG 质量 50；如果网络仍然卡，优先换 5GHz Wi-Fi 或 USB 网络。
- 设备扫码绑定使用 `api.modelbest.cn`，配置中必须保持 `network.publicNetwork=false`；`o5gw.modelbest.cn` 公网网关需要个人 API Key，不能和扫码绑定凭证混用。
- O5 Harness 的屏幕 UI 不能改成小鹿光年的时间线；回忆管理页目前在电脑/手机浏览器里。要把它放到 2.4 寸屏上，需要另写 MaixPy 应用，并处理它与 Harness 的设备独占。
- “主动”目前是通过 `taskPrompt` 和 `get_companion_prompt` 在会话开始时触发。真正定时、离开检测或摄像头事件驱动的主动开口，需要再接一个板端调度器/MaixPy 应用；不能假装当前配置已经具备持续后台监听。
- 不要把自己的 API Key 写进仓库或 O5 配置。设备扫码绑定后，Harness 使用设备凭证；本地记忆服务不需要模型 Key。
