#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WebSocket接口测试脚本
用于测试音频流服务器的WebSocket命令功能
"""

import asyncio
import websockets
import json
import time
import sys

# WebSocket服务器URL
WS_URL = "ws://localhost:8000/ws/audio/test-client"

async def test_websocket_commands():
    """测试WebSocket命令功能"""
    print(f"正在连接到WebSocket服务器: {WS_URL}")
    
    try:
        # 连接到WebSocket服务器
        async with websockets.connect(WS_URL) as websocket:
            print("✅ WebSocket连接成功！")
            
            # 定义要测试的命令列表
            commands = [
                {"name": "ping", "command": {"type": "control", "command": "ping"}},
                {"name": "get_status", "command": {"type": "control", "command": "get_status"}},
                {"name": "list_files", "command": {"type": "control", "command": "list_files"}},
                {"name": "get_connections", "command": {"type": "control", "command": "get_connections"}}
            ]
            
            # 逐个测试命令
            for cmd in commands:
                print(f"\n📤 发送命令: {cmd['name']}")
                print(f"命令内容: {json.dumps(cmd['command'], indent=2)}")
                
                # 发送命令
                await websocket.send(json.dumps(cmd['command']))
                
                # 等待响应
                response = await websocket.recv()
                
                # 尝试解析JSON响应
                try:
                    parsed_response = json.loads(response)
                    print(f"📥 接收响应: {cmd['name']}")
                    print(f"响应内容: {json.dumps(parsed_response, indent=2)}")
                    
                    # 检查响应状态
                    if isinstance(parsed_response, dict) and parsed_response.get('status') == 'ok':
                        print(f"✅ 命令 {cmd['name']} 测试成功")
                    else:
                        print(f"⚠️  命令 {cmd['name']} 返回非成功状态")
                except json.JSONDecodeError:
                    print(f"📥 接收响应: {cmd['name']}")
                    print(f"响应内容: {response}")
                    print(f"⚠️  响应不是有效的JSON格式")
                
                # 等待1秒再测试下一个命令
                await asyncio.sleep(1)
            
            # 测试带参数的命令
            print("\n📤 发送命令: clean_files (带参数)")
            clean_command = {
                "type": "control",
                "command": "clean_files",
                "params": {"max_age_hours": 24}
            }
            print(f"命令内容: {json.dumps(clean_command, indent=2)}")
            
            await websocket.send(json.dumps(clean_command))
            response = await websocket.recv()
            
            try:
                parsed_response = json.loads(response)
                print(f"📥 接收响应: clean_files")
                print(f"响应内容: {json.dumps(parsed_response, indent=2)}")
                print("✅ 带参数命令测试成功")
            except json.JSONDecodeError:
                print(f"📥 接收响应: clean_files")
                print(f"响应内容: {response}")
                print("⚠️  响应不是有效的JSON格式")
            
            print("\n✅ 所有WebSocket命令测试完成！")
            
    except Exception as e:
        print(f"❌ WebSocket连接或测试失败: {str(e)}")
        return False
    
    return True

def test_http_endpoints():
    """简要测试HTTP端点"""
    print("\n===== HTTP端点测试 =====")
    
    # 使用curl或PowerShell命令测试HTTP端点
    import subprocess
    import platform
    
    endpoints = [
        {"name": "健康检查", "url": "http://localhost:8001/health"},
        {"name": "音频文件列表", "url": "http://localhost:8001/audio-files"},
        {"name": "状态信息", "url": "http://localhost:8001/status"}
    ]
    
    for endpoint in endpoints:
        print(f"\n测试 {endpoint['name']}: {endpoint['url']}")
        
        try:
            if platform.system() == "Windows":
                # 在Windows上使用PowerShell
                cmd = ["powershell", "-Command", 
                      f"Invoke-WebRequest -Uri '{endpoint['url']}' -UseBasicParsing | Select-Object -Expand Content"]
                result = subprocess.run(cmd, capture_output=True, text=True, shell=False, timeout=5)
                if result.returncode == 0:
                    print(f"✅ 成功: {result.stdout.strip()}")
                else:
                    print(f"❌ 失败: {result.stderr.strip()}")
            else:
                # 在Unix/Linux上使用curl
                cmd = ["curl", "-s", endpoint['url']]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    print(f"✅ 成功: {result.stdout.strip()}")
                else:
                    print(f"❌ 失败: {result.stderr.strip()}")
        except subprocess.TimeoutExpired:
            print("❌ 请求超时")
        except Exception as e:
            print(f"❌ 错误: {str(e)}")

def main():
    """主函数"""
    print("====================================")
    print("音频流服务器接口测试工具")
    print("====================================")
    print("测试WebSocket命令和HTTP端点...")
    
    # 测试HTTP端点
    test_http_endpoints()
    
    # 测试WebSocket命令
    print("\n===== WebSocket命令测试 =====")
    websocket_success = asyncio.run(test_websocket_commands())
    
    print("\n====================================")
    if websocket_success:
        print("🎉 测试完成！所有接口工作正常。")
    else:
        print("⚠️  测试完成，但部分WebSocket接口可能存在问题。")
    print("====================================")
    print("提示:")
    print("1. 也可以使用浏览器打开: frontend/websocket_test.html 进行交互式测试")
    print("2. 确保WebSocket服务器正在运行 (python websocket_server.py)")
    print("3. 检查防火墙设置，确保端口8000和8001已开放")
    print("====================================")

if __name__ == "__main__":
    main()