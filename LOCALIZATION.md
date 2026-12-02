# 插件中文更新渠道

此仓库是 j3lvlYounger 维护的非官方简体中文镜像。原作者、许可证和所有原有命令标识符不变。上游完整源文件保留；仅汉化设置标题、设置说明、插件简介、技能描述、技能界面标签、命令简介和加载提示，不改设置键、默认值、枚举值、命令、脚本逻辑及技能正文。

## 自动更新

- GitHub Actions 每 6 小时检查上游 `main`，也可在 Actions 中手动运行。
- 上游 commit 未变时不重新发布。变更时，从完整上游快照重新生成中文包；删除的上游文件也会移除。
- 现有文案使用人工校对的翻译表；新增文案使用开源 Argos Translate 英中模型，在 Actions 运行器本地翻译。不需要第三方 API 密钥或付费翻译服务。
- 仅可显示的元数据进入翻译模型，代码、命令和配置值不翻译。测试或翻译失败不会推送，继续使用上一次成功版本；可在仓库 Actions 查看失败原因。
- 发布版本使用原版号加 `-zh.N` 预发布编号（会随 N 递增，支持语义版本更新比较），确保描述更新后也能刷新插件缓存。
- 不继承或执行作者仓库的 CI、发布工作流，避免在你的账号误发布作者的 npm 包；只保留本镜像的汉化工作流。
- 定时任务可能受 GitHub 排队或账户 Actions 配额影响；公开仓库长期无活动时，GitHub 也可能停用定时任务，需在 Actions 重新启用。

## Ponytail 设置

以下为上游已有配置，未新增开关；是否显示图形设置取决于宿主是否支持 `userConfig`。

| 设置键 | 中文名称 | 原有含义 |
|---|---|---|
| `ledger` | 任务看板 | 每轮记录成本、轮次、用时、token、复用和测试数据。 |
| `webhookUrl` | Webhook 地址 | 可选接收任务 JSON 的 HTTPS 地址；留空不外发。 |
| `webhookToken` | Webhook 令牌 | Webhook Bearer 令牌，保存在系统钥匙串。 |
| `sendNames` | 发送任务名称 | 是否将任务名称发送到 Webhook。 |
| `defaultMode` | 默认模式 | `lite` 轻量、`full` 完整（默认）、`ultra` 严格精简、`off` 关闭自动启用。 |

## Caveman 设置

上游未在 Codex manifest 中提供图形设置面板，不能凭汉化添加一个并声称可用。以下模式由其已有命令及配置控制：

| 值/命令 | 中文说明 |
|---|---|
| `caveman` / `/caveman` | 极简表达，默认模式。 |
| `ultracave` / `/ultracave` | 最高压缩，更多短句片段。 |
| `megacave` / `/megacave` | 文言文表达。 |
| `manual` | 手动启用策略，不是运行模式。 |
| `off` | 关闭自动启用。 |
| `/caveman status` | 只查看当前模式。 |

配置键、值和英语停用短语（`stop ponytail`、`stop caveman`、`normal mode`）保持兼容；此仓库不承诺宿主未实现的设置功能。

## 安装与恢复

Codex 的 marketplace 外层来源和包内 source 都必须指向此镜像；只改一处仍可能拉取作者原仓库。具体链接见 `.localization/config.json`。原版安装来源可在该文件的 `upstream_urls` 找到。

人工修改译文：编辑 `.localization/translations.json`，运行 Actions 并勾选“强制重新生成中文版本”。上游的英文作为精确键；英文更新后会重新翻译，不会套用过期译文。
