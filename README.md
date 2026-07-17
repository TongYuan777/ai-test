# AI Vision Controller

一个基于 YOLO 视觉推理、屏幕捕获、手柄/鼠标输出的实时控制工具。

本项目在结构上参考了 [SunOner/yolov8_aimbot](https://github.com/SunOner/yolov8_aimbot) 的设计思想，将核心流程拆分为 **捕获 → 推理 → 解析 → 输出**，并通过配置驱动运行。

## 功能

- **屏幕捕获**：基于 `mss` 的后台线程捕获，支持区域与 FPS 限制
- **YOLO 推理**：Ultralytics YOLO，配置化模型参数
- **目标解析**：类别过滤、优先级、最近目标选择
- **鼠标输出**：跨平台输入后端（Windows win32 / pynput），支持 DPI/FOV/灵敏度映射
- **手柄输出**：抽象游戏手柄后端（vgamepad / pyvjoy）
- **实时 UI**：基于 PySide6 的预览窗口、状态、FPS 显示
- **热键控制**：运行中切换启停、重载配置、退出
- **配置热重载**：修改 `configs/config.yaml` 后按热键即可生效

## 项目结构

```
ai-vision-controller/
├── configs/
│   └── config.yaml              # 运行配置
├── src/ai_vision_controller/
│   ├── app.py                   # PySide6 应用入口
│   ├── main.py                  # CLI 入口
│   ├── config.py                # 配置管理 + 热重载
│   ├── pipeline.py              # 捕获→推理→解析→输出 主循环
│   ├── capture/                 # 屏幕捕获模块
│   ├── inference/               # YOLO 推理模块
│   ├── targeting/               # 目标解析与决策
│   ├── output/                  # 鼠标/手柄输出
│   ├── platform.py              # 跨平台输入后端抽象
│   └── ui/                      # PySide6 界面
├── tests/
├── requirements.txt
└── pyproject.toml
```

## 快速开始

```bash
# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 运行
python -m ai_vision_controller
```

## 配置

编辑 `configs/config.yaml`：

```yaml
capture:
  fps: 60
  region: [100, 100, 640, 480]  # left, top, width, height

model:
  path: models/yolov8n.pt
  device: cpu

mouse:
  enabled: true
  dpi: 800
  sensitivity: 1.0
  fov_width: 90
  fov_height: 90
```

## 开发

```bash
# 运行测试
pytest

# 代码格式化与检查
ruff format src tests
ruff check src tests --fix
```

## 致谢

架构设计参考了 [SunOner/yolov8_aimbot](https://github.com/SunOner/yolov8_aimbot)。
