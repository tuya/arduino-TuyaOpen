/**
 * @file s3_oled.cpp
 * @brief Test the SSD1306 display interface on the host.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

#include <cassert>
#include <cstdint>
#include <vector>

struct FakeWire {
    using Packet = std::vector<uint8_t>;
    std::vector<Packet> packets;
    int                 failAt = -1;

    void begin() {}
    void beginTransmission(int address)
    {
        assert(address == 0x3c);
        packets.emplace_back();
    }
    void write(uint8_t byte) { packets.back().push_back(byte); }
    void write(const uint8_t *data, int size) { packets.back().insert(packets.back().end(), data, data + size); }
    int  endTransmission() { return int(packets.size()) == failAt ? 2 : 0; }
} Wire;

#include "pins_arduino.h"
#include "TuyaBoardDisplay.h"

int main()
{
    static_assert(SDA == 41 && SCL == 42 && OLED_WIDTH == 128 && OLED_HEIGHT == EXPECT_HEIGHT, "panel");
    using namespace TuyaBoardDisplay;
    assert(begin());
    auto init = Wire.packets.front();
    assert(init.at(4) == 0xa8 && init.at(5) == EXPECT_HEIGHT - 1);
    assert(init.at(15) == 0xda && init.at(16) == (EXPECT_HEIGHT == 32 ? 2 : 0x12));
    assert(init.at(init.size() - 2) == EXPECT_HEIGHT / 8 - 1);
    uint8_t data[128];
    for (int i = 0; i < 128; ++i)
        data[i] = i;
    constexpr uint8_t last = EXPECT_HEIGHT / 8 - 1;
    assert(!drawPage(last + 1, data) && !drawPage(0, nullptr));
    assert(Wire.packets.size() == 1);
    assert(drawPage(last, data));
    assert(Wire.packets.at(1) == FakeWire::Packet({0, 0x21, 0, 127, 0x22, last, last}));
    assert(Wire.packets.size() == 10);
    for (int i = 0; i < 8; ++i) {
        const auto &packet = Wire.packets.at(i + 2);
        assert(packet.size() == 17 && packet[0] == 0x40);
        for (int j = 0; j < 16; ++j)
            assert(packet[j + 1] == i * 16 + j);
    }
    Wire.failAt = 12;
    assert(!drawPage(0, data));
    assert(Wire.packets.size() == 12);
    Wire.failAt = 13;
    assert(!begin());
}
