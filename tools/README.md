# Arduino 板卡、固件配置与分发

## 选择开发板

本分支提供 41 个板卡入口。核心包、工具链和 SDK 包需要配套安装。旧版单独的 vendor-esp32 不能代替 C 系列或 S3 的 SDK。下表中的 ID 接在 `tuya_open:tuya_open:` 后。通用板的第一个容量是默认值，具体板型固定为上游配置的容量。S3 需要 vendor-esp32s3 0.0.5 或本分支后续配套版本。

| 通用板 ID | Flash（MB） | 同一 SDK 下的具体板型 | 硬件条件 |
| --- | --- | --- | --- |
| esp32 | 4、8、16 | 保留原 ESP32 入口 | Xtensa，DIO 40 MHz |
| esp32c2 | 4 | ESP32C2_DEVKITM_1 | RISC-V，26 MHz 晶振，DIO 60 MHz，仅 Wi-Fi |
| esp32c3 | 4、8、16 | 通用模块 | RISC-V，DIO 40 MHz |
| esp32c6 | 16、8、4 | WAVESHARE_ESP32C6_DEV_KIT_N16（16 MB） | RISC-V，DIO 40 MHz |
| esp32s3 | 16、8、4 | ESP32S3_BREAD_COMPACT_WIFI、DNESP32S3、DNESP32S3_BOX、DNESP32S3_BOX2_WIFI、XTEINK_X4_PRO（16 MB），M5STACK_STICKS3、SEEED_ESP32S3_XIAO_SENSE（8 MB），下表的星智和微雪（16 MB） | Xtensa，DIO 80 MHz，按实际模组选择 PSRAM |

具体板型复用通用芯片的 Wi-Fi/IoT SDK，由 Arduino 选择引脚、容量和板名。引脚来自固定版本的 TuyaOpen `boards/ESP32`、`tkl_pwm.c` 和 ESP-IDF 的 `soc/adc_channel.h`。通用 I²C、SPI 与指示灯为接线默认值，外接模块请先核对原理图。ADC 使用 ADC1，避免与 Wi-Fi 争用 ADC2。经典 ESP32 的 A0/A1/A2 调整为 GPIO36/39/34。

| S3 板型 | SDA / SCL | SPI MISO / MOSI / SCK / CS | 说明 |
| --- | --- | --- | --- |
| 通用 | 8 / 9 | 13 / 11 / 12 / 10 | 按键 0 |
| Bread Compact | 41 / 42 | 13 / 11 / 12 / 10 | 128×32 OLED、BOOT 按键、WS2812 灯、I²S 录放 |
| DNESP32S3 | 41 / 42 | 13 / 11 / 12 / 2 | SD 总线 |
| DNESP32S3 BOX | 48 / 45 | 15 / 16 / 7 / 17 | 蓝灯 4 |
| DNESP32S3 BOX2 | 48 / 47 | 18 / 16 / 17 / 15 | 按键 0 |
| StickS3 | 47 / 48 | 13 / 39 / 40 / 41 | 按键 11、12，屏幕只写，MISO 为外接默认值 |
| XIAO Sense | 5 / 6 | 8 / 9 / 7 / 21 | 上游 LED 与 SD CS 均为 21，使用 SD 时勿同时驱动 LED |
| XINGZHI_ESP32S3_CUBE_096 | 41 / 42 | 13 / 11 / 12 / 10 | 星智 Cube 0.96，OLED 地址 0x3C，按键 0 |
| WAVESHARE_ESP32S3_AMOLED_18 | 15 / 14 | 3 / 1 / 2 / EXIO7 | 屏幕使用 SPI2_HOST，默认 SPI 使用 SPI3_HOST，SD 片选由应用通过 TCA9554 控制，触摸地址 0x38，按键 0 |
| XTEINK_X4_PRO | 39 / 38 | 无 / 11 / 12 / 13 | 仅写电子纸总线，左键 0、右键 7、电源键 3 |

X4 Pro 使用 16 MB Flash、8 MB OPI PSRAM 和 UART0。[板级头文件](../variants/XTEINK_X4_PRO/pins_arduino.h) 还提供触摸、前光、SD 和电源控制引脚。MISO 和 A0～A2 设为 0xFF，避免把按键或电源引脚当作可用接口。应用需自行控制外设供电并初始化驱动。仅写总线不适用 SPI 回环测试。

## S3 的 PSRAM 和串口

通用 esp32s3 支持 18 种组合。Flash 可选 4、8、16 MB，PSRAM 可选 Octal (OPI)、Quad (QSPI)、Disabled，Serial 可选 UART0、USB Serial/JTAG。默认配置为 16 MB、OPI、UART0。请按照模组规格选择存储和接线方式。烧录时仍需选择正确的物理端口。

Serial 菜单只选择草图的 `Serial` 收发端口，命令行参数仍为 `USBMode=uart` 或 `USBMode=usb`。SDK 主控制台固定使用 UART0，USB Serial/JTAG 为辅助输出。选择 USB 时，Arduino 直接使用芯片内置的 USB Serial/JTAG 驱动。重复调用 `Serial.begin()` 会复用会话，`Serial.end()` 清空 Arduino 接收缓冲区并释放互斥锁，共享驱动保留。切换端口后请重新编译。

具体 S3 板型固定 OPI。星智和微雪使用 USB Serial/JTAG，其他具体 S3 板型使用 UART0。星智对应上游目录 XINGZHI_ESP32S3_CUDE_0.96_OLED_WIFI，微雪对应 WAVESHARE_ESP32S3_Touch_AMOLED_1.8。短 ID 便于在 Arduino 宏和 ESP 应用描述符中使用。

```sh
arduino-cli compile -b tuya_open:tuya_open:esp32s3:FlashSize=8M,PSRAM=qspi,USBMode=usb libraries/TuyaIoT/examples/quickStart
arduino-cli compile -b tuya_open:tuya_open:esp32s3:FlashSize=4M,PSRAM=none,USBMode=uart libraries/WiFi/examples/WiFiScan
arduino-cli compile -b tuya_open:tuya_open:WAVESHARE_ESP32S3_AMOLED_18 libraries/Peripherals/examples/BoardCheck
```

## T3 LCD DevKit

选择 `T3_LCD_DEVKIT` 后，`Wire` 使用触摸总线 SDA 13、SCL 12。240×240 屏幕的 SPI 时钟、数据和片选分别为 14、16 和 40。DC 为 15，复位为 17，背光为 32。该板没有配置通用 LED 和按键，避免自检程序驱动背光。屏幕和触摸控制器需由应用初始化。详见[板级头文件](../variants/T3_LCD_DEVKIT/pins_arduino.h)。

## T5AI 新板型与外设验收

| ID | LED | 按键 | 说明 |
| --- | --- | --- | --- |
| TUYA_T5AI_EVB | GPIO8 高有效 | GPIO4、12 | 主按键用 GPIO4 |
| ATK_T5AI_MINI_BOARD | GPIO18 低有效 | GPIO12 | 触摸接口 SDA 15、SCL 13 |
| T5AI_MINI | 无 | 无 | 按上游基础板配置，未启用扩展屏 |
| T5AI_MODULE | 无 | 无 | 外接器件需指定接线 |
| LCKFB_T5AI_TOUCH | 无 | 7 | I²C1，SDA 43、SCL 42，触摸中断 45，复位 46 |
| NICEMCU_T5_0_96ISP | 无 | 8 | I²C0，SDA 43、SCL 42，屏幕背光 25 |
| NICEMCU_T5_2_8ISP | 无 | 8 | I²C1，SDA 21、SCL 20，屏幕背光 9 |
| NICEMCU_T5_DEV | 无 | 0 | 可按上游接线外接 I²S 麦克风和功放 |
| T5AI_MOJI_1_28 | 18 高有效 | 17 | 屏幕背光 9 |
| T5AI_OTTO | 无 | 无 | 屏幕扩展接口背光 5，极性由面板决定 |
| TUYA_T5AI_DESKTOP_ROBOT | 无 | 28 | 电源保持 4，电源键 3，外设电源 5 |
| TUYA_T5AI_DOG | 9 高有效 | 5 | 屏幕电源 19，背光 14 |
| TUYA_T5AI_EINK_NFC | 9 高有效 | 24 确认 | 上、下、返回、左、右分别为 22、23、25、26、28 |
| TUYA_T5AI_PIXEL | 47 高有效 | 44 确认 | A、B 键为 45、46，蜂鸣器 33 |
| TUYA_T5AI_POCKET | 28 高有效 | 17 | 其余按键 18、19、26，摇杆 9 |
| WAVESHARE_T5AI_TOUCH_AMOLED_1_75 | 无 | 12 | 电源保持 19，电源键 18，触摸复位 42 |
| ZECTRIX_T5AI_NOTE_4 | 34 低有效 | 43 确认 | V1.1，翻页键 12、24，电源保持 44。GPIO21 是充电信号，默认关闭 Wire |

每块板的引脚都在自己的 `pins_arduino.h` 中配置，参见 [LCKFB_T5AI_TOUCH](../variants/LCKFB_T5AI_TOUCH/pins_arduino.h)。表内按键低有效，主按键使用 `BUTTON_BUILTIN`。电源保持脚在 `setup()` 前直接输出高电平，其他电源域由应用按需启用。未单列的型号沿用 T5 的 I²C0 和 SDA 21、SCL 20。Zectrix 外接 I²C 时需调用 `Wire.begin(sda, scl, frequency)` 指定可用引脚。

板级常量使用 `TUYA_…_PIN` 命名，例如 `TUYA_SPEAKER_EN_PIN`、`TUYA_LCD_CS_PIN` 和 `TUYA_EPD_BUSY_PIN`。这些常量用于应用选择对应驱动及接线。T5 的默认 SPI 总线保持不变，使用屏幕或 SD 前须确认引脚复用。当前未提供这些新板的整机 AI、显示、触摸或运动控制驱动。

T5AI 板型共用 T5 SDK，各自的 variant 定义引脚和板级初始化。SDK 中编译的音频、摄像头和显示驱动仍是原 T5 配置。下方的扩展板配置只适用于 TUYA_T5AI_BOARD。示例按 LED_BUILTIN 和 BUTTON_BUILTIN 取引脚，外接灯和按键可在草图中指定自己的 GPIO。

[BoardCheck](../libraries/Peripherals/examples/BoardCheck/BoardCheck.ino) 供串口和外设自检。串口监视器使用 115200，检查板名、灯和按键。星智应显示黑白棋盘，微雪应显示彩条并在触摸时打印坐标。微雪的 SD 片选为扩展 IO，不能直接用 GPIO0 代替。屏幕测试由该示例显式初始化，应用可按需参考。

没有直连 LED 的板型用 0xFF 表示不可用。可寻址 RGB 灯需要对应协议，普通 digitalWrite 不能控制颜色。核心不会自动初始化 PMIC、屏幕、摄像头、音频、离线语音模型或扩展 IO。C2 依照上游 TKL_Kconfig 为 Wi-Fi 保留堆空间，未链接蓝牙。ESP 分区菜单用于设置 Flash 和 OTA 布局，不会自动挂载文件系统。

暂未加入的 ESP 目标包括依赖协处理器的 P4-C6 和 XTEINK_X4 普通版。普通版的 GPIO20、21 用于充电检测与电子纸片选，不能直接共用当前 C3 的 UART0 配置。T2、T3、T5、TUYA_T5AI_BOARD、TUYA_T5AI_CORE、XH_WB5E 和 LN882H 保留原入口。

## 用户配置入口

| 需要调整的内容 | 在哪里改 |
|---|---|
| ESP32 Flash 容量、S3 PSRAM 总线及控制台 | Arduino IDE 的工具菜单，具体板型使用固定值 |
| 产品 PID、版本、T5 的 AI 界面和资源、T5AI Board 可更换的扩展板 | 草图目录下的 `appConfig.json` |
| 板载芯片引脚、屏幕上电和复位、内部音频编码 | 由板级代码和框架处理，无需用户配置 |

打开打包版的 BoardCheck、T5AI_Expansion、Camera2Display、Camera2SDcard、06_AI_TuyaUI、07_Resources、YourChatBot 或带配置文件的物联网示例，查看 `TuyaOptions.h` 说明页。先将示例另存为自己的草图，确认同目录保留了 `appConfig.json`。若没有此文件可手动新建。说明页仅供查阅，编辑它不会修改配置。打开详细编译输出可核对配置摘要。PID 仅显示是否由 JSON 提供。

源码用户可运行 `python3 tools/sketch_version/options.py` 查看参数。支持 JSON Schema 的编辑器可将 [appConfig.schema.json](appConfig.schema.json) 关联到 `appConfig.json`。例如把补全文件复制到草图目录，在配置文件最外层加入 `"$schema": "./appConfig.schema.json"`。编辑器提供候选值，构建时进一步核对板型、所装 SDK 及语言和字体的依赖关系。

### ESP32-S3 板载外设

面包板、星智 Cube 和微雪 AMOLED 均提供 `TuyaBoardDisplay.h`。按需打开设备，未使用显示屏的草图不会主动占用 I²C、SPI 或复位引脚。参考 [BoardCheck](../libraries/Peripherals/examples/BoardCheck/BoardCheck.ino)。

```cpp
#include <Wire.h>
#include <TuyaBoardDisplay.h>

void setup() {
    if (!TuyaBoardDisplay::begin()) return;
    // Draw using the board's page or row API.
}
void loop() {}
```

面包板和星智调用 `drawPage(page, pixels)`，每页是 128 个字节，对应垂直相邻的 8 个像素行。微雪调用 `drawRow(y, pixels)`，每行是 368 个 RGB565 像素，触摸用 `readTouch(x, y)`。上述函数都在 `TuyaBoardDisplay` 命名空间中。使用单个应用任务访问显示接口。

板级能力来自 [variants/capabilities.json](../variants/capabilities.json) 和各 variant 的引脚。草图引入 `Arduino.h` 后，可用 `#if TUYA_BOARD_HAS_DISPLAY` 等条件选择外设代码。DISPLAY、TOUCH、AUDIO 对应 BoardCheck 可调用的 Arduino 板级接口，PCM_CHAT 表示板级音频和显示已经适配 Arduino 对话示例。LED、BUTTON 取决于默认引脚。I2C、SPI_LOOPBACK 描述默认总线能否参与自检，回环还需要现场接线。

#### ESP32S3_BREAD_COMPACT_WIFI 面包板

在开发板菜单选择 `ESP32S3_BREAD_COMPACT_WIFI`。该[独立 variant](../variants/ESP32S3_BREAD_COMPACT_WIFI) 沿用 TuyaOpen 同名板和 `your_chat_bot` 的 128×32 OLED 配置，固定使用 16 MB Flash、OPI PSRAM 和 UART0。[板级注册](../variants/ESP32S3_BREAD_COMPACT_WIFI/board.c) 从本板引脚定义读取按键、RGB 和 OLED 参数。音频沿用 TuyaOpen TKL 固定的 I²S 接线，单独修改引脚宏无法改变 TKL 的接线。

| 外设 | GPIO 与接线 | Arduino 调用 |
| --- | --- | --- |
| SSD1306 OLED | SDA 41、SCL 42、地址 0x3C | `TuyaBoardDisplay::begin()` 后调用 `drawPage`，页号为 0 至 3 |
| BOOT 按键 | GPIO0，内部上拉，按下为低 | `pinMode(BUTTON_BUILTIN, INPUT_PULLUP)` 和 `digitalRead(BUTTON_BUILTIN)` |
| WS2812 | GPIO48，1 颗 | `digitalWrite(LED_BUILTIN, HIGH)` 亮红灯，LOW 熄灭。自定义颜色用 `boardRgbWrite(r, g, b)`，各通道范围为 0 至 255 |
| I²S 麦克风 | BCLK 5、WS 4、数据输入 6，左声道 | `TuyaBoardAudio::read(samples, count)` |
| I²S 扬声器 | BCLK 15、WS 16、数据输出 7 | `TuyaBoardAudio::write(samples, count)` |

打开 **AIcomponents → YourChatBot**，按示例配置产品和设备授权。选择此板型会使用 BOOT 控制录音。面包板和通用 S3 共用含有 PCM 对话组件的 OPI SDK。面包板的硬件注册代码和 OLED 配置随该板型编译，普通 IoT 示例不会链接未使用的对话驱动。

音频使用 `#include <TuyaBoardAudio.h>`。在单个任务中调用 `TuyaBoardAudio::begin()`，成功后可读写 16 kHz、单声道、有符号 16 位 PCM。缓冲区类型为 `int16_t[]`，长度和返回值均按采样点计。播放完成后给 DMA 留出约 60 ms，再调用 `TuyaBoardAudio::end()` 释放两路 I²S。

打开 **Peripherals → BoardCheck**，串口设为 115200。正常时屏幕显示四行棋盘格，红灯闪烁。启动后短按 BOOT 并立即说话，示例会录制半秒并降低音量回放，同时打印麦克风峰值。录音只在内存中处理。串口可以检查数据传输，实际画面和音量需要现场确认。


## Flash 与双槽 OTA

在 Arduino IDE 中按实际 Flash 容量选择 **工具 → Flash Size / TuyaOpen OTA Layout**。通用 ESP32、C3、C6、S3 可以选 4、8、16 MB，C2 固定 4 MB。通用 S3 的 PSRAM 可选 OPI、QSPI 或关闭，控制台可选 UART0 或 USB Serial/JTAG。PSRAM 菜单选择总线方式，容量由芯片初始化时识别。具名板按板型固定，只有与实际模组相符时才使用。容量与 PSRAM 模式相互独立。不能通过选大容量给小 Flash 扩容。CLI 示例在仓库根目录执行。

```sh
arduino-cli compile --fqbn tuya_open:tuya_open:esp32c3:FlashSize=8M libraries/TuyaIoT/examples/quickStart
arduino-cli compile --fqbn tuya_open:tuya_open:SEEED_ESP32S3_XIAO_SENSE libraries/WiFi/examples/WiFiScan
```

| Flash | 单个 OTA 槽 | OTA_0 / OTA_1 起始偏移 | tuya 数据区起点 |
| --- | ---: | --- | --- |
| 4 MB | 1,572,864 B | 0x10000 / 0x190000 | 0x3B0000 |
| 8 MB | 3,538,944 B | 0x10000 / 0x370000 | 0x7C0000 |
| 16 MB | 7,733,248 B | 0x10000 / 0x770000 | 0xFC0000 |

表格供核对。实际打包由 SDK CSV 和构建生成的 flasher_args.json 决定。编译期可读 `TUYA_FLASH_MB` 和 `TUYA_OTA_SLOT_BYTES`。BoardCheck 输出所选布局和单槽上限。预构建检查双 OTA 槽、OTA 数据区和 TuyaOpen 按名称查找的 `tuya` 数据区，缺失、重复或过小时停止。同一硬件配置的不同 Flash 容量共享预编译库。S3 的每种 PSRAM 与控制台组合都使用独立构建的 SDK。菜单切换分区表、上层 sdkconfig 宏、应用头和启动头，打包器按两槽中较小的容量做越界检查。合并镜像后再校验两个镜像头的容量、分区表、板名和固件版本。更改 PSRAM 模式、时钟或控制台等编译期配置需要独立 SDK。

### ESP 串口上传与数据保留

ESP32、C2、C3、C6 和 S3 共用 vendor-esp32 0.0.12 的 `tyutool_cli` 写入固件。Arduino 会自动选择对应的工具，无需手动安装。请同时更新核心与 vendor 包。每次生成 `*_QIO.bin` 时，构建目录会写入同名 JSON，记录板型、芯片、Flash、S3 的 PSRAM 与控制台以及完整镜像的 SHA-256。单独调用 Arduino CLI 上传时请保留这两个文件，选择与编译时一致的板卡和存储配置。缺少清单、文件损坏或配置变更时请重新编译。

esptool 负责构建镜像及上传前的只读检查。TyuTool 负责两种模式的写入和写后校验。写入失败直接报错，不切换工具、不自动重试。

**第一次写入、变更分区或更换不兼容的启动程序前，先备份设备数据和授权。** 两种上传方式均先调用随包工具的 `flash_id` 探测物理容量，无法确认或设备小于所选布局时停止写入。允许大容量芯片沿用较小的分区表，额外容量不会自动使用。Arduino IDE 的 Upload Mode 提供两个选项。

- 默认 Application only（`UploadMode=app`）。仅读取启动区、分区表及 OTA 选择记录，核对引导头、目标芯片、容量、分区表和 OTA 状态。双槽均为空白记录时写 OTA_0，否则写入由有效记录选定的槽。读取失败、分区不符、校验异常或更新待确认时停止，绝不自动改为全量写入。保留 NVS、OTA 状态、另一应用槽和数据分区。直接更新选中槽时不可断电，这个操作不提供 OTA 的断电回滚保证。
- 手动选择 Full image（`UploadMode=full`）。从 0x0 写完整 QIO 文件，覆盖镜像范围内的 NVS、OTA 状态和旧程序。新设备或布局变更时使用，完成后请切回 Application only。QIO 是仓库文件命名，Flash 电气模式取自 SDK。

导出的完整 QIO 与 UA/UG 保持原命名。远端 OTA 应使用对应布局的应用镜像，不能借此迁移分区表。

## 应用层 PID 与版本

在草图目录放置 `appConfig.json`，替换示例 PID。PID 可省略，示例用 #ifndef 提供自己的默认值。不要提交设备密钥。

```json
{
  "TUYA_PRODUCT_ID": "your_product_id",
  "PROJECT_VERSION": "2.1.0"
}
```

在草图中调用 `TuyaIoT.begin(TUYA_PRODUCT_ID, PROJECT_VERSION);`。版本须为三段数字字符串，默认 1.0.0。预构建把配置写入每次编译的参数文件，删除 JSON 再编译也会恢复默认值。请勿在草图重复定义已由 JSON 提供的宏。ESP 应用描述符和导出文件名均使用这个版本，描述符项目名使用 Arduino 板名。

## TUYA_T5AI_BOARD 扩展屏、触摸和摄像头

适用于 T5AI Board V1.0.2 和 `vendor-T5 0.0.14`。在 Arduino IDE 选择 `TUYA_T5AI_BOARD`，打开 [T5AI_Expansion](../libraries/Peripherals/examples/T5AI_Expansion/T5AI_Expansion.ino)。在草图同目录的 [appConfig.json](../libraries/Peripherals/examples/T5AI_Expansion/appConfig.json) 中配置已连接的模块，然后重新编译。已有 `defines`、`resources`、PID 或版本号时，把 `hardware` 加到同一个 JSON 对象。其他板型的引脚和扩展接口不同，指定这组参数会在预构建时被拒绝。

```json
{
  "hardware": {
    "display": "ili9488",
    "touch": true,
    "camera": "gc2145"
  }
}
```

| `hardware.display` | 扩展板和接口 | 默认触摸 |
|---|---|---|
| `ili9488`（默认） | 35565，3.5 英寸，RGB565，竖屏 320×480 | GT1151，可设 `touch: false` |
| `st7735s` | 单眼 128×128，SPI2，CS/DC/RST 为 GPIO23/7/6 | 关闭 |
| `dual-st7735s` | 双眼，第二屏 SPI3，CS/DC/RST 为 GPIO3/5/45，两屏共用 GPIO25 背光 | 关闭 |
| `ssd1306` | 0.96 英寸 128×64 单色 OLED，I²C0 | 关闭 |
| `none` | 无屏，可单独使用摄像头 | 关闭 |

- 只在 `ili9488` 上允许 `touch: true`。切换屏幕时建议省略 `touch`，让构建脚本采用表中的默认值。
- `hardware.camera` 独立选择。`"gc2145"` 或 `true` 启用默认 DVP 摄像头，`"none"` 或 `false` 关闭。GC2145 使用 24 MHz 时钟、GPIO51 复位，和 GT1151 共用 I²C0 的 SCL 13、SDA 15。`"ov2640"` 是沿用这组接线的实验选项，需自行核对模组引脚、电源和时序。当前 vendor 未提供 UVC 摄像头所需的注册实现。
- 使用 OLED 时自动选择 `BOT_UI_OLED`，也可指定 `BOT_UI_USER` 自绘。无屏时请移除 `defines.TUYA_AI_UI`。双眼建议分别绘制，内置 UI 只使用主屏，不会自动复制到第二屏。128×128 小屏需自行适配布局。
- 构建脚本向草图、Arduino 库和板级代码传递 `TUYA_DISPLAY_COUNT`（0、1、2）、`TUYA_HAS_TOUCH` 和 `TUYA_HAS_CAMERA`（0、1），据此注册和链接驱动。不要用预编译 SDK 的 Kconfig 值判断草图选择。更换扩展板无需重新构建 vendor。

### 离线自检

```sh
arduino-cli compile -b tuya_open:tuya_open:TUYA_T5AI_BOARD libraries/Peripherals/examples/T5AI_Expansion
```

烧录后打开 115200 波特率串口。确认屏幕数量和分辨率，观察每秒黑白交替，双屏应同时显示相反颜色。按下 GT1151 时查看 `Touch x, y`，启用摄像头时查看 `JPEG bytes`。示例不联网，不上传图像。若只有双眼扩展板，可用 `{"hardware":{"display":"dual-st7735s","camera":false}}`。若只接摄像头，可用 `{"hardware":{"display":"none","camera":"gc2145"}}`。

自绘时先调用 `board_register_hardware()`，再对不同的 `Display` 对象调用 `begin(0)` 和 `begin(1)`。`begin()` 默认打开主屏。需要触摸输入时调用 `beginTouch()`，再用 `readTouch(x, y)` 读取第一个触点的原生坐标。使用 LVGL 时让 UI 自己处理触摸，避免重复读取同一设备。

`Camera::getFrame()` 返回 `OPRT_OK` 表示成功，超时参数为 0 时立即返回。帧由库管理，在同一数据流下次成功取帧或 `end()` 前有效。异步保存需自行复制。原始帧与编码帧分别缓存，双流会占用更多 PSRAM。只需拍照时选择 JPEG。`Camera2SDcard` 和 `YourChatBot` 在无屏、OLED 和双眼配置下跳过预览。`YourChatBot` 仅在摄像头初始化成功后注册拍照工具。

上板验收可运行 [CameraRestart](../libraries/Camera/examples/CameraRestart/CameraRestart.ino)，以 115200 波特率查看串口。示例交替使用 YUV422 和 JPEG，每轮打开、取帧并关闭摄像头，连续完成 100 轮后打印 `Camera restart check passed`。

使用配套的 `vendor-T5 0.0.14` 时，`camera.end()` 先断开当前会话，再停止 DVP 采集，等待原始帧和编码帧处理完毕后释放帧池。关闭前应让其他任务停止使用已借出的帧指针。等待取帧的旧调用会返回 `OPRT_COM_ERROR`。关闭成功后可以用不同的分辨率或编码格式重新 `begin()`。若 `begin()` 失败且驱动回滚未完成，`end()` 会重试清理。请检查返回值，下一次 `begin()` 也会先重试清理。

`end()` 返回 `OPRT_OK` 表示关闭成功。若底层停机失败或队列等待超过 1 秒，仍在使用的驱动内存会保留，请重试 `end()`。下次 `begin()` 也会先尝试完成关闭。没有独立电源控制脚的板型只停止采集和时钟。两条 SDK 工作线程和同步锁会复用。

发布检查使用 `tools/ci/check_t5_ui.py` 在同一构建目录切换组合，核对固件中的驱动注册符号及第二屏名称。编译和链接检查无法验证实物排线、背光、触摸方向、摄像头成像或存卡结果，接板时请按上面的步骤复核。

## T5AI 内置界面的选择

使用本分支配套的核心与 `vendor-T5 0.0.14`。在草图的 `appConfig.json` 中加入以下字段。没有配置时沿用微信风格界面。

```json
{
  "defines": {
    "TUYA_AI_UI": "BOT_UI_CHATBOT"
  }
}
```

| 宏值 | 界面 | 实现来源 |
|---|---|---|
| `BOT_UI_WECHAT` | 微信风格，默认 | 基包中的 `libtuyaos.a` |
| `BOT_UI_CHATBOT` | Chatbot | `libtuya_ui_chatbot.a` |
| `BOT_UI_OLED` | OLED 128×64 布局 | `libtuya_ui_oled.a` |
| `BOT_UI_USER` | 自绘 LVGL，不链接内置布局 | Arduino 的 TuyaUI 封装 |

完成板级注册后，通过 `TuyaAI.UI.begin()` 初始化所选界面。单独指定 OLED 布局会保留原有物理驱动，连接 SSD1306 时请设置 `hardware.display`。自绘界面可参考 06_AI_TuyaUI，同时在配置中选择 `BOT_UI_USER` 以裁掉内置布局。传入与编译配置不同的内置界面会返回 `OPRT_NOT_SUPPORTED`。

选择在草图构建时生效。预构建脚本从 vendor 的 `capabilities.json` 校验选项，向所有相关编译单元传递同一个宏，并将选中的库加入链接响应文件。只在 .ino 顶部写 #define 无法同步修改独立编译的库。用户无需编辑 SDK 头文件或重新打包。当前只开放 `TUYA_AI_UI`，在 `defines` 中传入其他宏会报错。AI 语音上报固定使用 Opus，云端下发音频仍由原有播放器处理。

## T5AI 多语言、字体和提示音

试点使用 `TUYA_T5AI_BOARD`、35565 LCD 扩展板和扬声器。安装本分支配套核心与 `vendor-T5 0.0.14`，打开 [07_Resources](../libraries/AIcomponents/examples/07_Resources/07_Resources.ino)，保留同目录的 [appConfig.json](../libraries/AIcomponents/examples/07_Resources/appConfig.json)。无需云端授权即可进行这个本地演示。

```json
{
  "defines": { "TUYA_AI_UI": "BOT_UI_CHATBOT" },
  "resources": {
    "languages": ["zh-CN", "en-US"],
    "defaultLanguage": "zh-CN",
    "fonts": ["puhui_14_1", "puhui_18_2"],
    "defaultFont": "puhui_18_2",
    "audio": ["zh-CN", "en-US"]
  }
}
```

`resources` 可与 PID、版本并存。省略整个字段时，原有工程沿用 SDK 默认实现。启用后，草图编译时选择允许链接的资源，运行时可在已选范围内切换。修改列表需要重新编译草图，保持同一份 vendor 包。

| 字段 | 允许的值与默认行为 |
|---|---|
| languages | 从 `zh-CN`、`en-US` 中选择至少一项。省略时只选中文 |
| fonts | 从 `puhui_14_1`、`puhui_16_2`、`puhui_16_4`、`puhui_18_2`、`puhui_20_2`、`puhui_20_4`、`puhui_30_4` 中选择至少一项。省略时只选 `puhui_18_2` |
| defaultLanguage、defaultFont | 必须在相应列表内，省略时取该列表首项 |
| audio | languages 的子集，省略时与 languages 相同。空数组关闭内置提示音，当前语言无音频时 `playAlert` 返回 `OPRT_NOT_SUPPORTED` |

在串口监视器使用 115200 波特率。输入 `e` 或 `z` 检查英文或中文状态及对话模式，输入 `s` 或 `l` 切换字号，输入 `p` 试听当前语言，输入 `w` 保存。重启后检查恢复结果。切换时一并检查图标、换行、长文本和历史消息。各板型共用 T5 包，屏幕与音频依赖具体板型的硬件注册。

在应用中包含 `<TuyaResources.h>`。在 KV 初始化后、UI 初始化前调用 `TuyaResources.begin()`，仅成功恢复完整偏好时返回 true。无记录或旧选择不再可用时保留当前设置。调用 `setLanguage("en-US")` 或 `setTextFont("puhui_14_1")` 失败时返回 false 并保留原值。按需调用 `save()` 写入 KV 的 `arduino.ai.ui`。请从应用任务切换，避免持有 LVGL 锁时调用。字体更新由 LVGL 定时器处理。

切换语言时会向内置 UI 重新发送状态和对话模式，显示内容取决于该界面实现的回调（OLED 未实现对话模式回调），下次播放提示音时使用新语言。`TuyaAI.getLanguageCode()` 返回当前语言。自定义界面可通过 `TuyaResources.text("STANDBY")` 读取词条并自行刷新，未知键原样返回。完整键名见 vendor 下的 `resources/resources.json`。启动首帧仍可能短暂出现 SDK 原文。聊天记录、云端语种、其他界面的硬编码文案与字库字形覆盖范围不随切换自动改变。

完整聊天应用可将示例配置复制到 `YourChatBot` 目录。字体与语音会占用应用 Flash，扩展功能多时建议先保留两种语言和单个 `puhui_18_2` 字体。不要把七套字库全部加入同一固件。若链接器提示 FLASH 越界，先减少字体或音频，并核对最终映像。

### 仅用于打包的 T5 SDK 构建目标

在仓库根目录使用 Python 3.12 或更新版本运行 `python3 tools/ci/package_release.py --version 1.4.3 --target t5 --output output`，版本号仅作示例。该目标在 [sdk_targets/t5.py](ci/packager/sdk_targets/t5.py) 维护，由 `package-config.json` 中的 `sdkTarget` 指定。构建脚本和 CI 工作目录不随 Arduino 核心或 vendor 分发。用户只需安装编译结果。

自 vendor-T5 0.0.12 起，公共归档入口清除 `tuya_kconfig.h` 中的示例 PID、版本和项目名，再扫描压缩包内的头文件和参数文件，检查是否残留 PID 或版本定义。检测到旧产品 ID 时还会在静态库中查找对应的以零结尾的明文。T2 1.0.3、T3 0.0.5 和 LN882H 0.0.3 使用同一套清理与检查。构建时按 binaryBase 校验原始 SDK 的 SHA-256，保留平台二进制接口。离线构建可将 TUYA_VENDOR_CACHE 指向包含三个原始压缩包的目录。

基础包的 C 版 MCP 设备信息工具原先内置了示例固件版本。打包时用同一 ABI 对应的锁定源码替换 `libtuyaos.a` 中的 `ai_mcp_tools.c.o`，保留原有的 C API。板名和版本改为链接 Arduino Core 提供的符号。发布检查会强制链接 `ai_mcp_init()`，核对两个符号和草图版本。离线构建可将 `TUYA_T5_MCP_SRC` 指向锁定提交的 `ai_mcp_tools.c`。

构建目标复用锁定的 0.0.9 平台静态库与链接脚本。它校验 UI 回调头文件和音频配置，使用 Arm GNU 10.3.1 对照这一套头文件编译两个新增的 UI 库。在 TuyaOpen 的 `40159c96` 版本中，UI 接口与基包一致。CI 在临时副本加入显示初始化失败保护，检查三种界面的注册符号后生成能力清单。字典与提示音来自 `4ce8dd9`。远程输入均按 SHA-256 校验。升级 SDK 时需同步核对 UI 接口、布局、字体和编码配置。

Linux x86-64 默认自动下载构建工具和输入。离线打包可指定下列环境变量。

| 变量 | 本地路径 |
|---|---|
| `TUYA_T5_BASE` | 原始 vendor-T5 0.0.9 tar.bz2 |
| `TUYA_T5_TOOLCHAIN` | 含 arm-none-eabi-gcc、ar 和 nm 的工具链 bin 目录 |
| `TUYA_T5_UI_SRC` | TuyaOpen `40159c96` 的 `apps/tuya.ai/ai_components/ai_ui/src` |
| `TUYA_T5_CAMERA_SRC` | 同一提交的 `src/peripherals/camera/tdl_camera/src/tdl_camera_manage.c` 与 `src/peripherals/camera/tdd_camera/src/dvp/tdd_camera_dvp.c` 放在同一个目录 |
| `TUYA_T5_ASSETS` | TuyaOpen `4ce8dd9` 的 `src/components/ai/assets` |

启用资源时仅在该次草图链接中包装 `ai_ui_get_text_font` 和 `ai_audio_player_alert`。双语音频使用 T5.ld 已有的 `.ts2.rodata.*` 区放置两段开机提示音，减少 64 KiB 对齐造成的空间浪费。升级基包时需重新核对字体符号、提示音枚举顺序和链接布局，并重新跑完整聊天应用回归。

## 新增开发板

Arduino IDE 在“工具 → 开发板”中选择板型。例如选择 `LCKFB_T5AI_TOUCH`，编译器就会使用 [variants/LCKFB_T5AI_TOUCH](../variants/LCKFB_T5AI_TOUCH) 下的引脚和初始化代码。草图可直接使用 `BUTTON_BUILTIN`、`SDA`、`SCL` 等定义，无需额外指定板型宏。

1. 在 [package-config.json](ci/package-config.json) 中登记板型 ID。T3 和 T5 在 `boardAliases` 列表追加 ID。ESP 在 `fixedBoards` 指定容量，S3 USB 板同时加入 `usbBoards`。
2. 创建同名的 `variants/<板型 ID>/`，在 `pins_arduino.h` 配置引脚，并在该目录放置板级初始化和专用外设驱动。可参考同芯片的板型，复用 `t3_common`、`t5_common` 或 `esp_common` 中的公共实现。核对电源、PSRAM、串口和 Flash 容量。
3. 提供 `board_com_api.h` 和 `board_register_hardware()`。需要向 TuyaOpen 注册驱动的板型可参考 [S3 面包板](../variants/ESP32S3_BREAD_COMPACT_WIFI/board.c)。由草图自行初始化外设的板型可引入 [默认实现](../variants/common/board.inc)，调用它会直接返回成功，不操作 GPIO。只在需要使用已注册设备的示例中调用注册函数。
4. 按实际支持的功能更新 [capabilities.json](../variants/capabilities.json)。执行 `python3 script/make_boards.py` 生成 `boards.txt`，确认 `<板型 ID>.build.variant` 与目录名一致，连同板级文件一起提交。

## 打包与回归

1. 在仓库根目录执行 `git submodule update --init --recursive`。修改 `tools/ci/package-config.json` 后执行 `python3 script/make_boards.py`，一并提交 `boards.txt`。新增芯片还需独立 config、工具链及 vendor 版本。
2. 在 Linux 上运行 `tools/ci/pack.sh 1.3.0 release`，示例版本仅用于本地。release 输出核心、九个 vendor 包（T2、T3、T5、LN882H 与五个 ESP 目标）和合并清单。单独调试可把 release 改为 esp32c3 等目标。每次运行会重写 manifest.json，SDK 克隆目录只用于构建缓存，请勿存放开发改动。
3. ESP 编译源固定到 TuyaOpen 9da4e634，ESP32 平台 2f959eac，ESP-IDF v5.4。两套工具链的文件名、大小和 SHA-256 来自该 IDF 的 tools/tools.json。每个平台从 Ninja 链接参数收集库和链接脚本，移除演示应用库，最后统一清理 tuya_kconfig.h 中的应用宏。所有 ESP 目标共享 vendor-esp32 中的 esptool 和 TyuTool。S3 先通过 prepare-only 下载平台，使用同一份 ChatBot 配置，按三种 PSRAM 模式各构建一次。Flash 布局和 Serial 端口在 Arduino 编译时选择。每次切换前让 ESP-IDF 重新生成配置头。逐份核对 IDF 和 TuyaOpen 配置，打包时只合并内容完全相同的头文件目录和静态库。
4. 本地执行 `python3 -m unittest discover -s tools/ci/tests -v` 和 `python3 tools/ci/compile_matrix.py`。发布流水线在同一标签打包，基于全局索引生成测试索引，检查历史条目、工具链及归档元数据。Windows 作业安装指定版本后编译通用板示例、额外容量、S3 的 18 种组合以及具体 ESP 板型的 IoT、SPI、Wire 示例。T5 系列检查所有示例，TUYA_T5AI_BOARD 额外复用同一构建目录编译微信和 Chatbot 两种双语双字体 YourChatBot，另编译 OLED 布局并检查各自的 ELF 注册函数。所有编译通过后才更新全局索引。仓库根目录的 package.json 与 package_cn.json 是历史文件。
5. 上板验收还需独立验证启动日志、引脚、联网、授权、双槽 OTA 和断电恢复。构建通过不能替代这些结果。

### ESP 文件系统限制

ESP32 0.0.12、C2/C3/C6 0.0.2 在打包时启用 ESP-IDF 的 VFS I/O 和目录支持。S3 沿用已有配置。五个目标都会检查生成的 sdkconfig.h，并确认 libvfs.a 提供 `mkdir`、`opendir`、`readdir`、`closedir`。请同步更新核心和 Vendor，无需在草图定义 SDK 宏。目录操作需要已经注册并挂载的文件系统，仍需在目标板上验证介质、挂载路径及实际读写。

### 维护 ESP 烧录工具

发布 CI 从 [TyuTool v3.2.10](https://github.com/tuya/tyutool/tree/v3.2.10) 的固定提交构建 `tyutool_cli`。本仓库的 [补丁](ci/tyutool/arduino.patch) 注册 ESP32-C2，使用底层的 `Chip::Esp32c2`，并启用 ESP 写后校验。其余芯片沿用原有的 tyutool 工具依赖和命令行。升级 TyuTool 时应检查上游的 C2 支持并复核补丁。

发布 CI 按全局索引复用同名同版本 Vendor。修改 Vendor 内容需要在 `tools/ci/package-config.json` 提升对应版本。仅修改核心、示例或 variants 时可只发布核心。每次发布使用新的核心版本。Windows 使用待发布归档安装并编译，全部通过后才上传相同的归档。CI 会复核清单、文件大小、SHA-256 和历史索引，拒绝覆盖内容不同的同名附件。

本地在 Linux x86_64 打包 vendor-esp32 时，需要 Git、Rust stable 和 Cargo。未设置 `TYUTOOL_BUNDLE` 时只构建当前 Linux 主机的烧录工具，产物仅供本地测试。跨平台分发使用发布 CI，或在 Linux x86_64、Windows x64、macOS Intel 和 Apple Silicon 上分别运行 `python tools/ci/tyutool/build.py uploaders`，合并产物目录后，将 `TYUTOOL_BUNDLE` 设为合并后的 uploaders 绝对路径。发布打包会检查四套工具和许可文件是否齐全。

## Arduino 兼容与发布验证

用户操作见 [TuyaOpen.io Arduino 文档](https://github.com/Tuya-Community/TuyaOpen.io/tree/master/i18n/zh/docusaurus-plugin-content-docs/current/hardware/tuya-t5/develop-with-Arduino)。当前平台为 `tuya_open`，C、C++ 和汇编统一定义 `ARDUINO_ARCH_TUYA_OPEN`、`ARDUINO_TUYA_OPEN` 和 `TUYA_HAS_IOT=1`。旧芯片的小写宏保留，同时提供 `ARDUINO_CHIP_T2`、`ARDUINO_CHIP_T3`、`ARDUINO_CHIP_LN882H`。所有板型都编译基础 IoT 示例。只有完成授权、配网及 DP 往返的实测才能确认云端链路。

- ESP32-C6 的 PWM 可用引脚为 GPIO18、19、22、23。GPIO25、26 留给 Flash，`analogWrite()` 会忽略这两个引脚。
- `analogWrite(pin, value)` 按 0 到 255 缩放，越界会截断。旧应用若按百分比传值，可传 `(percent * 255 + 50) / 100`。
- `micros()` 和 `delayMicroseconds()` 仍只有毫秒粒度，依赖微秒时序的库暂不纳入兼容范围。中断可传 `digitalPinToInterrupt(pin)`，CHANGE 的可用性取决于 GPIO 驱动。未提供跨平台全局中断开关。
- Wire 支持主机，默认引脚使用 `Wire.begin()`。动态选脚可使用 `Wire.begin(sda, scl, 400000)`。LN882H 保留 SDK 固定引脚。重复起始条件取决于底层驱动。发送缓冲溢出后 `endTransmission()` 返回 1，不发送不完整命令。
- 在 ESP 系列上，`SPI.begin()` 将片选交给调用方，适合 BusIO 等自行控制 CS 的库。如果需要核心控制片选，请改用 `SPI.begin(csPin)` 并配对调用 `beginTransaction()` 和 `endTransaction()`。多次传输共用一次片选。
- `SPI.transferBytes(tx, rx, len)` 使用独立的收发缓冲区。仅在返回 true 时读取 rx。LN882H 不提供全双工，此接口返回 false。
- `SPI.transfer(buf, len)` 会把收到的字节写回缓冲区。循环发送同一内容时每次都要准备新的发送数据。LN882H 0.0.3 仅发送。XH WB5E 的默认 SPI 时钟脚未确认，SCK 为 0xFF。微雪 AMOLED 的 SS 为 0xFF，SD 片选需使用扩展 IO。
- TUYA_T5AI_BOARD 与 TUYA_T5AI_CORE 额外提供 Serial1 和 Serial2。使用前核对板载外设和 SDK 日志是否占用串口。Serial.flush() 仍缺少统一的发送完成通知。
- 使用库管理器原版 Adafruit BusIO 1.17.4 和 RTClib 2.1.4 即可。ARM 核心选择 BusIO 的通用 GPIO 路径，无需修改第三方库。使用硬件 SPI 时仍需确认板级引脚和收发能力。

仓库内部测试位于 `tools/ci`，不会进入用户安装包。在仓库内参阅 [测试说明](https://github.com/tuya/arduino-TuyaOpen/tree/main/tools/ci)。
