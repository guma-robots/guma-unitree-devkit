> **双核心旗舰系统架构仓**：欢迎访问我们的两大顶会论文级核心系统仓 —— [**`guma-robots-studio`**](https://github.com/guma-robots/guma-robots-studio)（去遥控自主空间探索 × 具身大脑 32 项全人机交互能力总线）与 [**`guma-motion-studio`**](https://github.com/guma-robots/guma-motion-studio)（7 场景多机全身编排 · `~19 ms` 神经接缝拼接 · 50 Hz 物理防抖修复）。

<div align="center">
  <h1>GUMA Unitree Toolkit · 宇树全栈开源工具箱</h1>
  <p><strong>面向宇树 G1 / G1+ / H2-X / R1 / Go2 / As2-W / B2-Ex 整机的一站式可运行开源工程栈（全组织 10/10 仓库 100% 真可用 · 合计 433 项实测单测全绿 · 纯 Python 3.10+ 标准库）：浏览器 9 层语义地图编辑器 + Nav2 导出、Quest 3 WebXR + 7-DoF 逆解遥操作、本地 HTTP/SSE/WebSocket 控制桥、CycloneDDS 体检与 ROS 2 Docker、50 Hz 搬箱与 20 Hz 巡检数字孪生及具身技能安全沙箱。</strong></p>
  <p>
    <a href="README.md">🌎 English</a> |
    <span>🇨🇳 <strong>简体中文</strong></span>
  </p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-2563EB?style=flat-square" alt="Apache-2.0 协议"></a>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
    <img src="https://img.shields.io/badge/Unitree-G1%20%7C%20H2--X%20%7C%20R1%20%7C%20Go2%20%7C%20As2--W%20%7C%20B2--Ex-0F172A?style=flat-square" alt="宇树全系整机">
    <img src="https://img.shields.io/badge/Repos-10%2F10_%E7%9C%9F%E5%8F%AF%E7%94%A8-16A34A?style=flat-square" alt="10/10 真可用">
    <img src="https://img.shields.io/badge/Tests-433_%E9%80%9A%E8%BF%87-16A34A?style=flat-square" alt="433 项单测通过">
    <a href="https://www.lllrobots.com/opensource-hub.html"><img src="https://img.shields.io/badge/%E6%96%87%E6%A1%A3-%E5%BC%80%E6%BA%90%E4%B8%AD%E5%BF%83-7C3AED?style=flat-square" alt="开源中心"></a>
  </p>
</div>

> **⚡ 1 行命令 30 秒跑通（零第三方依赖）**：`pip install --no-deps git+https://github.com/guma-robots/guma-unitree-devkit.git@v1.4.0 && guma catalog`  
> **⭐ 如果本工具帮您省下环境排障时间，欢迎点击右上角 Star 收藏追踪 2026 更新！** · **💬 [ROS 2 / 硬件选型问答](https://github.com/guma-robots/guma-unitree-devkit/discussions)** · **📦 [整机/集群报价与出口咨询](https://www.lllrobots.com/contact.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)** · **🔍 [48 项二手验机指南](https://robotandpet.com/guides/48-point-video-inspection.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)**

## 🎬 多场景真机与物理仿真演示

> 点击下方任意预览动图，即可观看完整 **1080P 高清 MP4** 真机与闭环仿真片段。

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_battle_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_battle.gif" width="100%" alt="宇树 G1 双机动态格斗与平衡"></a><br>
      <strong>双机 G1 全身动态格斗与平衡恢复</strong><br><sub>高动态对抗冲击下的实时平衡恢复与上肢防护（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_motion_studio_retarget_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_motion_studio_retarget.gif" width="100%" alt="宇树 G1 运动学重定向"></a><br>
      <strong>BVH → G1 / H2-X 运动学重定向（<code>v2.0.1</code>）</strong><br><sub>零依赖 <code>.bvh</code> 重定向、原生 <code>.npz</code> 导出与浏览器 3D 骨架/<code>0.90x</code> 限位热力图（点击看 1080P 原片）</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_box_carrying_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_box_carrying.gif" width="100%" alt="宇树 G1 自主搬箱仿真台"></a><br>
      <strong>宇树 G1 自主搬箱仿真台（<code>v2.0.0</code>）</strong><br><sub>50 Hz ZMP 与力矩/防滑物理仿真、Canvas 工作台、蒙特卡洛压测与 MuJoCo MJCF 导出（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/studio-demo/"><img src="https://cdn.lllrobots.com/assets/gifs/studio_ops/op_ms_02_prompt_motion_physics.webp" width="100%" alt="50 Hz 全身运动控制与 UDP 环回看门狗演示"></a><br>
      <strong>50 Hz 运动控制与 UDP 环回看门狗（<code>v1.4.0</code>）</strong><br><sub>3D Studio 沙箱实时遥测、7-DoF 逆解安全限位与本机急停看门狗（点击打开 <a href="https://www.lllrobots.com/studio-demo/">3D Studio 沙箱</a>）</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_semantic_map_studio_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_semantic_map_studio.gif" width="100%" alt="9 层 3D 语义 SLAM 导航地图"></a><br>
      <strong>9 层 3D 语义 SLAM 导航地图（<code>v2.0.0</code>）</strong><br><sub>航点规划、电子围栏、Nav2 <code>KeepoutFilter</code> 与跨楼层 A* 寻路（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_as2w_oilfield_mission_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_as2w_oilfield_mission.gif" width="100%" alt="宇树 As2-W 油田巡检数字孪生"></a><br>
      <strong>宇树 As2-W 油田巡检数字孪生（<code>v2.0.0</code>）</strong><br><sub>20 Hz 巡检仿真器、浏览器 2D 控制台、红外/气体告警暂停与 Nav2 <code>FollowWaypoints</code> 导出（点击看 1080P 原片）</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_sim2real_robustness_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_sim2real_robustness.gif" width="100%" alt="宇树 G1 抗推搡恢复与 CycloneDDS 体检"></a><br>
      <strong>宇树 G1 抗推搡恢复与 CycloneDDS 体检（<code>v2.0.0</code>）</strong><br><sub><code>cyclonedds-doctor</code> 网卡/UDP/Docker 诊断 + Isaac Lab / MuJoCo / SDK2 对齐（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_stage_choreo_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_stage_choreo.gif" width="100%" alt="多台宇树 G1 队形协同执行"></a><br>
      <strong>多机 G1 队形协同执行</strong><br><sub>多台 G1 轨迹同步执行（完整系统规范见 <a href="https://github.com/guma-robots/guma-motion-studio"><code>guma-motion-studio</code></a>）</sub>
    </td>
  </tr>
</table>

## ⚡ 30 秒极速上手

纯 Python `3.10+` 标准库实现，无需额外第三方运行时依赖：

```bash
pip install --no-deps git+https://github.com/guma-robots/guma-unitree-devkit.git@v1.4.0
guma catalog                                             # 查看全部 10 个开源模块与宇树支持机型
guma teleop --loopback --strict                          # 运行本机 127.0.0.1 合成 UDP 环回遥操作与急停看门狗演示

# 克隆 v1.4.0 发行版后可直接运行 examples/ 内置示例文件
git clone --branch v1.4.0 --depth 1 https://github.com/guma-robots/guma-unitree-devkit.git && cd guma-unitree-devkit
guma map examples/sample_semantic_map.json --route       # 规划绕开 L7 电子围栏的 2D 质点 A* 无碰撞路径
guma sim2real examples/sample_sim2real_bundle.json       # 一键核对 Isaac Lab / MuJoCo / SDK2 参数
```

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/quickstart_terminal_preview.png" width="92%" alt="GUMA CLI 终端实录"></p>

## 🧪 实验室开箱即用实战区（`recipes/`）

面向宇树真机实验室的一键环境与安全模板（核心 `guma` CLI 保持零外部依赖，实战脚本清晰标注可选 `Docker` / `mujoco` / `unitree_sdk2py` 依赖）：

- [**`recipes/docker-unitree-ros2-cyclonedds/`**](recipes/docker-unitree-ros2-cyclonedds/README.md)：**ROS 2 Humble（`rmw_cyclonedds_cpp` + `cyclonedds` `0.10.x`）** 一键 Docker 开发环境与网卡 XML 模板（一行拉起 G1 / Go2 / As2-W / B2 环境）
- [**`recipes/mujoco_g1_quickrun/`**](recipes/mujoco_g1_quickrun/README.md)：**宇树 G1 29-DOF** `unitree_mujoco` PD 阻尼与 `0.90x` 力矩护栏模板（支持纯标准库 `--dry-run` 与真 MuJoCo 场景）
- [**`recipes/sdk2_g1_state_monitor/`**](recipes/sdk2_g1_state_monitor/README.md)：基于官方 **`unitree_sdk2_python`** 的 G1 / Go2 只读状态监控与心跳/温控看门狗模板（支持 `--simulate` 离线演练）

## 🏗️ 全栈架构与支持机型

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/arch_guma_unitree_stack.png" width="100%" alt="GUMA 宇树全栈架构图"></p>
<p align="center"><img src="https://www.lllrobots.com/assets/github-media/hardware_support_matrix.png" width="100%" alt="宇树全系整机支持矩阵"></p>

## 🧩 生态核心模块（10/10 仓库 100% 真可用 · 合计 433 项单测全绿）

### 核心支柱仓（`v2.0.0` 真可运行工具）

| 支柱仓库 | CLI 命令映射 | 能力边界（配套仓 vs 本仓内置 `guma` CLI） |
| --- | --- | --- |
| [**`unitree-layered-semantic-map`**](https://github.com/guma-robots/unitree-layered-semantic-map)（`v2.0.0` · `Apache-2.0`） | `unitree-semantic-map`（配套）/ `guma map`（内置） | 配套仓：本地浏览器 9 层语义地图编辑器（`edit`）、ROS 2 `.pgm/.yaml` 与 ASCII `.pcd` 导入、Nav2 `KeepoutFilter` + `FollowWaypoints` 导出与跨楼层 A* 路由；内置 `guma map`：单平面 `L1–L9` 校验与 2D 质点 A* 寻路 |
| [**`guma-motion-studio`**](https://github.com/guma-robots/guma-motion-studio)（`v1.1.0` · `Apache-2.0`） | `guma-motion-studio`（配套）/ `guma teleop`（内置） | 配套核心系统仓：50 Hz 全身运动编排、神经接缝连续性审计（`audit_seam_continuity.py`）、交互式 3D 沙箱（`studio-demo/`）与限位保护；内置 `guma teleop`：快照校验与合成 UDP 环回演示 |
| [**`unitree-app-bridge-sdk`**](https://github.com/guma-robots/unitree-app-bridge-sdk)（`v2.0.0` · `Apache-2.0`） | `unitree-bridge`（配套）· 本机诊断由 `guma doctor` 提供 | 配套仓：本地 HTTP + SSE + RFC 6455 WebSocket 控制桥（`127.0.0.1:8899`），内置 HTML5 实时遥测/WASD/急停驾驶舱、50 Hz `--backend sim` 仿真与官方 `unitree_sdk2_python` `--backend sdk2`（G1/Go2/B2）；本仓 `guma doctor` 提供本机 ROS 2 / CycloneDDS XML 诊断 |
| [**`unitree-quadruped-inspection-mission`**](https://github.com/guma-robots/unitree-quadruped-inspection-mission)（`v2.1.0` · `Apache-2.0`） | `inspection-mission` / `unitree-inspection-mission`（配套）/ `guma mission`（内置） | 配套仓：20 Hz 工业巡检仿真器（油田 B2-Ex / 变电站 As2-W）、工业 YAML 任务模板（`oilfield_valve_station_b2ex.yaml`、`power_grid_substation_500kv.yaml`）、浏览器 2D 数字孪生控制台（`serve`）与 ROS 2 Nav2 导出；内置 `guma mission`：航点闭环与 2D 围栏离线校验 |

### 配套功能模块（全部升级 `v2.0.x` 真可运行工具）

| 模块仓库 | CLI 命令映射 | 能力边界 |
| --- | --- | --- |
| [**`unitree-box-carrying-bench`**](https://github.com/guma-robots/unitree-box-carrying-bench)（`v2.0.0` · `Apache-2.0`） | `box-carry-bench`（配套）/ `guma bench`（内置） | 配套仓：50 Hz 耦合 ZMP + 双臂力矩（`0.90x`）+ 摩擦锥防滑物理仿真器（`simulate`）、本地 HTML5 Canvas 工作台（`serve`，一键 `Push 160 N` 与无条件急停）、蒙特卡洛域随机化压测（`benchmark`）与 MuJoCo 3.x MJCF 场景导出（`export-mjcf`）；内置 `guma bench`：回放轨迹与 G1 / H2-X 载荷可达性离线评估 |
| [**`humanoid-motion-retarget-cluster`**](https://github.com/guma-robots/humanoid-motion-retarget-cluster)（`v2.0.1` · `Apache-2.0`） | `motion-cluster-cli`（配套）/ `guma retarget`（内置） | 配套仓：零依赖 `.bvh` → 宇树 G1 29-DoF / H2-X 31-DoF 重定向 CLI、原生 `.npz`（兼容 `unitree_rl_mjlab`/MuJoCo）与浏览器 3D 骨架/`0.90x` 限位热力图；内置 `guma retarget`：描述子级 `0.90x` 运动学限位离线质检 |
| [**`unitree-embodied-brain-v1`**](https://github.com/guma-robots/unitree-embodied-brain-v1)（`v2.0.0` · `AGPL-3.0`） | `embodied-brain` / `unitree-brain-v1`（配套）/ `guma brain-v1`（内置） | 配套仓：零密钥确定性技能 DAG 规划器 + 可选 Ollama / OpenAI-compat 后端、分机型硬安全闸门（`G1 / Go2 / B2 / As2-W / H2-X`，含 H2-X 禁空翻/跳舞、2D 围栏、低电量回充）与本地浏览器审计控制台（`serve`）；内置 `guma brain-v1`：只读与急停护栏下的执行计划离线审计 |
| [**`unitree-sim2real-preflight-bench`**](https://github.com/guma-robots/unitree-sim2real-preflight-bench)（`v2.1.0` · `Apache-2.0`） | `cyclonedds-doctor` / `unitree-sim2real`（配套）/ `guma sim2real`（内置） | 配套仓：本机物理网卡/MTU/内核缓冲/XML 体检（`diagnose`）、UDP 探针（`udp-probe`）、CycloneDDS 0.10.x XML 与 ROS 2 Docker 栈生成（`init-docker`）及 G1 / H2-X / R1 / R1-7a / Go2 / B2 Sim2Real 预检（`check-presets`）；内置 `guma sim2real`：关节双射、`0.90x` PD/力矩、降频与四元数离线核对 |
| [**`dexhand-can-protocol-tools`**](https://github.com/guma-robots/dexhand-can-protocol-tools)（`v2.0.0` · `MIT`） | `dexhand-can`（配套）/ `guma can`（内置） | 配套仓：Linux SocketCAN（`can0`/`vcan0`）+ 50 Hz 环回 CAN 2.0 编解码、浏览器 6 路手指滑块与抓握预设测试台（`dexhand-can serve`，含急停）及 `candump` 过流/丢帧/CRC-8 诊断；内置 `guma can`：离线 SocketCAN 日志诊断 |

## ⚠️ 硬件安全提示

- 本工具箱所有命令均在本地安全运行，不直接驱动物理电机。
- 上真机前请务必核对宇树官方 SKU 手册、确认选购支持 SDK2 二次开发的 EDU 版本（`AIR/PRO` 版本不支持二次开发）、完成 `unitree_mujoco` 仿真演练并配备硬件急停开关与人形龙门吊架；多机舞台编舞仅面向安全限位下的 **Unitree G1**，**Unitree H2 / H2-X** 定位为全尺寸双足科研与静态展陈。

## 开源协议与维护方

本项目基于 [Apache-2.0 协议](LICENSE) 开源（详见 [NOTICE](NOTICE) 与 [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md)），由 [上海鼓马机器人有限公司（GUMA Robots）](https://www.lllrobots.com/opensource-hub.html) 工程团队维护。

---

## 配套开源生态与免登录在线工作台

- **免登录在线交互工作台**：[Robots Studio](https://www.lllrobots.com/studio-demo/) · [Motion Studio](https://www.lllrobots.com/motion-demo/) · [DAQ Center](https://www.lllrobots.com/daq-demo/)
- **2026 选型问答中心与开源工具**：[`lllrobots.com/guides/`](https://www.lllrobots.com/guides/?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)（8 大赛道全指南） · [`humanoid-daq-audit`](https://github.com/guma-robots/humanoid-daq-audit)（`v1.0.0` 具身数采质检） · [`unitree-used-inspection-cli`](https://github.com/guma-robots/unitree-used-inspection-cli)（`v1.0.0` 48 项二手验机） · [`awesome-unitree-robotics`](https://github.com/guma-robots/awesome-unitree-robotics)（`v1.1.0` 全栈索引）
- **Hugging Face 开源基准数据集**：[`zbr/unitree-sim2real-preflight-bench`](https://huggingface.co/datasets/zbr/unitree-sim2real-preflight-bench) · [`zbr/unitree-2026-tco-roi-benchmark`](https://huggingface.co/datasets/zbr/unitree-2026-tco-roi-benchmark) · [`zbr/humanoid-stage-choreography-bench`](https://huggingface.co/datasets/zbr/humanoid-stage-choreography-bench) · [`zbr/used-embodied-robot-valuation-48pt-bench`](https://huggingface.co/datasets/zbr/used-embodied-robot-valuation-48pt-bench)
- **整机采购与维保生态**：[鼓马机器人商务报价 (`EXW/FOB/DDP`)](https://www.lllrobots.com/contact.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) · [GoomRobot](https://goomrobot.com/?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit) · [机复宝 JiFuBao (`48 项验机`)](https://robotandpet.com/guides/48-point-video-inspection.html?utm_source=github&utm_medium=readme&utm_campaign=guma-unitree-devkit)
