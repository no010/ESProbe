# Hardware Pinout Reference

## ESProbe ESP32-C3 Pin Mapping

All debug signals route to CN1, a 1x8P 2 mm connector with 10 contacts (two extra GND pads).

| CN1 Pin | Signal    | GPIO | IOMUX Function | Direction | Note |
|---------|-----------|------|----------------|-----------|------|
| 1       | VCC       | —    | —              | Power out | 3.3V via 500 mA resettable fuse |
| 2       | GND       | —    | —              | —         | |
| 3       | UART1 TX  | 4    | GPIO           | Output    | TCP bridge TX |
| 4       | UART1 RX  | 5    | GPIO           | Input     | TCP bridge RX |
| 5       | SWCLK     | 6    | FSPICLK        | Output    | SPI2 clock, IOMUX direct |
| 6       | SWDIO     | 7    | FSPID          | I/O       | SPI MOSI, SIO mode |
| 7       | nRESET    | 2    | GPIO           | OD output | Active low, pull-up |
| 8       | nTRST/TDI | 10   | GPIO           | —         | JTAG disabled, reserved |
| 9       | GND       | —    | —              | —         | |
| 10      | GND       | —    | —              | —         | |

## LED and Buttons

| Function | GPIO | Active | Notes |
|----------|------|--------|-------|
| Blue status LED (U2) | 0 | Low | Slow/fast/double blink patterns |
| Red charge LED (LED1) | — | — | Controlled by TP4054 CHRG, not the MCU |
| BOOT button (SW1) | 9 | Low | Short press pulses nRESET; long press ≥3 s clears WiFi NVS |

## Cross-SoC Pin Comparison

| Signal     | ESP8266 | ESP32 | ESP32-C3 | ESP32-S3 |
|------------|---------|-------|----------|----------|
| SWCLK      | 14      | 14    | 6        | 12       |
| SWDIO      | 12/13   | 12/13 | 7        | 11       |
| UART1 TX   | —       | 23    | 4        | —        |
| UART1 RX   | —       | 22    | 5        | —        |
| nRESET     | 5       | 26    | 2        | 13       |
| nTRST      | 0       | 25    | 10       | 14       |
| LED        | 15      | 27    | 0        | 4        |
| BOOT       | —       | 0     | 9        | 0        |

## ESP32-C3 IOMUX Details

SPI acceleration requires IOMUX routing (not the GPIO matrix):

- **GPIO6 (SWCLK)**: `FUNC_MTCK_FSPICLK`
- **GPIO7 (SWDIO)**: `FUNC_MTDO_FSPID`

GPIO fallback switches back via `PIN_FUNC_SELECT(IO_MUX_GPIOx_REG, FUNC_MTCK_GPIO6)` or equivalent.

## Drive Strength

`DAP_SETUP()` sets SWCLK/SWDIO drive to `GPIO_DRIVE_CAP_0` (5 mA) on ESP32-C3/S3. Increase only if signal integrity demands it, and watch for overshoot on long traces.

## Adding a New Board Variant

1. Update `PIN_*` macros in `components/DAP/config/DAP_config.h`.
2. Ensure SWCLK/SWDIO support IOMUX SPI2 if acceleration is desired.
3. Update `PORT_JTAG_SETUP()` for target-specific TDO handling.
4. Update `led_status.c` (`PIN_LED_STATUS`) and `button_handle.c` (`PIN_BOOT_BUTTON`).
5. Verify `DAP_SPI_Init()` uses the correct `IO_MUX_GPIOx_REG` and `FUNC_*` constants.
