import asyncio
import websockets
import json
import os
import uuid
import logging
from datetime import datetime
import sys
import time

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("audio_service.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 音频文件保存目录
AUDIO_DIR = "audio_files"
if not os.path.exists(AUDIO_DIR):
    os.makedirs(AUDIO_DIR)
    logger.info(f"创建音频文件目录: {AUDIO_DIR}")

# 连接管理
class ConnectionManager:
    def __init__(self):
        self.active_connections = {}
        self.audio_buffers = {}
        self.file_paths = {}
    
    def add_connection(self, websocket, client_id):
        self.active_connections[client_id] = websocket
        self.audio_buffers[client_id] = bytearray()
        
        # 为每个连接生成唯一的音频文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"audio_{timestamp}_{uuid.uuid4().hex[:8]}.raw"
        file_path = os.path.join(AUDIO_DIR, filename)
        self.file_paths[client_id] = file_path
        
        return file_path, filename
    
    def remove_connection(self, client_id):
        if client_id in self.active_connections:
            del self.active_connections[client_id]
        if client_id in self.audio_buffers:
            del self.audio_buffers[client_id]
        if client_id in self.file_paths:
            del self.file_paths[client_id]
    
    def add_audio_data(self, client_id, data):
        if client_id in self.audio_buffers:
            self.audio_buffers[client_id].extend(data)
    
    def save_audio_to_raw(self, client_id):
        if client_id in self.audio_buffers and client_id in self.file_paths:
            try:
                file_path = self.file_paths[client_id]
                with open(file_path, 'wb') as f:
                    f.write(self.audio_buffers[client_id])
                file_size = len(self.audio_buffers[client_id])
                logger.info(f"音频文件已保存: {file_path}, 大小: {file_size} 字节 ({file_size/1024:.2f} KB)")
                return file_path, file_size
            except Exception as e:
                logger.error(f"保存音频文件失败: {str(e)}")
        return None, 0
    

    def save_audio_to_wav(self, client_id: str) -> str|None:
        """
        不依赖 ffmpeg，将原始 16kHz/16-bit/单声道/小端序 PCM 数据封装成标准 WAV 文件
        """
        if client_id in self.audio_buffers and client_id in self.file_paths:
            try:
                file_path = self.file_paths[client_id]
                wav_file_path = file_path.replace('.raw', '.wav')
                print(f'filepath: {file_path}',flush=True)
                print(f'wav_file_path: {wav_file_path}',flush=True)
                pcm_data = self.audio_buffers[client_id]
                data_size = len(pcm_data)
                if data_size == 0:
                    logger.error("原始音频数据为空")
                    return None
                    
                # WAV 文件头参数
                channels = 1              # 单声道
                sample_rate = 16000       # 16 kHz
                bit_depth = 16            # 16 bit
                byte_rate = sample_rate * channels * (bit_depth // 8)
                block_align = channels * (bit_depth // 8)

                # 构造 WAV 文件头（44 字节）
                header = bytearray()
                header.extend(b'RIFF')                                    # ChunkID
                header.extend((36 + data_size).to_bytes(4, 'little'))     # ChunkSize
                header.extend(b'WAVE')                                    # Format
                header.extend(b'fmt ')                                    # Subchunk1ID
                header.extend((16).to_bytes(4, 'little'))                 # Subchunk1Size (PCM)
                header.extend((1).to_bytes(2, 'little'))                  # AudioFormat (PCM = 1)
                header.extend((channels).to_bytes(2, 'little'))         # NumChannels
                header.extend((sample_rate).to_bytes(4, 'little'))      # SampleRate
                header.extend((byte_rate).to_bytes(4, 'little'))        # ByteRate
                header.extend((block_align).to_bytes(2, 'little'))      # BlockAlign
                header.extend((bit_depth).to_bytes(2, 'little'))        # BitsPerSample
                header.extend(b'data')                                    # Subchunk2ID
                header.extend((data_size).to_bytes(4, 'little'))      # Subchunk2Size

                # 写入 WAV 文件
                with open(wav_file_path, 'wb') as wf:
                    wf.write(header)
                    wf.write(pcm_data)

                logger.info(f"音频文件已转换为 WAV 格式: {wav_file_path} (大小: {os.path.getsize(wav_file_path)} 字节)")
                return wav_file_path,os.path.getsize(wav_file_path)

            except Exception as e:
                logger.error(f"保存音频文件失败: {str(e)}")
                return None,0
    
    def get_active_connections_count(self):
        """
        获取当前活跃连接数
        """
        return len(self.active_connections)
    
    def get_storage_statistics(self):
        """
        获取存储统计信息
        """
        total_size = 0
        file_count = 0
        
        if os.path.exists(AUDIO_DIR):
            for filename in os.listdir(AUDIO_DIR):
                file_path = os.path.join(AUDIO_DIR, filename)
                if os.path.isfile(file_path):
                    try:
                        total_size += os.path.getsize(file_path)
                        file_count += 1
                    except Exception as e:
                        logger.error(f"获取文件大小失败 {filename}: {str(e)}")
        
        return {
            "total_storage_used": total_size,
            "file_count": file_count,
            "storage_directory": os.path.abspath(AUDIO_DIR)
        }
    
    def clean_old_files(self, max_age_hours=24):
        """
        清理指定时间之前的旧文件
        """
        if not os.path.exists(AUDIO_DIR):
            return 0
        
        now = time.time()
        max_age_seconds = max_age_hours * 3600
        deleted_count = 0
        
        for filename in os.listdir(AUDIO_DIR):
            file_path = os.path.join(AUDIO_DIR, filename)
            if os.path.isfile(file_path):
                try:
                    file_age = now - os.path.getmtime(file_path)
                    if file_age > max_age_seconds:
                        os.remove(file_path)
                        deleted_count += 1
                        logger.info(f"已删除旧文件: {filename}")
                except Exception as e:
                    logger.error(f"删除文件失败 {filename}: {str(e)}")
        
        return deleted_count


# 创建连接管理器实例
manager = ConnectionManager()

# WebSocket处理函数
async def handle_connection(websocket, path):
    # 从路径中提取client_id
    # 路径格式: /ws/audio/{client_id}
    try:
        parts = path.strip('/').split('/')
        if len(parts) >= 3 and parts[0] == 'ws' and parts[1] == 'audio':
            client_id = parts[2]
        else:
            # 如果路径格式不正确，生成一个新的client_id
            client_id = f"client_{uuid.uuid4().hex[:8]}"
        
        logger.info(f"客户端连接请求: {client_id}, 路径: {path}")
        
        # 添加连接
        file_path, filename = manager.add_connection(websocket, client_id)
        logger.info(f"客户端 {client_id} 已连接，音频文件将保存至: {file_path}")
        
        # 发送连接成功消息
        await websocket.send(json.dumps({
            "status": "connected",
            "message": "WebSocket连接已建立",
            "client_id": client_id,
            "filename": filename
        }))
        
        # 接收数据的累计大小
        total_bytes_received = 0
        
        # 处理接收到的消息
        while True:
            try:
                # 接收二进制数据
                data = await websocket.recv()
                
                # 检查数据类型
                if isinstance(data, bytes):
                    # 处理音频数据
                    manager.add_audio_data(client_id, data)
                    total_bytes_received += len(data)
                    
                    # 每接收一定量的数据发送状态更新
                    if total_bytes_received % 10240 < len(data):
                        await websocket.send(json.dumps({
                            "status": "receiving",
                            "bytes_received": len(data),
                            "total_bytes": total_bytes_received
                        }))
                    
                    # 模拟识别结果
                    if total_bytes_received % 50000 < len(data):
                        await websocket.send(json.dumps({
                            "status": "recognition_result",
                            "text": f"正在处理音频流...已接收 {total_bytes_received/1024:.2f} KB 数据"
                        }))
                
                elif isinstance(data, str):
                    # 处理文本消息（如控制命令）
                    try:
                        message = json.loads(data)
                        logger.info(f"收到文本消息: {message}")
                        
                        # 命令处理逻辑
                        if message.get("type") == "control":
                            command = message.get("command")
                            
                            if command == "ping":
                                await websocket.send(json.dumps({
                                    "status": "pong",
                                    "timestamp": datetime.now().isoformat()
                                }))
                            
                            elif command == "get_status":
                                # 获取服务器状态
                                stats = manager.get_storage_statistics()
                                await websocket.send(json.dumps({
                                    "status": "success",
                                    "type": "server_status",
                                    "data": {
                                        "timestamp": datetime.now().isoformat(),
                                        "active_connections": manager.get_active_connections_count(),
                                        "total_storage_used": stats["total_storage_used"],
                                        "audio_files_count": stats["file_count"],
                                        "storage_directory": stats["storage_directory"]
                                    }
                                }))
                            
                            elif command == "list_files":
                                # 获取音频文件列表
                                files = []
                                if os.path.exists(AUDIO_DIR):
                                    for filename in os.listdir(AUDIO_DIR):
                                        file_path = os.path.join(AUDIO_DIR, filename)
                                        if os.path.isfile(file_path):
                                            try:
                                                file_stats = os.stat(file_path)
                                                files.append({
                                                    "filename": filename,
                                                    "size": file_stats.st_size,
                                                    "modified_at": datetime.fromtimestamp(file_stats.st_mtime).isoformat()
                                                })
                                            except Exception as e:
                                                logger.error(f"获取文件信息失败 {filename}: {str(e)}")
                                
                                files.sort(key=lambda x: x['modified_at'], reverse=True)
                                await websocket.send(json.dumps({
                                    "status": "success",
                                    "type": "file_list",
                                    "data": {
                                        "files": files,
                                        "total": len(files)
                                    }
                                }))
                            
                            elif command == "clean_files":
                                # 清理旧文件
                                max_age = message.get("params", {}).get("max_age_hours", 24)
                                try:
                                    deleted_count = manager.clean_old_files(max_age)
                                    await websocket.send(json.dumps({
                                        "status": "success",
                                        "type": "clean_result",
                                        "data": {
                                            "deleted_count": deleted_count,
                                            "max_age_hours": max_age
                                        }
                                    }))
                                except Exception as e:
                                    logger.error(f"清理文件失败: {str(e)}")
                                    await websocket.send(json.dumps({
                                        "status": "error",
                                        "message": f"清理文件失败: {str(e)}"
                                    }))
                            
                            elif command == "get_connections":
                                # 获取连接信息
                                connections_info = []
                                for conn_id, conn in manager.active_connections.items():
                                    connections_info.append({
                                        "client_id": conn_id,
                                        "audio_buffer_size": len(manager.audio_buffers.get(conn_id, bytearray()))
                                    })
                                
                                await websocket.send(json.dumps({
                                    "status": "success",
                                    "type": "connections_list",
                                    "data": {
                                        "connections": connections_info,
                                        "total": len(connections_info)
                                    }
                                }))
                            
                            else:
                                # 未知命令
                                await websocket.send(json.dumps({
                                    "status": "error",
                                    "message": f"未知命令: {command}"
                                }))
                    
                        # 其他类型消息处理
                        elif message.get("type") == "config":
                            # 配置更新
                            await websocket.send(json.dumps({
                                "status": "success",
                                "message": "配置已接收",
                                "timestamp": datetime.now().isoformat()
                            }))
                    
                    except json.JSONDecodeError:
                        logger.error(f"无法解析文本消息: {data}")
                        await websocket.send(json.dumps({
                            "status": "error",
                            "message": "无效的JSON格式"
                        }))
                    except Exception as e:
                        logger.error(f"处理文本消息时出错: {str(e)}")
                        await websocket.send(json.dumps({
                            "status": "error",
                            "message": f"处理命令失败: {str(e)}"
                        }))
                
            except websockets.ConnectionClosed:
                logger.info(f"客户端 {client_id} 断开连接")
                
                break
            except Exception as e:
                logger.error(f"处理消息时出错: {str(e)}", exc_info=True)
                
    except Exception as e:
        logger.error(f"建立连接时出错: {str(e)}", exc_info=True)
    finally:
        # 断开连接时保存音频文件
        if 'client_id' in locals():
            # file_path,file_size = manager.save_audio(client_id)
            #将原始音频文件转换为wav格式
            wav_file_path = manager.save_audio_to_wav(client_id)
            logger.info(f"音频文件已转换为WAV格式: {wav_file_path}")
            
            manager.remove_connection(client_id)
            logger.info(f"客户端 {client_id} 会话结束")

# 简单的HTTP服务器（用于健康检查）
async def http_server_handler(reader, writer):
    try:
        # 读取请求
        request = await reader.read(1024)
        request_str = request.decode('utf-8')
        
        # 解析请求路径
        path = request_str.split('\r\n')[0].split(' ')[1]
        
        # 健康检查端点
        if path == '/health':
            response = json.dumps({
                "status": "ok",
                "service": "audio-stream-server",
                "timestamp": datetime.now().isoformat(),
                "active_connections": len(manager.active_connections)
            }).encode('utf-8')
            
            writer.write(b'HTTP/1.1 200 OK\r\n')
            writer.write(b'Content-Type: application/json\r\n')
            writer.write(b'Access-Control-Allow-Origin: *\r\n')
            writer.write(f'Content-Length: {len(response)}\r\n'.encode('utf-8'))
            writer.write(b'\r\n')
            writer.write(response)
            await writer.drain()
        
        # 状态信息端点
        elif path == '/status':
            try:
                # 计算总存储使用量
                total_storage = 0
                file_count = 0
                if os.path.exists(AUDIO_DIR):
                    for filename in os.listdir(AUDIO_DIR):
                        file_path = os.path.join(AUDIO_DIR, filename)
                        if os.path.isfile(file_path):
                            total_storage += os.path.getsize(file_path)
                            file_count += 1
                
                response = json.dumps({
                    "status": "ok",
                    "timestamp": datetime.now().isoformat(),
                    "active_connections": len(manager.active_connections),
                    "audio_files_count": file_count,
                    "total_storage_used": total_storage,
                    "storage_directory": os.path.abspath(AUDIO_DIR),
                    "server_version": "1.0.0"
                }).encode('utf-8')
                
                writer.write(b'HTTP/1.1 200 OK\r\n')
                writer.write(b'Content-Type: application/json\r\n')
                writer.write(b'Access-Control-Allow-Origin: *\r\n')
                writer.write(f'Content-Length: {len(response)}\r\n'.encode('utf-8'))
                writer.write(b'\r\n')
                writer.write(response)
                await writer.drain()
            except Exception as e:
                logger.error(f"处理/status请求时出错: {str(e)}")
                response = json.dumps({"status": "error", "message": "获取状态信息失败"}).encode('utf-8')
                writer.write(b'HTTP/1.1 500 Internal Server Error\r\n')
                writer.write(b'Content-Type: application/json\r\n')
                writer.write(b'Access-Control-Allow-Origin: *\r\n')
                writer.write(f'Content-Length: {len(response)}\r\n'.encode('utf-8'))
                writer.write(b'\r\n')
                writer.write(response)
                await writer.drain()
        
        # 音频文件列表端点
        elif path == '/audio-files':
            try:
                # 获取目录中的所有音频文件
                files = []
                if os.path.exists(AUDIO_DIR):
                    for filename in os.listdir(AUDIO_DIR):
                        file_path = os.path.join(AUDIO_DIR, filename)
                        if os.path.isfile(file_path):
                            file_stats = os.stat(file_path)
                            files.append({
                                "filename": filename,
                                "size": file_stats.st_size,
                                "created_at": datetime.fromtimestamp(file_stats.st_ctime).isoformat(),
                                "modified_at": datetime.fromtimestamp(file_stats.st_mtime).isoformat()
                            })
                
                # 按修改时间降序排序
                files.sort(key=lambda x: x['modified_at'], reverse=True)
                
                response = json.dumps({
                    "status": "ok",
                    "files": files,
                    "total": len(files)
                }).encode('utf-8')
                
                writer.write(b'HTTP/1.1 200 OK\r\n')
                writer.write(b'Content-Type: application/json\r\n')
                writer.write(b'Access-Control-Allow-Origin: *\r\n')
                writer.write(f'Content-Length: {len(response)}\r\n'.encode('utf-8'))
                writer.write(b'\r\n')
                writer.write(response)
                await writer.drain()
            except Exception as e:
                logger.error(f"处理/audio-files请求时出错: {str(e)}")
                response = json.dumps({"status": "error", "message": "获取文件列表失败"}).encode('utf-8')
                writer.write(b'HTTP/1.1 500 Internal Server Error\r\n')
                writer.write(b'Content-Type: application/json\r\n')
                writer.write(b'Access-Control-Allow-Origin: *\r\n')
                writer.write(f'Content-Length: {len(response)}\r\n'.encode('utf-8'))
                writer.write(b'\r\n')
                writer.write(response)
                await writer.drain()
        
        # 其他路径返回404
        else:
            response = b'Not Found'
            writer.write(b'HTTP/1.1 404 Not Found\r\n')
            writer.write(b'Content-Type: text/plain\r\n')
            writer.write(b'Access-Control-Allow-Origin: *\r\n')
            writer.write(f'Content-Length: {len(response)}\r\n'.encode('utf-8'))
            writer.write(b'\r\n')
            writer.write(response)
            await writer.drain()
            
    except Exception as e:
        logger.error(f"HTTP服务器错误: {str(e)}")
    finally:
        writer.close()
        await writer.wait_closed()

# 启动服务器
async def main():
    # 启动WebSocket服务器
    websocket_server = await websockets.serve(
        handle_connection,
        "0.0.0.0",
        8000,
        extra_headers=[
            ("Access-Control-Allow-Origin", "*"),
            ("Access-Control-Allow-Credentials", "true")
        ]
    )
    
    # 启动HTTP服务器（用于健康检查）
    http_server = await asyncio.start_server(
        http_server_handler,
        "0.0.0.0",
        8001
    )
    
    logger.info("WebSocket服务器已启动，监听端口 8000")
    logger.info("HTTP健康检查服务器已启动，监听端口 8001")
    logger.info(f"音频文件保存目录: {os.path.abspath(AUDIO_DIR)}")
    logger.info("服务器正在运行...")
    
    # 保持服务器运行
    async with websocket_server, http_server:
        await asyncio.gather(
            websocket_server.serve_forever(),
            http_server.serve_forever()
        )

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("服务器已停止")
        sys.exit(0)
    except Exception as e:
        logger.error(f"服务器启动失败: {str(e)}", exc_info=True)
        sys.exit(1)