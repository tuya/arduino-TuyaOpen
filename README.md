# Home

![Spell Check](https://img.shields.io/github/actions/workflow/status/tuya/arduino-tuyaopen/spell-check.yml?style=plastic&label=Spell%20Check)

[English](README.md) | [简体中文](README_zh.md)

# Introduction

arduino-tuyaopen is a open source IoT development framework provided by tuya for the Arduino platform, allowing many Arduino developers to quickly develop IoT devices based on the Tuya cloud platform and realize remote intelligent control of devices.

arduino-tuyaopen is based on [TuyaOpen](https://github.com/tuya/TuyaOpen), which is a cross-chip platform and operating system IoT development framework. It is designed based on the generic Southbound Interface and supports communication protocols such as Bluetooth, Wi-Fi, and Ethernet. It provides the core functions of IoT development, including network configuration, activation, control, and upgrade. It also has strong security compliance capabilities, including device authentication, data encryption, and communication encryption, meeting the data compliance requirements of various countries and regions around the world.

The IoT products developed based on TuyaOpen can use the functions of tuya_cloud_service component to take advantage of the powerful ecosystem provided by TuyaAPP, cloud services, and can interconnect with Power By Tuya devices.

At the same time, TuyaOpen will continue to expand, providing more cloud platform access functions, as well as voice, video, and face recognition functions, and arduino-tuyaopen will also be updated to support more functions.

# Supported chips
This branch provides 41 board entries across T2, T3, T5, LN882H, ESP32, ESP32-C2, ESP32-C3, ESP32-C6 and ESP32-S3.

The packaged BoardCheck, T5AI_Expansion and YourChatBot examples have a `TuyaOptions.h` reference tab. Open **Sketch → Show Sketch Folder** to create or edit `appConfig.json`. See the [editor schema](tools/appConfig.schema.json). Board-specific drivers and wiring are managed by the core.

Install the matching core and vendor packages. Use **Tools → Flash Size / TuyaOpen OTA Layout** on generic boards. Generic ESP32-S3 offers octal, quad or disabled PSRAM and UART0 or USB Serial/JTAG. TyuTool writes ESP firmware. Uploads default to application only. For a blank device select Full image, then switch back. Full uploads overwrite NVS and OTA state. Set **TUYA_PRODUCT_ID** and **PROJECT_VERSION** in the sketch's **appConfig.json**. See the [board and packaging guide (Chinese)](tools/README.md).

| Chip |                          Datasheet                           |
| :--: | :----------------------------------------------------------: |
|  T2  | [T2](https://developer.tuya.com/en/docs/iot/T2-U-module-datasheet?id=Kce1tncb80ldq) |
|  T3  | [T3](https://developer.tuya.com/en/docs/iot/T3-U-Module-Datasheet?id=Kdd4pzscwf0il) |
|  TUYA_T5AI  | [TUYA_T5AI](https://developer.tuya.com/en/docs/iot/T5-E1-Module-Datasheet?id=Kdar6hf0kzmfi) |
|  LN882H  | LN882H|
| ESP32  | [ESP32](https://www.espressif.com/en/products/socs/esp32/resources) |

All boards include Tuya IoT. See the [Arduino guides](https://github.com/Tuya-Community/TuyaOpen.io/tree/master/docs/hardware/tuya-t5/develop-with-Arduino).

# Supported operating systems

| Chip | Windows  | Linux |  macOS   |
| :--: | :------: | :---: | :------: |
|  T2  |   Support   | Support  | Temporarily not supported |
|  T3  |   Support   | Support  | Support |
|  TUYA_T5AI  |   Support   | Support  | Support |
|  LN882H  |   Support   | Support  | Support |
|  ESP32  |   Support   | Support  | Support |

> Note: Some chips have not been supported on certain operating systems, and we are working hard to support them, please look forward to it!

# arduino-tuyaopen usage

It is recommended to install and use the latest version of Arduino IDE 2, which can be downloaded from the official website of Arduino [arduino.cc](https://www.arduino.cc/en/software). All compilation, burning and testing of this project are carried out on Arduino IDE 2.

+ Copy the following development board management address:

  ```
  https://github.com/tuya/arduino-tuyaopen/releases/download/global/package_tuya_open_index.json
  ```

  Or use the Gitee address:

  ```
  https://gitee.com/tuya-open/arduino-tuyaopen/releases/download/global/package_tuya_open_index_cn.json
  ```

+ Open Arduino IDE 2 and click "File" -> "Preferences" to open the preferences window.

  ![Preferences](https://images.tuyacn.com/fe-static/docs/img/581335e7-e012-4895-aece-7af21d00bbf5.png)

+ In the "Other Board Manager URLs" field, enter the above development board management address.

  ![BoardManagerURL](https://images.tuyacn.com/fe-static/docs/img/cc3f4fa3-3fd6-458a-af90-a04b49225714.png)

+ In the "Board Manager", search for "Tuya Open" and install the latest version.

## How to use arduino-tuyaopen for cloud connection

+ [Connect to Tuya IoT Platform](./libraries/TuyaIoT/examples/quickStart/README.md)

## Hardware Introduction for Development Board

+ [T2-U Development Board](https://developer.tuya.com/cn/docs/iot/t2-u-board?id=Kce6cq9e9vlmv)
+ [T3-U Module Datasheet](https://developer.tuya.com/cn/docs/iot/T3-U-Module-Datasheet?id=Kdd4pzscwf0il)
+ [T5-E1 Module Datasheet](https://developer.tuya.com/en/docs/iot/T5-E1-Module-Datasheet?id=Kdar6hf0kzmfi)

## Support

During the use of this project, if you encounter any problems or have new functional requirements or ideas, you can communicate and exchange ideas through issues under this project.
