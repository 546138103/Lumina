# PROJECT_CONTEXT.md

本文档用于快速预览 Lumina 项目的当前情况。这里主要记录项目定位、当前已有结构、已经实现或已经形成基础的功能。尚未实施的计划、下一步任务、参考资料和风险提示统一写入 `DEVELOPMENT_PLAN.md`。

## 1. 项目定位

Lumina 是一个基于 Unity 的社交互动游戏原型，目标对象是孤独症谱系障碍儿童（ASD 儿童），可根据课程需要进一步聚焦学龄前或低龄儿童。

项目目标是通过清晰、短时、低干扰、可重复的互动情境，支持儿童练习社交沟通技能，例如：

- 情感理解
- 自我需求表达
- 对他人意图的理解
- 轮流、等待、分享
- 主动邀请同伴共同游戏
- 基础沟通技巧

## 2. 当前项目环境

- Unity 版本：`2022.3.62f3c1`
- 渲染管线：URP
- 主要依赖：Input System、Cinemachine、Timeline、Animation Rigging、TextMeshPro
- 姿态识别工具目录：`Tools/PosePython`
- 主要姿态捕捉测试场景：`Assets/Test/MediaPipe.unity`

## 3. 当前目录结构

- `Assets/Scripts`
  - NPC 互动、对话 UI、事件系统、玩家状态控制。

- `Assets/Test`
  - MediaPipe 姿态捕捉测试、UDP/管道通信、Avatar 骨骼映射、校准脚本。

- `Assets/Dialogues`
  - `DialogueNode` 对话配置资源。

- `Assets/Scenes`
  - 游戏场景和社交情境场景。

- `Assets/Editor`
  - Unity 编辑器扩展脚本，例如 Shader 动画控制相关 Inspector。

- `Tools/PosePython`
  - Python 摄像头读取、MediaPipe Pose 检测和数据发送。

## 4. 已有 NPC 社交互动基础

当前项目已经具备一套 NPC 社交互动基础结构：

```text
玩家靠近触发区域
-> 打开社交选项 UI
-> 玩家选择一个回应
-> NPC 或场景播放反馈
-> 关闭 UI
-> 玩家回到 3D 操作模式
```

相关脚本包括：

- `Assets/Scripts/DialogueNode.cs`
  - 使用 ScriptableObject 配置对话节点和选项。
  - 对话选项支持跳转节点、结束对话、播放 Timeline、播放 NPC 动画等结果。

- `Assets/Scripts/NPCInteractionTrigger.cs`
  - 负责玩家进入触发范围后的交互启动。
  - 支持触发器和实际 NPC 目标分离，例如地面提示圈、排队空位或桌边区域触发旁边 NPC 的反馈。

- `Assets/Scripts/SocialUIManager.cs`
  - 负责选项 UI 显示、点击处理、鼠标状态、玩家控制切换和 NPC 动画结果处理。

- `Assets/Scripts/EventManager.cs`
  - 保存当前交互上下文，例如当前 NPC 和当前玩家 Transform。

- `Assets/Scripts/GameEventManager.cs`
  - 分发 UI 模式切换等全局事件。

- `Assets/Scripts/PlayerStateController.cs`
  - 负责玩家在 UI 模式和 3D 操作模式之间切换。

## 5. 已有 NPC 动画反馈基础

当前项目已经有轻量的 NPC 动画反馈方式，用于处理常见反馈：

- NPC 面向玩家。
- 播放一个配置好的 Animator State。
- 等待指定持续时间。
- 可配置是否恢复 NPC 原始朝向。
- 可配置是否恢复 NPC 原始位置。

这种方式适合点头、挥手、欢迎、拒绝、等待、鼓励等重复小反馈。复杂演出仍可使用 Timeline。

## 6. 已有 MediaPipe 无穿戴视觉捕捉基础

当前视觉捕捉管线基础为：

```text
摄像头
-> Python/OpenCV 读取画面
-> MediaPipe Pose 检测人体关键点
-> UDP 或管道发送数据
-> Unity 接收关键点
-> Avatar 骨骼映射和动作更新
```

主要文件：

- `Tools/PosePython/main.py`
- `Tools/PosePython/body.py`
- `Tools/PosePython/global_vars.py`
- `Assets/Test/PosePythonProcess.cs`
- `Assets/Test/ServerUDP.cs`
- `Assets/Test/PipeServer.cs`
- `Assets/Test/Avatar.cs`
- `Assets/Test/AvatarCalibrationHotkey.cs`

当前管线允许摄像头、MediaPipe 和 Unity 使用不同帧率。Unity 不需要等待 Python 每帧返回新数据，可以继续使用上一帧结果并通过平滑移动保持动作连续。

当前摄像头预览也已经接入 Unity：

```text
Python 摄像头与 MediaPipe
├-> UDP 52733：人体世界坐标 + 归一化图像坐标
└-> TCP 52734：JPEG 预览画面
                    ↓
              Unity RawImage
```

- `Tools/PosePython/preview_client.py`
  - 在独立线程中压缩并发送最新预览帧，不堆积旧画面。
  - 直接发送 MediaPipe 处理后的实际比例画面，约 12 FPS、JPEG 质量 70，不再二次缩放为固定尺寸。

- `Assets/Scenes/Level2/PoseCameraPreviewReceiver.cs`
  - 后台线程接收 JPEG 字节，Unity 主线程负责更新 `Texture2D`。
  - 预览连接断开后继续等待 Python 重连。

- `Assets/Scenes/Level2/PipeServer.cs`
  - 继续使用数据包前四个字段的世界坐标驱动 Avatar。
  - 单独缓存追加的 `pose_landmarks` 归一化坐标和可见度，向预览 UI 提供最近一个关键点数据。
  - 坐标数据超过约 0.5 秒未更新时视为过期，不显示残留标记。

- `Assets/Scenes/Level2/PoseCameraPreviewUI.cs`
  - 在游戏界面右上角动态创建摄像头预览。
  - 根据收到的 `Texture2D` 实际宽高调整窗口比例，不强制使用4:3。
  - `Shift+V` 控制预览显示和隐藏，没有新画面时自动隐藏。
  - 运行时支持拖动窗口和右下角固定比例缩放。
  - `Shift+K` 锁定/解锁窗口，解锁时暂时释放鼠标并暂停角色视角输入。
  - `Shift+R` 重载当前关卡。
  - 使用 `PlayerPrefs` 保存窗口位置和宽度布局。
  - 提供 `Show Selected Landmark Coordinates` 勾选项和可调整数量的 `Selected Landmarks` 列表；启用后可同时显示任意数量关键点的黄色标记和归一化 `X/Y/Z` 坐标，并自动忽略 `NONE` 与重复项。
  - 标记作为实际 `CameraImage` 的子物体生成，并使用 `y -> 1-y` 将 MediaPipe 左上角原点映射到 Unity UI 坐标，不会因窗口比例变化而漂移。

- `Assets/Scenes/Level2/PoseCameraPreviewPointerHandler.cs`
  - 为动态生成的预览窗口提供拖动和缩放的 UI 指针事件接收。

Python 端的 OpenCV 独立预览窗口默认关闭。预览画面仍保持水平镜像并绘制 MediaPipe 骨架，坐标文字由 Unity 预览按配置显示选中的关键点，不在 Python 端固定绘制全部坐标。图像只通过 `127.0.0.1` 在本机内存中传输，不写入磁盘。摄像头采集使用设备实际返回的尺寸，MediaPipe 处理画面保持比例并限制在 `854×480` 边界内，预览发送不再二次缩放为固定尺寸。

### 6.1 Windows 自包含姿态运行时

- `Tools/PosePython/build-runtime.cmd` 使用 PyInstaller `onedir` 构建 `LuminaPoseTracker.exe`，并把 MediaPipe heavy 姿态模型、OpenCV 和 Python 运行时一并放入 `dist/LuminaPoseTracker`。
- Unity 编辑器仍从 `Tools/PosePython/.venv` 运行 Python 源码；Windows Player 改为启动游戏目录中的 `PoseRuntime/LuminaPoseTracker.exe`。
- `Assets/Editor/PoseRuntimeBuildPostprocessor.cs` 会在 Windows 构建前检查运行时是否存在，并在构建完成后自动复制整个运行时目录。
- 接收方不需要安装 Python、MediaPipe 或 OpenCV，但必须获得完整游戏目录，不能只复制 `Lumina.exe`。
- WebGL 仍不支持启动本地 Python 进程；WebGL 姿态识别需要单独实现浏览器侧 MediaPipe JS/WASM 管线。
- 已验证打包后的姿态运行时可以独立打开摄像头、运行模型并正常退出；已验证 Windows Player 能从随包 `PoseRuntime` 自动启动该进程，并在游戏关闭后清理子进程。

## 7. 已有 Unity 侧动作识别测试脚本

当前已在 `Assets/Test` 中加入 Unity 侧动作识别脚本：

- `Assets/Test/PoseActionRecognizer.cs`

该脚本用于在 MediaPipe 测试场景中从 `PipeServer` 读取人体关键点，并在 Unity 侧识别基础社交意图：

- `RaiseHand`：举手。
- `WaveInvite`：挥手邀请。
- `WaitInZone`：站在等待区域内停留。
- `FaceAndAttend`：面向 NPC 并保持关注。
- `RequestObject`：表达想要物品，当前保留为后续场景细化意图。

当前实现保持项目方向：Python 只负责摄像头读取、MediaPipe Pose 检测和关键点发送；Unity 负责动作识别、游戏规则、NPC 反馈、任务状态和 `SocialIntent`。

## 8. Level2 姿态移动与社交控制脚本

当前已在 `Assets/Scenes/Level2` 中加入一组面向 Level2 场景的姿态控制脚本：

- `Assets/Scenes/Level2/PoseControlMode.cs`
  - 定义姿态控制模式：`Movement`、`SocialInteraction`、`Disabled`。
  - 定义儿童手侧和角色手侧，用于处理面对面镜像。

- `Assets/Scenes/Level2/PoseSocialIntentTypes.cs`
  - 定义 `SocialIntent` 和基础 UnityEvent 类型。
  - 旧的 `Assets/Test/PoseActionRecognizer.cs` 和 Level2 新社交动作脚本共用这组意图类型。

- `Assets/Scenes/Level2/PoseControlModeManager.cs`
  - 管理姿态控制模式。
  - 当前支持调试切换，也提供公开方法供后续触发器或任务系统调用。

- `Assets/Scenes/Level2/PoseMovementInput.cs`
  - 点击鼠标左键后记录中立姿态，校准完成前不输出姿态移动。
  - 左右移动使用肩部与髋部综合身体中心的横向偏移，并保持与摄像头画面显示方向一致。
  - 前后移动使用“肩部相对髋部的深度倾斜 / 躯干长度”，避免直接使用 `pose_world_landmarks` 身体中心绝对 `z` 引起方向抖动。
  - 提供 `HipAndTorso`（默认，原有算法）和 `ShouldersAndAbove` 两种控制源。后者使用归一化 `pose_landmarks`：鼻子相对双肩中心的 X 偏移控制左右，Z 偏移控制前后，并以 T-Pose 值作为中性基准。
  - 肩部以上模式的左右/前后死区与满输入阈值独立暴露在 Inspector，默认分别为 `0.03 / 0.15` 与 `0.08 / 0.30`；不改变 Python 通信格式或 Avatar 世界坐标驱动。
  - 左右和前后同时达到阈值时只保留更强方向；身体复位进入死区后立即停止输出，减少移动拖尾。

- `Assets/Scenes/Level2/PoseStarterAssetsInputAdapter.cs`
  - 把姿态移动结果写入 `StarterAssetsInputs.MoveInput(Vector2)`。
  - 保留现有第三人称控制器、CharacterController 和移动动画逻辑。

- `Assets/Scenes/Level2/PoseSocialActionRecognizer.cs`
  - 在 Unity 侧识别 `RaiseHand`、`WaveInvite`、`WaitInZone`。
  - 支持面对面镜像规则：儿童右手对应角色左手，儿童左手对应角色右手。

当前还加入了移动来源、社交表现和统一校准控制：

- `PoseMovementSourceManager.cs`
  - 在移动模式下使用 `Shift+M` 切换姿态移动和键盘移动。
  - 键盘模式下停止姿态脚本对 `StarterAssetsInputs` 的持续写入。

- `PoseSocialPresentationController.cs`
  - 在社交模式下使用 `Shift+B` 切换预制动画和 MediaPipe 双臂实时驱动。
  - 预制动画按动作语义播放，不区分左右手；MediaPipe 模式继续执行面对面镜像。

- `PosePresetSocialAnimator.cs`
  - 使用 Playables 在运行时播放 `Hand Raising.anim` 和 `Waving.anim`。
  - 使用上半身 AvatarMask，避免预制社交动作覆盖腿部和角色位置。

- `PoseMediaPipeArmDriver.cs`
  - MediaPipe 社交表现第一版只驱动角色左右上臂和前臂。
  - 儿童右臂关键点映射到角色左臂，儿童左臂关键点映射到角色右臂。

- `PoseCalibrationCoordinator.cs`
  - 姿态移动和 MediaPipe 双臂共用两段式校准。
  - 校准触发方式为双击鼠标左键：第一次双击暂停动作并进入 T-Pose，第二次双击记录校准数据并恢复控制。

- `PoseSocialModeTrigger.cs`
  - 保留进入检测区域后切换到社交模式的能力，但该行为当前通过 Inspector 开关默认关闭；进入 `DropZone_1 (2)` 不改变当前控制模式。
  - 提供任务完成后返回移动模式的公开方法，后续任务闭环完成时可重新启用自动进入社交模式。

- `Editor/PoseLevel2SceneInstaller.cs`
  - 在当前打开的 Level2 场景中幂等补齐主角组件、动画引用和检测区域触发器。
  - 用于保留 Unity 编辑器内尚未保存的场景修改，避免外部场景接线被后续保存覆盖。

当前调试快捷键统一要求按住 Shift：

- `Shift+N`：移动模式 / 社交模式。
- `Shift+M`：姿态移动 / 键盘移动。
- `Shift+B`：预制动画 / MediaPipe 双臂。
- `Shift+J`：仅在移动模式且使用姿态移动时切换 `HipAndTorso` / `ShouldersAndAbove`；切换后进入 T-Pose 准备，双击左键确认校准。准备中再次按下会保留准备状态并改为校准新控制源。

该组脚本的当前设计边界是：姿态移动只生成输入，不直接移动角色；社交识别生成意图和手侧信息，角色表现层消费这些结果，NPC 反馈和任务状态仍由后续场景逻辑接入。

姿态移动与社交动作识别采用严格互斥模式：进入 `SocialInteraction` 后停止姿态移动，角色不能继续行走，只进行社交动作检测；返回 `Movement` 后才恢复姿态移动。这样设计是因为两套姿态判定同时运行会互相干扰。任务小圈完成准备计时并切入社交模式后，不再设计“玩家走出小圈”的运行分支；任务完成或任务系统明确取消社交阶段时，才切回移动模式。后续任务设计不应反复提出或实现“社交模式中走出小圈”的处理逻辑。

### 8.1 排队领书任务基础

当前已在 `Assets/Scenes/Level2` 加入排队领书任务脚本：

- `QueueBookTaskController.cs`
  - 使用独立任务状态管理大任务区激活、排队位置等待和任务完成。
  - 玩家在大任务区连续停留 1 秒后激活任务；进入大任务区的瞬间会立即触发进入消息（3 秒防抖，避免边界反复进出连续重播）。
  - 玩家可从任意数量的候选排队位置中选择一个，连续停留 2 秒后揭晓结果。
  - 可选配置一个“正确排队位置”（`correctPosition`）：停满 2 秒是该位置则判定任务完成；不是该位置则触发中性的“需要引导”消息（不使用“错误/失败”字眼），进度清零并退回等待状态，玩家不需要离开该位置即可重新计时、再次触发引导消息。未配置正确位置时任意位置停满即算完成，兼容旧行为。
  - 离开大任务区会触发与进入消息对称的离开消息，并重置尚未完成的任务；已完成的任务离开大任务区不受影响。
  - 提供的消息：大区进入、大区离开、任务进入（激活）、等待进度、任务完成（带选中位置）、需要引导（带选错的位置）、任务放弃。

- `TaskZone.cs` / `TaskZoneController.cs`
  - 大小圈已抽为通用任务区域：`TaskArea` 表示大任务区，`ActionArea` 表示任务动作区。
  - 具体任务控制器继承 `TaskZoneController`，同一场景存在多个任务时由每个区域显式绑定所属控制器。
  - 对玩家的多个 Collider 进行计数，避免重复进入和提前退出消息。

- `QueueBookTaskFeedbackController.cs`
  - 订阅上述任务消息，负责实际的语音、提示图片和 NPC 动画反馈。
  - 进入大任务区：播放引导语音、显示提示图片；提示图片在任务完成或离开大任务区时收起。
  - 需要引导（选错位置）：播放温和的引导语音，不使用错误提示音或负面反馈，符合项目“无错化学习”的设计原则。
  - 任务完成（选对位置）：触发 NPC 动画。
  - NPC 对象、动画状态名、语音片段、提示图片目前均为 Inspector 占位字段，尚未在场景中实际指定。
  - 语音播放复用项目既有约定：`Camera.main` 的 `AudioSource.PlayOneShot`；事件订阅复用 `AddListener`/`RemoveListener`（`OnEnable`/`OnDisable`）的既有写法。

任务状态与 `PoseControlMode` 相互独立：激活排队任务不会立即关闭移动，玩家仍可走到候选位置之一。

新增/调整脚本已通过 `Assembly-CSharp.csproj` 编译检查，结果为 0 个错误；Level2 场景接线（正确位置、提示图片、NPC 动画、语音片段）和 Play Mode 行为仍待验证。

### 8.2 挥手打招呼任务代码基础

- `WaveGreetingTaskController.cs`
  - 使用独立任务状态处理“大圈激活 -> 小圈进入社交模式 -> 识别 `WaveInvite` -> 等待预制动画结束 -> 完成并恢复移动”。
  - UI 内容不写死，只提供任务目标与动作提示的显示/隐藏 UnityEvent 接口。
  - 提供 `CompleteByTeacher()` 教师兜底接口；教师通关与正常识别共用预制挥手动画和完成流程。
  - 本阶段不实现递进提示计时，不处理 MediaPipe 双臂表现模式。
- `PosePresetSocialAnimator.cs`
  - 预制动画自然播放结束时派发包含 `SocialIntent` 的结束事件；手动停止或退出模式不派发完成事件。
- `Editor/WaveGreetingTaskSceneInstaller.cs`
  - 提供 `Lumina > Level2 > Configure Selected Wave Greeting Zones` 菜单，可将选中的大圈和小圈接入挥手任务并自动连接现有姿态组件。

上述运行时脚本与 Editor 接线菜单均已通过 C# 编译检查，结果为 0 个错误；Level2 场景对象、UI 事件和真实摄像头 Play Mode 行为仍待接线验证。

### 8.3 四关递进任务代码基础

- `TaskZoneController.cs`
  - 在原有大小圈通知接口上增加顺序任务可用状态、完成请求、运行时重置和教师兜底契约；没有四关总控时，任务控制器仍可独立完成，便于测试。
- `SocialLessonTaskController.cs`
  - 第一至三关共用同一个可配置控制器：`GreetingWave`、`InitiateSpeech`、`WaitThenRespond`。
  - 大圈进入显示任务 UI；小圈连续停留默认 2 秒后才显示教学 UI并进入社交模式，离开小圈会清零本次准备进度。
  - 第一关以挥手为目标行为、预留说话接口为替代行为；第二关相反。两者都允许通关，并通过 `TaskCompletionMethod` 区分 `TargetAction` / `AlternativeAction`。
  - 第三关进入社交模式后执行 NPC“正常朝向说话 -> 待机并面向玩家 -> 5 秒回应窗口”循环：说话阶段显示等待 UI并拒绝通关，回应阶段显示回应 UI，挥手或 `NotifySpeechDetected()` 均可完成；回应超时后恢复原朝向再开始下一轮对话，过早回应提供默认 3 秒防抖消息。
  - 第一、二关复用默认 20 秒的重复卡关提醒；语音识别本身未实现，只提供 `NotifySpeechDetected()` 接口。
- `LevelTaskUIController.cs`
  - 按四关统一管理任务 UI、普通教学 UI、第三关等待/回应 UI、第四关错误引导 UI和一个共用环形进度条。
- `TaskNpcSuccessFeedback.cs`
  - 每关可单独配置 NPC、默认动画、成功动画、成功语音和持续时间；播放前面向玩家，结束后恢复默认动画和原朝向。
- `LevelTaskSequenceController.cs`
  - 严格按照数组中的四个 `TaskZoneController` 顺序开放任务；每关完成后等待 NPC 成功反馈和新增星星动画结束，再移除对应隔断墙、将玩家传送到本关配置的下一关空物体位置并开放下一关。
  - 四关完成状态和完成方式只在当前运行期间保留，不写入 `PlayerPrefs`；每次载入场景都从第一关、0 颗星开始。摄像头预览窗口布局仍独立保存，不受此规则影响。
  - 提供教师完成、教师取消以及 `onAllTasksCompleted`；`Shift+R` 直接重载场景并从第一关重新开始。
- `QueueBookTaskController.cs` / `QueueBookTaskFeedbackController.cs`
  - 第四关保留正确圈、错误圈、2 秒位置确认、20 秒卡关提醒等现有排队逻辑，并接入统一完成请求和共享 UI；旧版独立星星/NPC 完成反馈默认关闭，避免与四关总控重复播放。
- `StarScoreManager.cs`
  - 在单次运行中累计显示：通关时只动画新增的下一颗；星星数量由实际 `Star` 子物体决定，四关场景应配置四颗，重新载入场景后回到 0 颗。

上述代码已通过包含新增脚本的 `Assembly-CSharp.csproj` 编译检查，结果为 0 个错误、10 条项目原有警告。尚未修改或验证 Level2 场景、Prefab、UI、NPC、隔断墙和四颗星星的 Inspector 接线，真实摄像头 Play Mode 流程仍待验证。

## 9. 已有提示特效基础

当前项目中已经有提示类 Shader 动画控制思路，相关文件包括：

- `Assets/Scripts/PlayModeOnlyShaderAnimation.cs`
- `Assets/Editor/PlayModeOnlyShaderAnimationEditor.cs`

目标是让类似 `Xradiation`、`QueueSlot_AJOutline` 的提示效果在编辑器下保持静止，只有进入 Play Mode 后才开始闪烁或流动。

这类提示适合 ASD 儿童游戏化练习，因为它可以降低理解成本：

- 哪个位置可以站。
- 哪个 NPC 可以互动。
- 哪个空位需要排队。
- 当前目标在哪里。

## 10. 当前已形成的稳定约束

- 打开选项 UI 时，鼠标应该可见并解锁。
- 关闭选项 UI 后，玩家应回到 3D 操作模式，鼠标状态和玩家控制要恢复。
- 触发器不一定在 NPC 身上，代码中应允许指定实际 NPC 目标。
- NPC 播放动画前可以面向玩家。
- NPC 动画结束后，默认应恢复触发前的朝向和位置。
- 简单 NPC 反馈优先使用可配置动画结果，复杂演出再使用 Timeline。
- MediaPipe 提供的是身体关键点，不等于游戏行为；游戏语义应和底层姿态数据分层。
- 姿态移动不直接改玩家位置，而是通过 `StarterAssetsInputs` 接入现有第三人称控制系统。
- 姿态社交动作需要考虑面对面镜像，避免儿童手侧和角色表现手侧混淆。

## 11. 文档分工

- `README.md`：项目简介、快速使用、主要模块入口。
- `PROJECT_CONTEXT.md`：项目情况预览，记录当前已有结构和已实现内容。
- `DEVELOPMENT_PLAN.md`：记录已经完成的计划、下一步计划、参考资料、风险提示和待确认事项。
- `AGENTS.md`：给 AI 编程助手看的项目约束、关键文件、修改规则和验证方式。

## 12. TTS 编辑器工具维护（2026-11-24）

- `Assets/Editor/LuminaTTSEditorWindow.cs` 打开窗口时先检查 `127.0.0.1:8001/health`，匹配 Qwen3-TTS CustomVoice 模型及项目目录后复用已有服务；旧版服务没有项目目录字段时保留模型标识兼容。端口被其他服务占用时明确报错，不自动终止外部进程。
- 新启动入口统一为 `Tools/TTS/server_CustomVoice.py`，在加载模型前预先绑定端口，并将同一监听套接字交给 Uvicorn；`start_server.cmd` 已不再引用旧的 `server:app`。
- 窗口只停止自己启动的 Python 进程树，避免 Windows 虚拟环境包装进程退出后遗留监听子进程；复用的外部服务不随窗口关闭。已有服务的 stdout 不接入当前窗口，窗口显示连接和请求状态。
- 日志框按实际内容尺寸布局，支持横向、纵向滚动和滚轮；可取消“跟随最新日志”查看历史。服务健康状态持续检查，失败后可用“重新连接 / 启动服务”恢复。本次修改不涉及场景、Prefab 或游戏运行时功能。
- 验证：使用 Unity 2022.3 自带 C# 编译器检查窗口脚本，0 个编译错误；Python 启动回归测试覆盖端口占用提前退出和预绑定套接字交接。当前已有本机服务健康检查正常。Unity 原生窗口自动化输入超时，实际 GUI 滚轮操作与点击生成仍需在编辑器中确认。

## 13. 姿态摄像头预览线程修复（2026-11-25）

- `Tools/PosePython/preview_client.py` 的取帧函数名修正为 `_take_latest_frame`，与发送线程调用一致。原来的 `_take_latest_uframe` 拼写错误会让预览线程以 `AttributeError` 退出，姿态关键点流仍可能继续，而 Unity 因收不到新画面自动隐藏预览。
- `PosePythonProcess` 继续保持每帧 stdout 诊断静默，但将 Python stderr 输出为 Unity Console 警告，避免异常被静默丢弃。
- 新增不打开摄像头的本机 TCP/JPEG 回归测试：修改前复现线程异常并无法连接；修改后收到完整、可解码且尺寸一致的 JPEG。C# 进程脚本通过编译检查。实际摄像头预览需停止并重新进入 Play Mode，重启 Python 后确认。
- 本次未修改或提交用户正在编辑的 `Main.unity` 场景。编译检查产物保留在已有的 `Tools/TTS/codex_temp_validation/`，由 Git 忽略。

## 第一关语音任务组件

SocialLessonType.Introduction 复用 TaskArea / ActionArea、姿态模式切换、通关星和传送。IntroductionSpeechLesson 管理进圈、挥手和一轮自我介绍的三个步骤分、提示音与可复用成功反馈。第一关在粉圈直接切社交模式，不做准备倒计时。正确只推进当前题，沉默与错误留在当前题，系统异常暂停等待重试。三步完成后由原关卡总控结算一次。老师的语音由编辑器预制，运行时使用共享 TTS Python 环境、本地 SenseVoiceSmall 和方舟直连。已做 C# 编译与本地模型中文样例推理验证，Main 场景接线、真实麦克风和方舟端到端验收由接线后完成。

第一关的反馈角色可使用带旋转或偏移的模型子物体。人形 Animator 根据髋骨层级定位角色模型，绕模型位置在水平面转向玩家，结束时恢复根物体的位置和旋转。JackieCtr、SitCtr、TySitting 的 TriggerSuccess 进入过渡立即响应，返回过渡由动画机控制。在当前 Unity 编辑器的独立预览场景用 Main 的 Jackie、Amy、Ty、AJ 副本验证，四个角色均在第一个 1/60 秒动画更新进入鼓掌，转向和复位通过。

### 多角色实时语音测试

在 `Assets/Test/test.unity` 中，单人点名沿用 SwitchNPC。两人都需要发言时，模型通过 SpeakInOrder 给出有序的两份台词。Python 按顺序更新音色并合成，Unity 播放完一人的 AudioClip 后确认，Python 再切换下一位。双人发言期间向云端发送静音帧，待两人讲完后恢复麦克风输入。已用合成的“你们都说你好厉害”语音验证云端工具调用和两段音频返回。
