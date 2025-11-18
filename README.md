# 音频流服务器项目

这是一个基于WebSocket和HTTP的音频流服务器项目，支持实时音频数据采集、传输、存储和管理。服务器使用Python实现，前端使用JavaScript，提供了完整的音频处理解决方案。

## 项目功能

### 后端服务器功能
- **WebSocket音频流接收**：通过WebSocket实时接收客户端发送的音频数据
- **音频文件存储**：自动保存原始PCM音频数据并转换为WAV格式（无需依赖ffmpeg）
- **HTTP API接口**：提供多种API端点用于系统监控和文件管理
- **WebSocket命令处理**：支持多种控制命令，实现远程管理和监控
- **自动清理功能**：支持定期清理过期的音频文件
- **完善的错误处理和日志记录**：确保系统稳定运行和问题排查

### 前端功能
- **音频录制**：使用浏览器的MediaRecorder API捕获音频数据
- **实时传输**：通过WebSocket将音频数据实时传输到服务器
- **录音控制**：提供开始、暂停、停止录音的功能
- **状态显示**：实时显示录音状态和连接信息

## 目录结构

```
test_front_backend/
├── backend/                  # 后端服务器代码
│   ├── audio_files/          # 音频文件存储目录
│   ├── audio_service.log     # 服务日志文件
│   ├── requirements.txt      # Python依赖包列表
│   └── websocket_server.py   # WebSocket和HTTP服务器主程序
└── frontend/                 # 前端代码
    ├── app.js                # 前端主要逻辑代码
    └── index.html            # 前端页面
```

## 技术栈

### 后端
- **Python 3.7+**
- **websockets 12.0**：WebSocket服务器实现
- **asyncio**：异步IO支持

### 前端
- **HTML5**
- **JavaScript (ES6+)**
- **MediaRecorder API**：浏览器音频录制
- **WebSocket API**：与服务器通信

## 安装和部署

### 后端安装

1. 进入后端目录
```bash
cd backend
```

2. 安装依赖
```bash
pip install -r requirements.txt
```

3. 启动服务器
```bash
python websocket_server.py
```

服务器将在以下端口启动：
- WebSocket服务：8000端口
- HTTP API服务：8001端口

### 前端部署

将frontend目录下的文件部署到任何Web服务器，或直接在浏览器中打开index.html文件。

## API文档

### HTTP API端点

#### 1. 健康检查
- **URL**: `/health`
- **方法**: GET
- **功能**: 检查服务器是否正常运行
- **响应**: 
  ```json
  {
    "status": "ok",
    "service": "audio-stream-server",
    "timestamp": "2023-07-15T12:34:56.789Z",
    "active_connections": 5
  }
  ```

#### 2. 音频文件列表
- **URL**: `/audio-files`
- **方法**: GET
- **功能**: 获取服务器上所有音频文件的列表
- **响应**: 
  ```json
  {
    "status": "ok",
    "files": [
      {
        "filename": "audio_20230715_123456_abcdef.wav",
        "size": 1234567,
        "created_at": "2023-07-15T12:34:56.789Z",
        "modified_at": "2023-07-15T12:34:56.789Z"
      }
    ],
    "total": 1
  }
  ```

#### 3. 服务器状态
- **URL**: `/status`
- **方法**: GET
- **功能**: 获取服务器当前状态信息
- **响应**: 
  ```json
  {
    "status": "ok",
    "timestamp": "2023-07-15T12:34:56.789Z",
    "active_connections": 5,
    "audio_files_count": 10,
    "total_storage_used": 12345678,
    "storage_directory": "/path/to/audio_files",
    "server_version": "1.0.0"
  }
  ```

### WebSocket命令

客户端可以通过WebSocket连接发送JSON格式的命令：

#### 1. Ping命令
```json
{
  "type": "control",
  "command": "ping"
}
```

#### 2. 获取服务器状态
```json
{
  "type": "control",
  "command": "get_status"
}
```

#### 3. 获取文件列表
```json
{
  "type": "control",
  "command": "list_files"
}
```

#### 4. 清理旧文件
```json
{
  "type": "control",
  "command": "clean_files",
  "params": {
    "max_age_hours": 24
  }
}
```

#### 5. 获取连接信息
```json
{
  "type": "control",
  "command": "get_connections"
}
```

## 音频格式说明

- **采样率**: 16kHz
- **位深度**: 16位
- **声道**: 单声道
- **字节序**: 小端序
- **格式**: PCM原始数据，服务端自动转换为WAV格式

## 使用示例

### 启动录音并发送到服务器
1. 打开前端页面
2. 点击"开始录音"按钮
3. 系统会自动连接到WebSocket服务器并开始传输音频数据
4. 点击"停止录音"按钮结束录制

### 查看服务器状态
访问 `http://localhost:8001/status` 查看服务器状态信息

### 查看文件列表
访问 `http://localhost:8001/audio-files` 查看所有音频文件

## 配置和扩展

### 修改端口配置
编辑`websocket_server.py`中的`main()`函数，可以修改WebSocket和HTTP服务器的监听端口：

```python
# 启动WebSocket服务器
websocket_server = await websockets.serve(
    handle_connection,
    "0.0.0.0",
    8000,  # 可以修改为其他端口
    extra_headers=[
        ("Access-Control-Allow-Origin", "*"),
        ("Access-Control-Allow-Credentials", "true")
    ]
)

# 启动HTTP服务器
http_server = await asyncio.start_server(
    http_server_handler,
    "0.0.0.0",
    8001  # 可以修改为其他端口
)
```

### 修改音频文件存储目录
编辑`websocket_server.py`中的`AUDIO_DIR`常量：

```python
# 音频文件保存目录
AUDIO_DIR = "audio_files"  # 可以修改为其他目录
```

## 故障排除

### 常见问题

1. **WebSocket连接失败**
   - 检查服务器是否正在运行
   - 确认端口8000是否被占用
   - 检查防火墙设置

2. **音频文件没有保存**
   - 检查服务器是否有权限写入`AUDIO_DIR`目录
   - 查看日志文件`audio_service.log`中的错误信息

3. **HTTP API访问失败**
   - 确认端口8001是否被占用
   - 检查URL路径是否正确

## 日志

服务器日志保存在`audio_service.log`文件中，记录了所有重要的操作和错误信息，可以用于问题排查。

## 许可证

本项目采用MIT许可证。

## 联系方式

如有任何问题或建议，请联系项目维护者。