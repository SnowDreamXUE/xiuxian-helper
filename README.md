# 小小修仙 QQ 机器人助手

基于 QQ 官方机器人平台运行，接收秘域结算消息并生成灵石、修为、道具收益摘要。

## 当前功能

- 用户在群里发送“秘域结算”，无需 @ 辅助机器人。
- 首次部署到某个群时，发送 `@辅助机器人 日常`，随后等待小小修仙回复带有用户 @ 提及的“今日日常清单”，用于绑定该群的小小修仙发送者身份。
- 用户完成小小修仙的认证后，小小修仙发送完整秘域结算消息并 @ 到对应请求用户时，解析灵石、修为和道具收益，并保存结算消息到达时间。
- 识别成功的 BOSS 战斗，并将战斗过程与后续秘域结算关联，单独记录 BOSS 名称、修为、击败时间和秘域间隔。第三次 BOSS 记录起显示平均间隔。
- 同一群的不同用户可以同时等待各自的结算消息。

没有收到包含“此行探毕”的完整结算消息时，不写入结算记录。

## 数据库

当前模型包含三张表：

- `groups` 保存群标识和已识别的小小修仙发送者身份。
- `realm_settlements` 保存匹配成功的结算消息、收益摘要和三个地区阶段文本，并以消息标识防止重复写入。
- `realm_boss_defeats` 保存成功 BOSS 战斗及其关联的秘域结算、击败时间和统计数据。战斗消息先到时会暂存为未关联记录，收到对应结算后再补齐用户和奖励信息。

启动时 `create_all` 会创建缺少的表，包括新增的 `realm_boss_defeats`，不会创建 MySQL 数据库本身。部署前需要先创建配置中指定的数据库，并配置对应的数据库账号权限。

QQ 名称从群消息事件的 `author.member_nickname` 或 `author.username` 读取，按结算请求时的值保存。平台事件未提供名称时，`user_qq_name` 为空。

## 配置与启动

安装依赖：

```bash
python -m pip install -r requirements.txt
```

复制示例配置并填写数据库与 QQ 机器人凭证：

```bash
cp config.example.toml config.toml
```

启动机器人：

```bash
python run.py
```

初始化数据库表后退出：

```bash
python run.py --init-db
```

配置读取代码位于 `config/loader.py`，配置文件和模板位于项目根目录。本地 `config.toml` 已加入 `.gitignore`。数据库密码填写在 `[database].password`。QQ AppID 和 AppSecret 可填写在配置文件，也可按示例从环境变量读取。

## 目录结构

```text
.
├── run.py
├── requirements.txt
├── config.toml
├── config.example.toml
├── config/
│   └── loader.py
├── bot/
│   ├── client.py
│   ├── runtime.py
│   ├── handlers/group_message.py
│   ├── services/
│   │   ├── message_router.py
│   │   └── realm_request.py
│   ├── parsers/
│   ├── models/
│   ├── persistence/
│   └── platform/qq/
└── web/
```
