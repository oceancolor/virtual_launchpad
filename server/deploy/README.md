# 部署到 Ubuntu（152.136.49.204）

在目标机上确认 `python3`、`nginx`、`rsync`、`ssh` 可用，且现有迷宫游戏（`/` 与 `/music/`）不受影响。

1. 在本机仓库根执行（凭据由 SSH 提供，不写入脚本或仓库）：
   ```bash
   VLP_HOST=ubuntu@152.136.49.204 bash server/deploy/deploy.sh
   ```
2. 在目标机把 `/etc/vlp.env` 填入 `HY_API_KEY`、`HY_BASE_URL`、`HUNYUAN_IMAGE_API_KEY`、`HUNYUAN_IMAGE_BASE_URL`，以及可选 `VLP_OSC_HOST` / `VLP_DMX_HOST`，然后 `systemctl restart vlp`。
3. 把 `server/deploy/nginx-vlp.conf` 的 location 块合并进 `/etc/nginx/conf.d/maze.conf` 的 `location /` 之前，执行 `nginx -t && systemctl reload nginx`（合并前先备份）。合并后地址：
   - 编曲台 `http://152.136.49.204/studio/`
   - API `/api/`，WebSocket cue `/ws/cues/{project_id}`
4. 验证：`curl http://127.0.0.1:8000/health` 与 `curl http://152.136.49.204/api/v1/projects`。

默认不向 OSC/DMX 发送任何数据，只有在 `/etc/vlp.env` 配置目标主机后才启用。
