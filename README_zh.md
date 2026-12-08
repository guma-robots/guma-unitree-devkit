<div align="center">
  <img src="https://www.lllrobots.com/assets/github-media/hero_banner_guma_unitree.png" alt="GUMA Unitree Toolkit 宇树全栈开源工具箱" width="100%">
  <h1>GUMA Unitree Toolkit · 宇树全栈开源工具箱</h1>
  <p><strong>面向宇树 G1 / G1+ / H2-X / R1 / Go2 / As2-W / B2-Ex 整机的一站式开源工程栈：覆盖 Meta Quest 3 全身遥操作、9 层 3D 语义建图、动作重定向、Sim2Real 对齐与工业四足巡检。</strong></p>
  <p>
    <a href="README.md">🌎 English</a> |
    <span>🇨🇳 <strong>简体中文</strong></span>
  </p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-2563EB?style=flat-square" alt="Apache-2.0 协议"></a>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+"></a>
    <img src="https://img.shields.io/badge/Unitree-G1%20%7C%20H2--X%20%7C%20R1%20%7C%20Go2%20%7C%20As2--W%20%7C%20B2--Ex-0F172A?style=flat-square" alt="宇树全系整机">
    <a href="https://www.lllrobots.com/studio-demo/?lang=zh&utm_source=github&utm_medium=readme_zh&utm_campaign=guma-unitree-devkit"><img src="https://img.shields.io/badge/3D_%E4%BA%91%E6%B2%99%E7%AE%B1-%E5%85%8D%E7%99%BB%E5%BD%95%E4%BD%93%E9%AA%8C-16A34A?style=flat-square" alt="免登录 3D 沙箱"></a>
    <a href="https://www.lllrobots.com/opensource-hub.html?utm_source=github&utm_medium=readme_zh&utm_campaign=guma-unitree-devkit"><img src="https://img.shields.io/badge/%E6%96%87%E6%A1%A3-%E5%BC%80%E6%BA%90%E4%B8%AD%E5%BF%83-7C3AED?style=flat-square" alt="开源中心"></a>
  </p>
</div>

## 🎬 真机与引擎实拍演示

> 点击下方任意自动播放动图，即可直接观看 **1080P 高清 MP4** 完整实拍视频。

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_stage_choreo_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_stage_choreo.gif" width="100%" alt="宇树 G1 多机舞台编舞"></a><br>
      <strong>宇树 G1 多机舞台编舞</strong><br><sub>多台纯宇树 G1 同步舞台表演（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_battle_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_battle.gif" width="100%" alt="宇树 G1-Boxing 擂台对战"></a><br>
      <strong>宇树 G1-Boxing 擂台对战</strong><br><sub>双机 G1 全身动态格斗与平衡恢复（点击看 1080P 原片）</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_box_carrying_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_box_carrying.gif" width="100%" alt="宇树 G1 真机自主搬箱"></a><br>
      <strong>宇树 G1 真机自主搬箱</strong><br><sub>双臂抓取移动与展厅搬运工作流（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_teleop_sonic_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_teleop_sonic.gif" width="100%" alt="Quest 3 + SONIC 全身遥操作"></a><br>
      <strong>Quest 3 + SONIC 全身遥操作</strong><br><sub>30–120 Hz 本地 UDP 桥接 + URDF 逐关节限位与急停看门狗</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_semantic_map_studio_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_semantic_map_studio.gif" width="100%" alt="GUMA Robots Studio 9 层语义地图"></a><br>
      <strong>9 层 3D 语义 SLAM 导航地图</strong><br><sub>航点规划、电子围栏与多区域自主巡航（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_motion_studio_retarget_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_motion_studio_retarget.gif" width="100%" alt="GUMA Motion Studio 物理重定向"></a><br>
      <strong>物理筛选动作重定向与聚类</strong><br><sub>视频驱动宇树 G1 全身动力学重定向与质检（点击看 1080P 原片）</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_as2w_oilfield_mission_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_as2w_oilfield_mission.gif" width="100%" alt="宇树 As2-W 油田巡检数字孪生"></a><br>
      <strong>宇树 As2-W 油田巡检数字孪生</strong><br><sub>工业四足高危区路径规划与巡检任务（点击看 1080P 原片）</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://www.lllrobots.com/assets/github-media/vid_g1_sim2real_robustness_1080p.mp4"><img src="https://www.lllrobots.com/assets/github-media/gif_g1_sim2real_robustness.gif" width="100%" alt="宇树 G1 Sim2Real 抗扰动压测"></a><br>
      <strong>宇树 G1 抗推搡恢复与 Sim2Real</strong><br><sub>Isaac Lab / MuJoCo / CycloneDDS 参数对齐与抗扰动实测</sub>
    </td>
  </tr>
</table>

## ⚡ 30 秒极速上手

纯 Python `3.10+` 标准库实现，无需额外第三方运行时依赖：

```bash
pip install --no-deps git+https://github.com/guma-robots/guma-unitree-devkit.git
guma catalog                                             # 查看全部开源模块与宇树支持机型
guma sim2real examples/sample_sim2real_bundle.json       # 一键核对 Isaac Lab / MuJoCo / SDK2 参数
```

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/quickstart_terminal_preview.png" width="92%" alt="GUMA CLI 终端实录"></p>

## 🏗️ 全栈架构与支持机型

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/arch_guma_unitree_stack.png" width="100%" alt="GUMA 宇树全栈架构图"></p>
<p align="center"><img src="https://www.lllrobots.com/assets/github-media/hardware_support_matrix.png" width="100%" alt="宇树全系整机支持矩阵"></p>

## 🧩 生态核心模块（1 旗舰总仓 + 3 大支柱 + 6 大配套模块）

- **核心支柱仓**：
  - [**`unitree-sonic-quest3-teleop`**](https://github.com/guma-robots/unitree-sonic-quest3-teleop)（`MIT`）：Quest 3 + SONIC 全身遥操作桥接、URDF 逐关节 `0.90x` 软限位与断链急停看门狗
  - [**`unitree-layered-semantic-map`**](https://github.com/guma-robots/unitree-layered-semantic-map)（`Apache-2.0`）：9 层 3D 语义地图、电子围栏与自主导航航点
  - [**`unitree-quadruped-inspection-mission`**](https://github.com/guma-robots/unitree-quadruped-inspection-mission)（`Apache-2.0`）：面向宇树 B2 / B2-Ex / As2-W / Go2-W 的工业巡检与防爆区任务规划
- **配套功能模块**：`unitree-box-carrying-bench`（G1 搬箱基准）· `humanoid-motion-retarget-cluster`（人形动作重定向）· `unitree-embodied-brain-v1`（具身技能编排）· `unitree-sim2real-preflight-bench`（Sim2Real 对齐）· `unitree-app-bridge-sdk`（ROS 2 / DDS 桥接诊断）· `dexhand-can-protocol-tools`（CAN 2.0 协议工具）

## 🚀 商业软件与宇树整机一站式交付（上海鼓马机器人）

<p align="center"><img src="https://www.lllrobots.com/assets/github-media/studio_ui_showcase.png" width="100%" alt="GUMA Robots Studio 与 GUMA Motion Studio 界面展示"></p>

需要面向商业场景的宇树整机与软件一站式交付？欢迎了解 **[GUMA Robots Studio](https://www.lllrobots.com/studio.html?utm_source=github&utm_medium=readme_zh&utm_campaign=guma-unitree-devkit)**（9 层语义建图、自主导航与语音讲解控制台）与 **[GUMA Motion Studio](https://www.lllrobots.com/motion-studio.html?utm_source=github&utm_medium=readme_zh&utm_campaign=guma-unitree-devkit)**（7 模式宇树 G1 商业编舞控制台）：

- **免登录 3D 云沙箱在线体验**：<https://www.lllrobots.com/studio-demo/?lang=zh&utm_source=github&utm_medium=readme_zh&utm_campaign=guma-unitree-devkit>
- **上海宇树机器人体验中心预约**：<https://www.lllrobots.com/shanghai-showroom.html?utm_source=github&utm_medium=readme_zh&utm_campaign=guma-unitree-devkit>（上海市宜州路 188 弄 B 区 3 座一楼）
- **1 个工作日内获取书面报价（支持 EXW / FOB / DDP）**：<https://www.lllrobots.com/contact.html?source=g1-edu&utm_source=github&utm_medium=readme_zh&utm_campaign=guma-unitree-devkit#rfq-form>
- **全国热线**：`+86 400-160-6010` · **海外 WhatsApp**：[+86 199 0379 9558](https://wa.me/8619903799558?text=Hi%20GUMA%20Robots%2C%20I%20found%20guma-unitree-devkit%20on%20GitHub%20and%20would%20like%20a%20Unitree%20quote.)

## ⚠️ 硬件安全提示

- 本工具箱所有命令均在本地安全运行，不直接驱动物理电机。
- 上真机前请务必核对宇树官方 SKU 手册、确认选购支持 SDK2 二次开发的 EDU 版本（`AIR/PRO` 版本不支持二次开发）、完成 `unitree_mujoco` 仿真演练并配备硬件急停开关与人形龙门吊架；多机舞台编舞仅面向安全限位下的 **Unitree G1**，**Unitree H2 / H2-X** 定位为全尺寸双足科研与静态展陈。
