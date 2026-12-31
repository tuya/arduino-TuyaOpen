# Arduino-TuyaOpen 发布验证

这些脚本和测试固件只供维护者使用。打包器排除整个 `tools/ci`。用户说明在 [TuyaOpen.io](https://github.com/Tuya-Community/TuyaOpen.io/tree/master/i18n/zh/docusaurus-plugin-content-docs/current/hardware/tuya-t5/develop-with-Arduino)。

## 本机和 PR

使用已初始化 ArduinoCore-API 子模块的工作树，在仓库根目录运行以下命令。主机测试需要 Python 3、gcc 和 g++。

```sh
python3 -m unittest discover -s tools/ci/tests -v
python3 tools/ci/compile_matrix.py
```

主机测试使用编译过的 C/C++ 实现检查 PWM、中断、串口资源、Wire 缓冲区、SPI 数据回填、Wi-Fi 扫描释放、摄像头及资源选择。自检协议测试在内存中运行真实草图，将输出送给同一个报告解析器。ESP 模拟用例覆盖正常分区、物理容量不足、OTA 槽缺失、重叠、大小错误、越界，以及启用 PSRAM 后容量为零。S3 还验证 OPI、QSPI 和关闭三种模式是否与预期一致。模拟结果只能验证判断逻辑。

## ESP32-S3 面包板的 YourChatBot 回归

S3 使用固定版本的 TuyaOpen `your_chat_bot` 和本仓库的 [app_default.config](config/esp32s3/app_default.config)，为 `opi`、`qspi`、`none` 分别构建一份 SDK。相同的头文件目录和静态库归入 `shared`。三份 SDK 都包含 AI 和 PCM 组件。实际能运行哪些示例取决于板载外设和可用内存，无 PSRAM 档的编译通过不代表可以运行语音对话。

构建前清除上一轮的 `sdkconfig.h`。每份 SDK 都校验 PSRAM、UART0 主控制台和 USB Serial/JTAG 辅助输出。Arduino 层选择 `Serial` 端口。构建在私有工作目录临时应用配置和录音、模式切换补丁，完成后恢复。仅启用 PSRAM 时扩大 lwIP 发送缓冲区。TyuTool 烧录会核对固件清单中的板型、Flash、PSRAM 和 Serial 选项。

打包移除 TuyaOpen 面包板注册对象，保留通用驱动。Arduino 从 [variant](../../variants/ESP32S3_BREAD_COMPACT_WIFI/board.c) 编译板级注册。CI 逐板检查 BoardCheck 链接映射，确认注册函数由该板的 variant 提供。S3 还检查最终 ELF，确认普通 IoT 示例未链接面包板驱动，YourChatBot 已链接音频和显示驱动。

在 Linux 上可单独复测。第一条命令需要将 `TUYAOPEN_SDK_ROOT` 指向已准备好 ESP32 平台的固定版本 SDK。未设置时，常规主机测试会跳过依赖 SDK 的用例。第二条命令使用已安装的配套核心和 Vendor。

```sh
TUYAOPEN_SDK_ROOT="$TUYAOPEN_SDK_ROOT" python3 -m unittest discover -s tools/ci/tests -p test_s3_chat.py -v
arduino-cli compile -b tuya_open:tuya_open:ESP32S3_BREAD_COMPACT_WIFI libraries/AIcomponents/examples/YourChatBot
```

实机验收时，按住 BOOT 分别进行短句、长句和松手后立即重按测试。对照按键、ASR、OLED 和播放记录，检查发送积压、尾包丢失、跨轮音频、上传失败和 `ai input stop timeout`。再反复双击切换模式，每轮回到同一模式，等播放结束后比较空闲内部堆与最大可分配块。主机模拟不测无线吞吐量和硬件堆变化。

## GitHub Actions 候选验收

推送到独立分支 `ci/phase3-acceptance` 会触发 [候选验收](../../.github/workflows/candidate.yml)。每个提交独立验收，修复提交不会取消上一轮未结束的板型。流程只读取仓库和已发布索引，候选版本 1.4.11 仅用于隔离测试。流程不创建标签、Release 或更新公开索引。

- 候选和正式流程均以全局索引快照为准，按工具名与版本复用已发布 Vendor。修改 SDK、构建配置、补丁或随包工具时，必须同步提升对应的 Vendor 版本。每次构建新核心。所有 Vendor 均可复用时只打核心包。
- 仅当需要重建 vendor-esp32 时才构建 TyuTool。候选构建只带 Linux 和 Windows，正式构建要求四种主机。正式流程拒绝带 `compile_only` 的归档清单。
- 正式发布先暂存归档、清单和测试索引。Windows 矩阵从暂存文件安装，全部通过后再次校验索引快照与归档，直接上传这批文件。若全局索引有变化、同名附件内容不同或校验失败，停止发布。候选验收与正式发布各自独立。
- [macOS 工具验收](../../.github/workflows/macos-tyutool.yml) 在相关文件变更时独立运行。候选分支推送暂时只检查 Intel，手动运行和专用 macOS 分支仍覆盖 Apple Silicon 和 Intel。与正式发布共用构建、目录安装、架构检查和版本命令。五个芯片的命令测试使用不存在的串口，不能代替硬件烧录。候选包仍仅用于编译。
- ESP32、C2、C3、C6 通过 `tos.py build --prepare-only` 取得 SDK 固定的平台版本，在打包工作区启用 VFS，构建结束恢复配置。所有 ESP 配置检查生成的头文件和 libvfs.a 内的四个目录函数。Linux 打包环境需提供 GNU nm。
- stage 校验所有归档的大小和 SHA-256，生成临时索引。下载 candidate 制品后需将候选归档放入 CLI 的 staging/packages，再添加本地索引。索引内候选 URL 没有公开发布。
- 正式发布和候选验收的 Windows 任务共用 `candidate.py compile`，从 CLI 安装目录编译示例和存储选项，BoardSelfTest 使用仓库内的测试草图。每个编译项必须返回成功并生成非空 QIO 固件。logs-板型制品保留各项日志、results.json 和适用的生态库结果。

T2 使用独立工作目录和固定短文件名调用 Beken 工具。打包后逐块核对应用区内容，避免路径含空格时产生空白应用区。历史构建日志如包含 beken_packager 的 FileNotFoundError，请丢弃该固件并使用修复后的核心重新编译。

## 候选包和第三方库

先把待验收版本安装到独立的 Arduino CLI 配置目录。以下命令从 Library Manager 安装固定版本，会影响所选配置的用户库目录。

```sh
python3 tools/ci/ecosystem.py --config-file /path/to/arduino-cli.yaml --install --report ecosystem.json
```

使用 `--board esp32s3` 可限定单个平台，参数可重复。库已安装时去掉 `--install`，版本不一致会直接失败。每项使用独立临时构建目录，编译或链接失败、缺少最终 QIO 固件、固件为空都会使进程返回非零。报告中的字节数指 QIO 文件大小，包含引导及分区布局开销。

- 九个平台分别编译十二库组合草图、一个上游示例，以及 BusIO 的 i2c_readwrite 和 spi_readwrite。具体版本及示例见 [ecosystem.py](ecosystem.py)。
- OneButton 的 SimpleOneButton 仅为部分架构提供 PIN_INPUT 和 PIN_LED。使用同库的 FunctionalButton 做跨平台验证，实际接线按板型调整。
- Adafruit BusIO 和 RTClib 使用库管理器原版。编译成功不保证外设接线、应答或时序正确。
- 发布 CI 在每个板型都编译 00_IoT_SimpleExample、BoardCheck 和 BoardSelfTest。存储菜单组合另用基础 IoT 示例检查。BoardSelfTest 只通过显式命令启动外设检查。

## 实验室验收

仅在指定的测试设备上使用。先通过已安装候选包的 Arduino 上传流程烧录 [BoardSelfTest](sketches/BoardSelfTest/BoardSelfTest.ino)，沿用 TyuTool。ESP 使用与编译时完全相同的板型及存储选项。完整镜像会覆盖 NVS 与 OTA 状态。授权设备需预先确认数据保护和恢复方案。

`acceptance.py` 需要 pyserial，仅读写指定的日志串口，波特率为 115200。它不会自动发现端口、写固件或上传日志。以下示例使用已烧录的测试板。

```sh
python3 tools/ci/acceptance.py TUYA_T5AI_BOARD --port /dev/ttyACM1 --report board.json
python3 tools/ci/acceptance.py esp32c6 --port "$C6_UART" --wifi --report c6.json
python3 tools/ci/acceptance.py esp32s3 --port /dev/ttyUSB0 --flash-mb 8 --physical-flash-mb 8 --psram qspi --psram-mb 2 --wifi --report s3.json
```

ESP 的 `--flash-mb` 对应编译时所选布局，省略时使用板型默认值。可以在大容量芯片上验证小布局。`--physical-flash-mb` 与 `--psram-mb` 分别要求实测容量与实物规格完全一致。通用 S3 的 `--psram` 匹配菜单模式，固定板型自动读取配置。关闭 PSRAM 时容量只能为 0。主机在打开串口前拒绝板型未提供的默认 I²C 和 SPI 回环测试，固件也会检查请求。

| 检查 | 前置条件和通过条件 |
| --- | --- |
| 默认 | 同一轮测试返回正确板名，100 ms 延时落在 80 到 300 ms，1 KiB 内存写读一致 |
| ESP | 实际 Flash 不小于所选布局，两个 OTA 槽的起始地址和长度逐一匹配打包时的分区表、无重叠且未越界 |
| S3 | 固件按 SDK 配置报告 psram_opi、psram_qspi 或 psram_none。通用 S3 按菜单传入 --psram opi、qspi 或 none，默认 opi。模式不匹配或启用后容量为零都会失败。关闭模式只确认固件配置，无法断定板上是否有 PSRAM。 |
| --license | 已授权的测试板，读取授权成功。只输出状态 |
| --wifi | 附近有测试热点，至少扫描到一个 AP。连接及云端验证需另测 |
| --spi | 仅限空闲的 SPI 总线，断开其他设备并短接 MOSI 与 MISO。单字节、双字节和缓冲区回环一致。缓冲区测试使用独立的 TX、RX，要求驱动返回成功且回读数据匹配 |
| --i2c 0x3c | 已接好指定地址的器件，空写地址探测收到响应。底层驱动需支持地址探测 |

每轮请求携带板名和新的随机标识。旧日志不计入结果。缺项、重复项、失败、超时或缺少结束标记都会返回非零。未选项目不计入通过项。开机较慢时先等串口就绪再运行。报告记录板名、检查项、状态、存储预期和实测值，不记录授权内容。

### ESP32-C6 实板复测

- 在 Linux 上通过 `/dev/serial/by-id/` 核对端口。原生 USB JTAG 和沁恒 USB 转串口都可能叫 `ttyACM*`，重新连接后端口编号可能变化。将 `C6_UART` 设为已确认能收到启动日志的 UART0 串口路径。
- 按实物选择 Flash 容量。只写应用时，确认 TyuTool 校验成功、启动日志中的应用地址与所选 OTA 槽一致。将启动日志的 `ELF file SHA256` 前缀与本次编译生成的 ELF 文件 SHA-256 比对。QIO 包含引导和分区信息，哈希不同。
- 冷启动后直接运行带 `--wifi` 的自测，再用 WiFiScan 检查断开连接后能否连续扫描两轮。扫描成功不能证明双天线切换可用。
- 运行 spiDemo 至少 9 秒，检查相同设置下重复传输是否出现总线重复初始化错误。验证回环时断开其他 SPI 设备，短接 GPIO7 和 GPIO2，再刷回 BoardSelfTest 并加 `--spi`。I²C 使用 SDA 4、SCL 5，只有连接已知从机时才传入 `--i2c`。
- 在已激活设备上切换产品 ID 可能触发解绑。测试不同产品时使用独立测试设备或隔离激活记录，并分别记录启动、配网和云端通信结果。

## 后续发布条件

1. 每种芯片至少一块样板。通用 S3 另备 OPI、QSPI、无 PSRAM 样板。不同容量及串口要求按实物登记。没有样板的配置保持“只编译”状态。
2. S3 的 USB 模式下测试连续 begin、end 后再次 begin 以及串口收发。使用逻辑分析仪确认 ESP 的 BusIO 多段事务只拉低一次片选。使用陪测 MCU 检查中断计数、PWM 波形、串口回环及 I²C 重复起始。摄像头使用 CameraRestart 连续开关 100 次，并检查实际画面、音频录播和剩余堆空间。
3. 隔离测试账号和热点，另测配网、DP 上报与下发、断网恢复。升级测试需要两版有明显标识的固件，检查切槽、保留数据及断电恢复。以上需要单独的实验室条件，当前流水线不宣称已经验证。

### BusIO 兼容处理

库发现完成后，C++ 编译命令预包含 `BusIOCompat.h`。仅当 ARM 构建能找到 SPI 和 Adafruit_SPIDevice 时才加载它们。Arduino 和 SPI 按真实目标加载，随后仅在读取 BusIO 头文件期间保存、隐藏并恢复 `__arm__`，让 1.17.4 使用通用 GPIO。草图、BusIO 源码和依赖库由此使用相同的类布局。无需修改用户库或提供虚假的寄存器地址。

[上游建议补丁](compat/Adafruit_BusIO-1.17.4.patch) 不参与安装、构建或分发。后续若上游支持 `ARDUINO_ARCH_TUYA_OPEN`，更新版本时应同时验证新旧版本，再评估移除兼容头。
