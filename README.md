# GestureDesk

用普通摄像头控制 Windows 鼠标。GestureDesk 会识别选定用户，将手部关键点与人体手腕匹配，再把控制手的动作映射到主屏。支持中文控制面板、防抖、短时遮挡续追和捏合拖拽。

## 快速开始

开发环境为 Windows x64、Python 3.11、普通 RGB 摄像头和支持 OpenVINO 的 Intel GPU 或 NPU。混合模式需要两种设备及驱动。暂不提供纯 CPU 模式。

在项目根目录打开 PowerShell。模型下载需要联网，运行时推理在本机完成。

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe fetch_models.py
.\users.cmd
~~~

应用默认最小化到任务栏。打开窗口，点击「登记」，单独面对镜头完成采样。选中主控用户和惯用手，自然指向屏幕中央，按 F6 校准，在窗口内按 F8 开启控制。后续启动时会恢复上次选择，确认身份和手部后自动控制。按 Esc 暂停。要切换摄像头可运行 users.cmd 1。run.cmd 只显示双手骨架。

| 操作 | 手势 |
| --- | --- |
| 移动 | 移动控制手或改变指向 |
| 左键 | 拇指和食指捏合一次后松开 |
| 右键 | 连续捏合两次，第一次松开后有 380 ms 判定窗口 |
| 拖拽 | 持续捏合 0.4 秒，移动后松开 |

射线指向使用肩、腕、掌部的二维位置估计方向。绝对位置把操作框映射到主屏。手柄速度模式按偏转量控制移动速度，回到内圈停止。手抖时可以增大防抖，感觉跟手太慢时减小跟随延迟。

## 设备和数据

- GPU+NPU 模式让 GPU 处理手部检测和手部关键点，NPU 处理人体姿态、人脸检测与识别。较高的画幅会保留 OpenCV 人脸检测以避免过度缩小。单设备模式下人脸处理使用 OpenCV。
- 主控用户短暂遮脸时，最多沿用已确认的手部轨迹 5 秒。多人交叉、遮挡或光照变化可能导致误判。身份匹配用于控制权分配，不具备活体认证能力。
- 用户名和人脸特征通过 Windows DPAPI 加密后保存在 profiles.dat，上次选择保存在 controller.dat。应用不保存登记照片。可从界面删除用户。运行目录需可写。
- 本仓库不分发模型或测试照片。下载脚本校验 SHA-256。权重来自 [OpenMMLab RTMPose](https://github.com/open-mmlab/mmpose/tree/main/projects/rtmpose) 与 [OpenCV Zoo](https://github.com/opencv/opencv_zoo)，测试照片来自 MediaPipe。使用和再分发时请分别查看上游许可。

## 测试与打包

~~~powershell
.\.venv\Scripts\python.exe -m unittest check_motion check_pointer check_continuity
.\.venv\Scripts\python.exe fetch_models.py --sample
.\.venv\Scripts\python.exe check_identity.py
.\.venv\Scripts\python.exe benchmark_hybrid.py
~~~

身份测试使用样图和模拟鼠标。基准程序用重复静态帧比较推理速度，不包含摄像头和预览开销。

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r build-requirements.txt
.\package.ps1
~~~

输出在 release/GestureDesk。保留 GestureDesk.exe 及旁边的 GestureDesk.runtime 目录。重新打包前请将使用中的程序和本地数据移出构建输出目录。
