// 获取DOM元素
const startBtn = document.getElementById('startBtn');
const stopBtn = document.getElementById('stopBtn');
const statusText = document.getElementById('statusText');
const result = document.getElementById('result');

// 全局变量
let audioStream = null;
let websocket = null;
let audioContext = null;
let sourceNode = null;
let processorNode = null;
let clientId = null;

// 更新状态显示
function updateStatus(text) {
    statusText.textContent = text;
    console.log('状态更新:', text);
}

// 更新识别结果显示
function updateResult(text) {
    result.value = text;
}

// 初始化WebSocket连接
function initWebSocket() {
    // 生成客户端ID
    clientId = Date.now().toString() + '_' + Math.random().toString(36).substr(2, 9);
    
    try {
        // 连接到后端WebSocket服务
        websocket = new WebSocket(`ws://localhost:8000/ws/audio/${clientId}`);
        
        websocket.onopen = () => {
            updateStatus('已连接到服务器');
            console.log('WebSocket连接已建立');
        };
        
        websocket.onmessage = (event) => {
            try {
                // 接收后端返回的消息
                const data = JSON.parse(event.data);
                console.log('收到服务器消息:', data);
                
                // 根据消息类型处理
                if (data.status === 'receiving') {
                    // 更新接收状态
                    updateStatus(`正在传输音频... (已接收: ${formatBytes(data.total_bytes)})`);
                } else if (data.status === 'recognition_result') {
                    // 更新识别结果
                    updateResult(data.text || '');
                } else if (data.status === 'connected') {
                    updateStatus(`已连接，客户端ID: ${data.client_id}`);
                }
            } catch (e) {
                console.error('解析服务器消息失败:', e);
                updateStatus('接收消息格式错误');
            }
        };
        
        websocket.onerror = (error) => {
            console.error('WebSocket错误:', error);
            updateStatus('连接错误，请检查网络和服务器');
        };
        
        websocket.onclose = () => {
            console.log('WebSocket连接已关闭');
            if (websocket && !websocket._manuallyClosed) {
                updateStatus('连接已断开');
            }
        };
    } catch (error) {
        console.error('WebSocket初始化失败:', error);
        updateStatus('WebSocket初始化失败');
        throw error;
    }
}

// 格式化字节数显示
function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// 将Float32Array转换为Int16Array
function convertFloat32ToInt16(float32Array) {
    const int16Array = new Int16Array(float32Array.length);
    for (let i = 0; i < float32Array.length; i++) {
        // 将[-1, 1]范围的Float32值转换为[-32768, 32767]范围的Int16值
        const clamped = Math.max(-1, Math.min(1, float32Array[i]));
        int16Array[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7FFF;
    }
    return int16Array;
}

// 获取麦克风权限并开始录音
async function startRecording() {
    try {
        // 禁用开始按钮，启用停止按钮
        startBtn.disabled = true;
        stopBtn.disabled = false;
        updateStatus('请求麦克风权限...');
        
        // 初始化WebSocket连接
        initWebSocket();
        
        // 获取麦克风音频流
        audioStream = await navigator.mediaDevices.getUserMedia({
            audio: {
                echoCancellation: true,
                noiseSuppression: true,
                sampleRate: 16000
            }
        });
        
        updateStatus('正在初始化音频处理...');
        
        // 创建音频上下文
        audioContext = new (window.AudioContext || window.webkitAudioContext)({
            sampleRate: 16000
        });
        
        // 创建音频源节点
        sourceNode = audioContext.createMediaStreamSource(audioStream);
        
        // 创建脚本处理器节点
        processorNode = audioContext.createScriptProcessor(1024, 1, 1);
        
        // 处理音频数据并发送
        processorNode.onaudioprocess = (event) => {
            if (websocket && websocket.readyState === WebSocket.OPEN) {
                try {
                    // 获取PCM音频数据
                    const pcmData = event.inputBuffer.getChannelData(0);
                    
                    // 将Float32Array转换为Int16Array
                    const int16Data = convertFloat32ToInt16(pcmData);
                    
                    // 发送音频数据
                    websocket.send(int16Data.buffer);
                } catch (e) {
                    console.error('发送音频数据失败:', e);
                    updateStatus('音频发送失败');
                }
            }
        };
        
        // 连接音频节点
        sourceNode.connect(processorNode);
        processorNode.connect(audioContext.destination);
        
        updateStatus('开始录音并传输音频...');
        updateResult('');
        
    } catch (err) {
        console.error('获取麦克风权限失败:', err);
        updateStatus('无法访问麦克风，请确保已授权');
        // 恢复按钮状态
        startBtn.disabled = false;
        stopBtn.disabled = true;
        // 清理WebSocket
        if (websocket) {
            websocket._manuallyClosed = true;
            websocket.close();
        }
    }
}

// 停止录音
function stopRecording() {
    updateStatus('停止录音...');
    
    // 停止音频流
    if (audioStream) {
        audioStream.getTracks().forEach(track => track.stop());
        audioStream = null;
    }
    
    // 断开音频节点连接
    if (sourceNode && processorNode) {
        sourceNode.disconnect(processorNode);
        processorNode.disconnect(audioContext.destination);
        sourceNode = null;
        processorNode = null;
    }
    
    // 关闭音频上下文
    if (audioContext) {
        audioContext.close();
        audioContext = null;
    }
    
    // 关闭WebSocket连接
    if (websocket) {
        websocket._manuallyClosed = true;
        websocket.close();
        websocket = null;
    }
    
    // 恢复按钮状态
    startBtn.disabled = false;
    stopBtn.disabled = true;
    
    updateStatus('录音已停止');
}

// 事件监听
startBtn.addEventListener('click', startRecording);
stopBtn.addEventListener('click', stopRecording);

// 页面关闭时清理资源
window.addEventListener('beforeunload', () => {
    if (websocket) {
        websocket._manuallyClosed = true;
        websocket.close();
    }
    stopRecording();
});

// 检查浏览器兼容性
function checkBrowserSupport() {
    const isSupported = navigator.mediaDevices && 
                       window.AudioContext && 
                       window.WebSocket;
    
    if (!isSupported) {
        updateStatus('浏览器不支持所需功能');
        startBtn.disabled = true;
        alert('您的浏览器不支持语音录制和WebSocket功能，请使用现代浏览器如Chrome、Firefox或Edge。');
    }
}

// 页面加载时检查兼容性
checkBrowserSupport();