# Cell Tide

A multiplayer world of cells where every species runs on a program you write. Draw a flowchart, write a few lines of Python, or plug in a neural network.

一个多人细胞世界：每个物种都靠你写的程序活着。画流程图、写几行 Python，或接入神经网络。

## Install / 安装

```bash
pip install celltide
```

Needs Python 3.10+. If your system refuses `pip install` (recent Linux and macOS), use `pipx install celltide`.
需要 Python 3.10 以上；系统不允许直接 `pip install` 时用 `pipx install celltide`。

## Start / 开始

```bash
celltide server    # host a world / 开服
celltide client    # join it; your browser opens / 加入，浏览器自动打开
```

## Ports / 端口

The first run writes a settings file in the current folder, with every option explained. Edit it and start again.
第一次运行会在当前目录生成设置文件，每一项都有说明；改完重新启动即可。

| File / 文件 | Setting / 设置 | Default / 默认 | |
| :--- | :--- | :--- | :--- |
| `server.properties` | `server-port` | `8765` | game port players connect to / 游戏端口 |
| `server.properties` | `web-port` | `8080` | observatory page / 观察页面 |
| `client.properties` | `web-port` | `8081` | player page / 玩家页面 |
| `client.properties` | `server` | `ws://localhost:8765` | where to connect / 服务器地址 |

To change one for a single run: `celltide server --port 25565 --http-port 9000`.
只改一次也可以写在命令里。

On a server, open the game port in the firewall. There is no authentication or encryption, so play with people you trust. Species and world rules are Python code and are not sandboxed: run only code you trust.
云服务器记得放行游戏端口。游戏没有身份验证和加密；物种与世界规则是 Python 代码，只运行可信的代码。

Source, guides and the desktop and Android apps: <https://github.com/angushushu/celltide>
