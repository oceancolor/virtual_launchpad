---
description: 发布到 GitHub、WorkBuddy 线上地址或 152.136.49.204/music/ 时参考
alwaysApply: false
enabled: true
---

# 发布与部署约定

- **GitHub**：`origin` = `https://github.com/oceancolor/virtual_launchpad.git`，默认分支 `main`，本地身份 Benjamin（noreply 邮箱 oceancolor / users.noreply.github.com）。本机无 `gh` CLI；如需建仓用 GitHub REST API，token 从 `git credential fill` 读取且不要打印。
- **WorkBuddy 线上应用**：`publish-christmas-launchpad/index.html` 与 `publish-live-stage/index.html` 是加了 analytics 标签的发布副本，线上地址见 @README.md。
  - 圣诞：https://christmas-live-grid.app.workbuddy.host/?sharecode=GSHWFH64MC
  - Shimokawa：https://shimokawa-live-grid.app.workbuddy.host/?sharecode=UR7PQL67WO
  - 更新线上前把新成品复制进对应 publish 目录并保留 analytics 标签，发布后核对线上 md5 / 关键字符串。
- **自建服务器**：`http://152.136.49.204/music/`，nginx 配置在 `/etc/nginx/conf.d/maze.conf` 的 `location /` 前加 `location = /music {301}` 与 `location ^~ /music/ { alias /var/www/music/; index index.html; }`；文件放 `/var/www/music/{index.html,christmas-live-virtual-launchpad.html}`。改动前备份配置并执行 `nginx -t && nginx -s reload`，同时确认根路径迷宫游戏不受影响。
- 部署凭据只在本机使用，不要写进仓库或记忆。
