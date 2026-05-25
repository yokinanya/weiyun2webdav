# weiyun2webdav

微云 MCP WebDAV 网关服务。微云 MCP Token 由客户端通过 WebDAV Basic Auth 随请求携带，
服务端不保存 token。

## 配置

可选：

```bash
export WEIYUN_MCP_URL="https://www.weiyun.com/api/v3/mcpserver"
export WEIYUN_ENV_ID=""
export TMP_DIR="/tmp"
export DAV_PREFIX="/dav"
```

## 运行

```bash
uv sync
uv run -m uvicorn weiyun2webdav.main:create_app --factory --host 0.0.0.0 --port 8000
```

## Docker 部署

构建并运行：

```bash
docker compose up -d --build
```

或直接使用 Docker：

```bash
docker build -t weiyun2webdav:local .
docker run --rm -p 8000:8000 \
  -e WEIYUN_MCP_URL="https://www.weiyun.com/api/v3/mcpserver" \
  -e TMP_DIR="/tmp/weiyun2webdav" \
  -e DAV_PREFIX="/dav" \
  --tmpfs /tmp/weiyun2webdav \
  weiyun2webdav:local
```

微云 MCP Token 不需要放进容器环境变量；客户端连接 WebDAV 时通过 Basic Auth 的 password 传入。

## WebDAV

入口固定为 `/dav`，使用 Basic Auth：

- username：任意非空值
- password：微云 MCP Token

```bash
curl -u "weiyun:你的微云 MCP Token" -X PROPFIND http://127.0.0.1:8000/dav/ -H 'Depth: 1'
```

支持 `PROPFIND`、`GET`、`PUT`、`MKCOL`、`DELETE`、`MOVE`。

GNOME 文件管理器连接地址：

```text
dav://127.0.0.1:8000/dav/
```

## Nginx 子路径反向代理

如果要通过 `https://example.com:5552/weiyun/dav/` 访问，设置：

```bash
export DAV_PREFIX="/weiyun/dav"
```

Nginx 示例：

```nginx
location /weiyun/dav/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_request_buffering off;
    client_max_body_size 0;
}
```

客户端连接地址：

```text
davs://example.com:5552/weiyun/dav/
```
