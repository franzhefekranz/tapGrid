---
title: "tapGrid – Setting up server and terminals"
subtitle: "Server, terminals, hardware and operation"
---

<!-- Automatisch erzeugt aus docs/anleitung/de/einrichtungsanleitung.md und i18n/anleitung_einrichtung.csv – nicht hier bearbeiten (tools/sprachen.py anleitungen) -->


## 0. Setup variants

tapGrid always consists of exactly one **server** and any number of places where people clock in. The server holds the only database, provides the web interface via HTTPS and accepts all bookings. Clocking happens at **terminals** (Raspberry Pi, ESP32 or PC with RFID reader) or with a **phone**. Terminals store nothing themselves: they book at the server via HTTPS and only buffer while it is unreachable. Optionally the server transfers every change in real time to an external database (5.7).

Which devices to buy and which chapters to work through depends on where the server is to run and how clocking is done. The three basic variants for companies and a single-user variant for the self-employed (0.6):

![Figure 0: Setup variants A, B and C](../bilder/en/e_varianten.png)

| | A: Pi as server | B: PC as server | C: phones only |
| --- | --- | --- | --- |
| Server | Raspberry Pi 4 with SSD and real-time clock | existing Windows or Linux PC that runs permanently | Pi as in A or PC as in B |
| Clocking at the server itself | yes, with RC522 and touch, LCD or colour display | optional with USB reader | no |
| Further terminals | Pi and ESP32 terminals | Pi, ESP32 and PC terminals | none |
| Phones | optional | optional | yes, the only way |
| Hardware effort | one Pi terminal with SSD | none, just a 13.56 MHz USB reader | none |
| Suited for | operation without an existing server, small site with a clocking point at the entrance | companies with a server or always-on PC and backups | field service, installation crews, home office, offices without a fixed entrance |

The variants can be mixed because all devices book through the same interface: a PC server can serve Pi terminals in the workshop, an ESP32 terminal in the warehouse and phones in the field at the same time. Any device can be added later without changing anything on the server.

### 0.1 Variant A: Raspberry Pi as server and terminal

A Raspberry Pi 4 is the server and usually also the first clocking point: RC522 reader and display are connected directly to the server Pi, and bookings go straight into the database without a network detour. Further entrances get Pi terminals (touch, LCD 1602 or colour display) or ESP32 terminals that book via Wi-Fi.

**Required:** Raspberry Pi 4 with M.2 SSD on GeeekPi adapter board, DS3231 real-time clock, RC522, display, LEDs, buzzer (parts list in chapter 1). For each further terminal a Pi or ESP32 with reader and display.

**Path through this guide:**

1. Server Pi: operating system on the SSD (2, 2.1), connect hardware (3), configure system with real-time clock and time server (4, 4.6).
2. Install the packages and choose role `server-touch`, `server-lcd` or `server-tft` (5.1, 5.2); just `server` if nobody clocks at the server Pi.
3. First administrator, HTTPS with fixed IP (5.4, 5.5), testing (6), check services and backup (7, 8.1).
4. Create company, employees and cards in the web interface (User Guide).
5. For each further terminal: Pi client (2–4, 5.1, 5.2 role `client-…`, 5.6, 7.6, 7.7) or ESP32 (12).
6. Optionally phones (0.4), install in enclosure (8.4), acceptance (8.5).

### 0.2 Variant B: PC as server

An existing Windows or Linux PC that runs permanently and is backed up anyway (e.g. the company server) takes over database and web interface. No Raspberry Pi is needed as server. With a USB reader (13.56 MHz, keyboard emulation or PC/SC) the server PC itself becomes a clocking point, for example at reception. Pi, ESP32 and further PC terminals book at the PC just as they would at a Pi server.

**Required:** Windows 10/11 or Debian/Ubuntu/Mint with a fixed IP address; optional USB reader (15.5). Terminals as in variant A.

**Path through this guide:**

1. Check the PC requirements: always on, fixed IP, firewall, backup (10.1).
2. Windows: installer with task “Server” (10.2, 15.3). Linux: deb package (10.3, 15.2).
3. Enable the time server on the PC if Pi terminals are added (10.2 step 6 or 10.3 step 4).
4. Optionally clock at the server PC: connect a USB reader and start tapGrid Terminal (10.2 step 8, 10.3 step 7, 15.5).
5. Create company, employees and cards in the web interface.
6. Terminals: Pi client (2–4, 5.1, 5.2, 5.6, 4.7 with the PC's IP, 7.6, 7.7), ESP32 (12) or further PCs (10.4, 10.5).
7. Optionally phones (0.4).

### 0.3 Variant C: Server without terminal, clocking only with phones

For teams without a fixed entrance – field service, installation, home office – a server without any clocking hardware is enough. Each employee clocks with their phone via the web app; bookings are stored signed on the phone and transferred as soon as it is back on the company Wi-Fi. The server stays unreachable from outside.

**Server:** a PC as in variant B (easiest if one is running anyway) or a Raspberry Pi 4 with SSD and real-time clock, without display and reader. The server's time must be correct because the phone clock is compared with it.

**Path through this guide:**

1. Set up the server: Pi with role `server` (2, 2.1, 3.5, 4, 4.6, 5.1–5.5, 7, 8.1) or PC (10.1–10.3, without USB reader and without time server).
2. Create company and employees in the web interface; cards are not needed.
3. Enable mobile clocking and fix the IP address (14.2).
4. Install the root certificate once per phone (14.3); HR creates a pairing code, the employee pairs on the company Wi-Fi (User Guide 3.7).
5. Optionally NFC stickers, e.g. in the company car (14.4).

### 0.4 Add-on for A and B: clocking with a phone

In every variant, individual employees can clock with their phone in addition or exclusively, e.g. installers alongside their colleagues at the workshop terminal. The server only needs one switch for this; setting up each phone takes a few minutes (chapter 14). Unremarkable phone bookings apply immediately and are available to HR for spot checks; conspicuous ones end up under **Validation**.

### 0.5 Clocking several times a day and assigning orders

In all variants you may clock in and out as often as you like per day. Anyone clocking with the phone can choose an order from the list when clocking in (user manual 3.7); the block until the next clock-out is credited to this order automatically. The choice is optional: time clocked without an order is assigned later in the web interface (user manual 3.8, 4.12).

### 0.6 Variant D: single user for the self-employed – phone and own notebook

For a self-employed fitter or service technician recording time for their own invoicing: clocking is done on the phone at the customer's site, one block per order. The server is the own Windows or Linux notebook; there is no company server, no terminals and no cards. The bookings reach the notebook in two ways:

- **Via Wi-Fi, automatically:** If phone and notebook are on the same network (office Wi-Fi or phone hotspot), the phone app transfers every time it is opened. If the notebook's IP address changes, the app tries all known addresses; the notebook's certificate renews itself.
- **As a file:** Without a shared network the app exports a signed file, which you bring to the notebook by mail, messenger, USB cable or cloud and import there under **Mobile clocking → Import file from phone**. Bookings imported twice are recognised.

In **single-user mode** requests, card management, terminals and the four-eyes principle for validation are dropped: the only user is administrator and employee at the same time. Mobile clocking, orders and field assignment days (no automatic break deduction) are switched on.

**Required:** Notebook with Windows 10/11 or Debian/Ubuntu/Mint, an Android phone or iPhone with a current browser.

**Path through this guide:**

1. Windows: installer with the tasks “Server” and “Single user” (10.2). Linux: install the deb package and run `sudo tapgrid-server --einrichten --einzelplatz` (10.3).
2. Create the first user, enter the company name, create yourself as an employee (user manual 5).
3. Create orders or import them as CSV (user manual 4.12).
4. Pair the phone on the shared Wi-Fi (14.3, user manual 3.7). For hotspot operation, enter the notebook address in the app if it is not found automatically.
5. Clock on the road; in the evening transfer (Wi-Fi or file) and export the order report as CSV or Excel for the invoice.

### 0.7 Devices at a glance

![Figure 0a: Setup in detail](../bilder/en/e_aufbau.png)

| Device | Hardware | Operating system | Sections |
| --- | --- | --- | --- |
| Server (Pi) | Raspberry Pi 4, M.2 SSD on GeeekPi adapter board, DS3231 RTC; optionally touch display, LCD 1602 or colour display + RC522 as its own terminal | Raspberry Pi OS Lite (64-bit), from SSD | 1–5, 7, 8; remote desktop 4.8 |
| Server (PC) | Windows or Linux PC that runs permanently; optionally a USB reader as its own terminal | Windows 10/11, Debian, Ubuntu | 10.1–10.3, 15 |
| Client with touch | Raspberry Pi 4 (or 3/5), 4.3" DSI display, RC522, LEDs, buzzer | Raspberry Pi OS Lite (64-bit) | 1–4, 5.6, 6, 7.2, 7.6, 7.7 |
| Client with LCD or colour display | Raspberry Pi Zero 2 W, 3, 4 or 5, LCD 1602 with I²C adapter or ST7789 colour display, RC522, LEDs, buzzer | Raspberry Pi OS Lite (64-bit) | 1–4, 5.6, 6, 7.4, 7.6, 7.7 |
| Client on a PC | Windows or Linux PC with USB reader (13.56 MHz) | Windows 10/11, Debian, Ubuntu | 10.4, 10.5, 15.5 |
| Client with ESP32 (Wi-Fi) | ESP32 DevKit or C3 Super Mini, LCD 1602 with I²C adapter or ST7789 colour display, RC522, LEDs, buzzer | Arduino firmware from `client_esp32/` | 5.5, 12 |

Order: first set up the server completely (including HTTPS), then create each terminal in the web interface and set up the client.

## 1. Overview

Setup takes about 1–2 hours in this order: write the SD card (or SSD) → wire the hardware → configure the system → install the tapGrid packages and set the role → test → build into the enclosure. All commands are run on the Pi, either directly in a terminal window or via SSH from a PC.

| Part | for | Note |
| --- | --- | --- |
| Raspberry Pi 4 (2 GB is enough) | server, client | clients with LCD also Pi Zero 2 W or Pi 3 |
| USB-C power supply, 5 V / 3 A (Pi 5: 5 V / 5 A) | all | official power supply recommended |
| M.2 NVMe SSD + GeeekPi M.2 adapter board (USB 3) | server | system and database on SSD instead of SD card |
| DS3231 RTC module + coin cell | server | correct time even without internet |
| microSD card, 16 GB or more (A1/A2) | clients | write-protected after setup |
| Waveshare 4.3inch DSI LCD (800 × 480, touch) | touch clients, optionally server | with DSI ribbon cable |
| LCD 1602 with I²C adapter (PCF8574) | LCD clients | address usually 0x27, otherwise 0x3F |
| RC522 RFID module 13.56 MHz | every terminal | plus MIFARE cards or key fobs |
| LED 5 mm green and red, 2× 330 Ω | every terminal |  |
| Active buzzer 5 V, BC547, 1 kΩ | every terminal |  |
| Dupont cables female–female | all | about 15 per terminal |
| M2.5 standoffs and screws | all | Pi on the display or on the back panel |
| 4 screws M2 × 8 mm with nuts | ST7789 colour display | display board on the front |
| Enclosure (laser cut, 2 mm plywood) | terminals | touch or LCD variant from `gehaeuse/` |

You also need a PC with an SD card reader or USB port for the SSD, and internet access on the Pi (the packages come from GitHub).

**Software:** tapGrid is installed as a deb package (chapter 5); it does not matter what your own user on the Pi is called. There are packages for Windows and Linux PCs as well (chapters 10 and 15).

## 2. Installing the operating system

All devices run **Raspberry Pi OS Lite (64-bit)**, i.e. without a desktop. The touch terminal does not need one either: it draws directly to the display and starts as a service (7.2). A desktop for administration is available on the server on demand via remote desktop (4.8); the Pi itself starts without a graphical interface.

1. Install and start the **Raspberry Pi Imager** from raspberrypi.com on the PC.
2. **Device**: Raspberry Pi 4 (or 5). **Operating system**: Raspberry Pi OS Lite (64-bit) (under “Raspberry Pi OS (other)”). **Storage**: the SD card or the SSD in the USB adapter.
3. When asked about customisation, choose **Edit settings** and enter:
   - Hostname: `tapgrid` (the web interface will then be reachable at `https://tapgrid.local`)
   - Username `pi` and a secure password. Another name works too; then replace `pi` in all paths in this guide.
   - Wi-Fi (if there is no network cable), Wi-Fi country, e.g. `DE` or `GB`
   - Time zone, e.g. `Europe/Berlin`, keyboard layout
   - **Services** tab: enable SSH (password authentication)
4. Write, insert the card into the Pi. Do not switch on yet; connect the hardware first (section 3).

A network cable is more reliable than Wi-Fi for a permanently mounted terminal. Like the power cable, it enters from below through the cable opening in the bottom panel; the cable cover has its own slot for it.

Log in via SSH from the PC (after the first boot; user name as set in Raspberry Pi Imager):

```bash
ssh <user>@tapgrid.local
```

### 2.1 Server: system on the SSD

The server runs permanently and writes to the database all the time; an SSD lasts much longer than an SD card.

1. Insert the SSD into the GeeekPi M.2 adapter board and connect it to the PC with a USB adapter (or directly via the board on the Pi).
2. In the Raspberry Pi Imager choose the SSD as **Storage** and write it as described above (hostname `tapgrid`).
3. Connect the board with the U connector to a **blue USB 3 port** of the Pi, insert no SD card, switch on.

Newer Pi 4 boards boot from USB automatically without an SD card. If it does not start: boot once with an SD card and choose `sudo raspi-config` → **Advanced Options → Boot Order → USB Boot**, then restart without the card. Check that the system really runs from the SSD:

```bash
findmnt /            # expected: /dev/sda2 (SSD), not /dev/mmcblk0p2 (SD card)
```

### 2.2 Clients: unique hostname

Lite starts faster, uses less memory and, as an LCD client, also runs on a Pi Zero 2 W. Give each terminal a unique hostname, e.g. `terminal-werkstatt`; the server stays `tapgrid`.

## 3. Connecting the hardware

Only wire with the power switched off. The pin numbers are the physical numbers of the 40-pin header: pin 1 (3V3) is the corner next to the SD card slot, odd pins on the inside, even pins at the board edge.

![Figure 1: Circuit diagram with pin assignment (from `schaltplan/schaltplan_uebersicht.png`, as Fritzing file `tapgrid.fzz`)](../bilder/en/e_schaltplan.png)

The same schematic is also available as a KiCad project and PDF, see chapter 13.

### 3.1 Display

1. Insert the ribbon cable into the DSI connector of the Pi: lift the latch, push the cable in as far as it goes (contacts towards the board), press the latch down. On the Pi 5 use the DSI1 connector and the supplied 22-pin cable.
2. Screw the Pi onto the back of the display with M2.5 standoffs.
3. Power supply: according to the Waveshare wiki, the 4.3inch DSI LCD is powered via the DSI interface (about 1.2 W). If your display revision also has 5V/GND pins or pogo pins, connect them to pin 2 (5 V) and pin 6 (GND); otherwise these two wires in the diagram are omitted.

### 3.2 RFID reader RC522

| RC522 | Pi pin | Function |
| --- | --- | --- |
| 3.3V | 17 | supply – **never to 5 V** |
| RST | 22 | GPIO25 |
| GND | 20 | ground |
| IRQ | – | do not connect |
| MISO | 21 | GPIO9 (SPI MISO) |
| MOSI | 19 | GPIO10 (SPI MOSI) |
| SCK | 23 | GPIO11 (SPI SCLK) |
| SDA | 24 | GPIO8 (SPI CE0) |

Let the pin header of the RC522 point backwards (away from the front) so that the antenna lies flat behind the wood.

### 3.3 LEDs and buzzer

| Part | Wiring |
| --- | --- |
| LED green | pin 16 (GPIO23) → 330 Ω → anode (long leg); cathode (short leg, flat side) → pin 25 (GND) |
| LED red | pin 18 (GPIO24) → 330 Ω → anode; cathode → pin 30 (GND) |
| Buzzer | pin 12 (GPIO18) → 1 kΩ → base BC547; emitter → pin 14 (GND); collector → buzzer −; buzzer + → pin 4 (5 V) |

BC547 seen from the front (flat side with lettering towards you, legs down): left collector, middle base, right emitter. With a magnetic buzzer (with coil) also solder a 1N4148 diode antiparallel to the buzzer (ring towards the 5 V side); piezo buzzers do not need one.

Note: Waveshare only uses GPIO18 for PWM brightness control if the display has been modified for it. If you do that, move the buzzer to another free GPIO and change `summer_gpio` in `config.ini`.

### 3.4 Optional: LCD 1602 (I²C)

The two-line display is connected through the I²C adapter with four wires. On LCD clients it replaces the touch display, but it can also run in addition to it.

| LCD adapter | Pi pin | Function |
| --- | --- | --- |
| GND | 39 | ground |
| VCC | 4 | 5 V (shares the pin with the buzzer) |
| SDA | 3 | GPIO2 (I²C SDA) |
| SCL | 5 | GPIO3 (I²C SCL) |

The adapter pulls SDA and SCL up to 5 V with resistors; the Pi's pins are actually only rated for 3.3 V. In practice this usually works; to be safe, remove the two pull-up resistors on the adapter or use a level shifter. The blue potentiometer on the adapter sets the contrast: without adjustment the display often shows only empty or filled boxes.

**ST7789 colour display instead of LCD 1602:** Small colour displays with an ST7789 controller and SPI interface (e.g. 1.69", 240 × 280 pixels, no touch) show a large clock instead of two text lines, and a coloured screen for every booking: green clock-in, blue clock-out, yellow notice, orange “saved” (server unreachable), red error. The display shares the SPI bus with the RC522 and uses the second chip-select line.

![Figure 1d: ST7789 colour display – idle, clock-in, clock-out, already booked, unknown card, saved offline](../bilder/en/e_st7789.png)

| Display | Pi pin | Function |
| --- | --- | --- |
| VCC | 1 | 3.3 V (not 5 V) |
| GND | 6 | Ground |
| SCL | 23 | GPIO11 (SPI SCLK, shared with RC522) |
| SDA | 19 | GPIO10 (SPI MOSI, shared with RC522) |
| CS | 26 | GPIO7 (SPI CE1; the RC522 uses CE0) |
| DC | 13 | GPIO27 |
| RES | 15 | GPIO22 |
| BLK | 33 | GPIO13 (backlight; or tied to 3.3 V) |

Set `anzeige = st7789` in `config.ini`, most easily with `sudo tapgrid-rolle server-tft` or `client-tft` (5.2). Other pins, panel size or position are under `[hardware]` (`tft_dc_gpio`, `tft_rst_gpio`, `tft_bl_gpio`, `tft_breite`, `tft_hoehe`, `tft_x_versatz`, `tft_y_versatz`); `drehung = 90` turns the display to landscape. If the picture is shifted by a few pixels or noisy at the edge, the offset is wrong: 1.69" with 240 × 280 needs `tft_y_versatz = 20`, 1.3"/1.54" with 240 × 240 usually `0`. Matching enclosures (Pi, ESP32, ESP32-C3) are described in 8.4.

### 3.5 Server: real-time clock DS3231

| DS3231 | Pi pin | Function |
| --- | --- | --- |
| VCC | 1 | 3.3 V (not 5 V) |
| GND | 9 | ground |
| SDA | 3 | GPIO2 (I²C SDA) |
| SCL | 5 | GPIO3 (I²C SCL) |

The common ZS-042 modules have a charging circuit for a rechargeable cell (LIR2032). With a normal CR2032 battery, disconnect the charging circuit (desolder the diode or the 200 Ω resistor next to the battery holder), otherwise the battery may leak. LCD and DS3231 can share the same I²C bus (addresses 0x27/0x3F and 0x68).

**Alternative DS1307** (e.g. a “Tiny RTC” module): also works, with three differences. The DS1307 needs 5 V at VCC (pin 2 or 4 instead of pin 1). The module's pull-up resistors pull SDA and SCL up to 5 V; they must be removed (R2 and R3 on the Tiny RTC), the Pi's pull-ups are sufficient. Without network the DS1307 drifts by about 1–2 minutes per month, the DS3231 by about 1 minute per year; as long as the server has internet time, chrony corrects this continuously. The Tiny RTC also has a charging circuit for an LIR2032: with a CR2032, remove diode D1. In section 4.6 then enter `dtoverlay=i2c-rtc,ds1307` instead of `ds3231`.

![Figure 1a: Cutting layout of the LCD variant (110 × 135 × 44 mm), Pi on the back panel](../bilder/en/e_gehaeuse_lcd.png)

### 3.6 Check before switching on for the first time

- [ ] RC522 on 3.3 V (pin 17), not on 5 V
- [ ] No cable shifted (most common mistake: one row off)
- [ ] LEDs the right way round
- [ ] DSI cable the right way round and latched

## 4. Configuring the system

Switch on the Pi. The display may stay black at the first start until section 4.1 is done; the setup then continues via SSH (or with an HDMI monitor). First update the system:

```bash
sudo apt update && sudo apt full-upgrade -y
```

### 4.1 Display driver

Open the file `/boot/firmware/config.txt`:

```bash
sudo nano /boot/firmware/config.txt
```

Add at the end under `[all]` (the line `dtoverlay=vc4-kms-v3d` is usually already in the file; then do not add it twice):

```bash
dtoverlay=vc4-kms-v3d
dtoverlay=vc4-kms-dsi-7inch
```

This is the setting from the Waveshare wiki for the 4.3" DSI display with 800 × 480 ([Waveshare wiki 43H-800480](https://waveshare.com/wiki/43H-800480-IPS)). On the Pi 5, DSI1 is the recommended connector; only if the display is connected to DSI0 is the second line `dtoverlay=vc4-kms-dsi-7inch,dsi0`. Save (Ctrl+O, Enter, Ctrl+X) and restart: `sudo reboot`. Touch then works without any further driver.

Newer Waveshare models labelled **4.3-DSI-TOUCH-A** (480 × 800, portrait) need a different driver. If your display carries this label, follow the [guide for 4.3-DSI-TOUCH-A](https://docs.waveshare.com/4.3-DSI-TOUCH-A/User-Guide-Rpi) instead of the two lines above.

### 4.2 SPI and screen blanking

```bash
sudo raspi-config nonint do_spi 0          # enable SPI (for the RC522)
sudo raspi-config nonint do_boot_behaviour B1   # text console, no automatic login
sudo raspi-config nonint do_blanking 1     # screen blanking off
```

The same can be done interactively with `sudo raspi-config` under **Interface Options → SPI**, **System Options → Boot / Auto Login → Console** and **Display Options → Screen Blanking → No**. Without the last setting the display may switch off after about ten minutes without touch, and employees see nothing when clocking. Then restart.

Check whether SPI is active:

```bash
ls /dev/spidev0.*        # expected: /dev/spidev0.0  /dev/spidev0.1
```

With LCD 1602 or DS3231, also enable I²C and search for the devices:

```bash
sudo raspi-config nonint do_i2c 0
sudo apt install -y i2c-tools
i2cdetect -y 1          # expected: 27 (or 3f) for the LCD, 68 for the DS3231
```

Without a touch display (LCD client, server with LCD or without any terminal), screen blanking and 4.1/4.3 do not apply.

### 4.3 Rotating the screen (only if needed)

If the picture is upside down after installation: enter `drehung = 180` (also 90 or 270) under `[terminal]` in `/etc/tapgrid/config.ini` and restart the terminal (`sudo systemctl restart tapgrid-terminal`). Picture and touch are rotated together.

### 4.4 Fixed address in the network

To make the web interface always reachable at the same address, the easiest way is to assign a fixed address for `tapgrid` in the router (e.g. FRITZ!Box: Home Network → Network → device → “Always assign this network device the same IPv4 address”). Alternatively directly on the Pi with NetworkManager (adapt the addresses to your network):

```bash
nmcli con show                         # find the name of the connection, e.g. "Wired connection 1"
sudo nmcli con mod "Wired connection 1" ipv4.method manual \
  ipv4.addresses 192.168.178.50/24 ipv4.gateway 192.168.178.1 ipv4.dns 192.168.178.1
sudo nmcli con up "Wired connection 1"
```

### 4.5 Time

Entries are only as accurate as the clock of the Pi. With a network connection the Pi sets the time automatically via the internet; check with:

```bash
timedatectl          # expected: your time zone, System clock synchronized: yes
```

A Raspberry Pi 4 has no clock with a battery of its own. If it starts without internet, the time is wrong, and all entries until synchronisation would be wrong. That is why the server gets the DS3231 (4.6) and passes its time on to the terminals (4.7).

### 4.6 Server: setting up the DS3231 and time source for the terminals

Add to `/boot/firmware/config.txt` under `[all]` and restart:

```bash
dtoverlay=i2c-rtc,ds3231
```

Afterwards `i2cdetect -y 1` shows “UU” at address 68 (used by the driver). Remove the substitute clock of Raspberry Pi OS and let the clock be read at startup:

```bash
sudo apt install -y util-linux-extra     # contains hwclock (missing in Raspberry Pi OS Lite)
sudo apt purge -y fake-hwclock
sudo hwclock -w        # write the current (internet-set) time to the RTC
sudo hwclock -r        # check
```

The service `tapgrid-rtc`, which sets the system time from the RTC at every start, comes with the package `tapgrid-raspberry`; `tapgrid-rolle` switches it on (5.2).

chrony sets the time from the internet, regularly writes it to the RTC and passes it on to the terminals in the network, even if the internet fails. The template comes with the package, so do this after the installation (5.1):

```bash
sudo apt install -y chrony
sudo cp /usr/share/tapgrid-raspberry/chrony-server.conf /etc/chrony/conf.d/tapgrid.conf
sudo systemctl restart chrony
chronyc tracking       # Leap status: Normal
```

In `/etc/chrony/conf.d/tapgrid.conf` restrict the `allow` lines to your own network, e.g. `allow 192.168.178.0/24`.

### 4.7 Client: time from the server

After installing the package (5.1):

```bash
sudo apt install -y chrony
sudo cp /usr/share/tapgrid-raspberry/chrony-client.conf /etc/chrony/conf.d/tapgrid.conf
sudo systemctl restart chrony
chronyc sources        # line with ^* points to the server
```

`/etc/chrony/conf.d/tapgrid.conf` contains `tapgrid.local`; adapt it for a different name or a fixed IP. The server records live entries with its own time anyway; the client's clock only matters for entries it buffers during a network failure, and for the display. The line `rtcsync` in the file tells the system that the clock is set; this is how the terminal recognises a reliable time for the buffer (7.6).

### 4.8 Server: remote desktop on demand (XFCE and xrdp)

The server starts without a graphical interface; the terminal runs on a connected touch display or LCD. If you still want a desktop for administration (web interface in a browser on the Pi, files, terminal window), open it only when needed via remote desktop from a PC. The Pi itself shows nothing.

*a) Install packages:* with `--no-install-recommends`, otherwise the login screen `lightdm` comes along and would open a graphical interface at startup. `xorgxrdp` is the graphics part of xrdp and must be included explicitly.

```bash
sudo apt install -y --no-install-recommends xfce4 xfce4-terminal xfce4-taskmanager \
     thunar mousepad dbus-x11 xrdp xorgxrdp fonts-dejavu adwaita-icon-theme
sudo apt install -y chromium                     # browser (optional)
```

*b) No desktop at startup:* the Pi stays in text mode, even if a login screen gets installed later.

```bash
sudo systemctl set-default multi-user.target
systemctl get-default                            # must show multi-user.target
```

*c) Set up xrdp:* XFCE as the session, access to the certificate, enable the service.

```bash
echo xfce4-session > ~/.xsession                 # for every user who logs in
sudo adduser xrdp ssl-cert
sudo systemctl enable --now xrdp
systemctl status xrdp                            # active (running)
```

*d) Stop the “Authentication required” prompt:* without this rule, XFCE asks for the password for a “color managed device” at every login in the remote session. Create the file `/etc/polkit-1/rules.d/45-xrdp-colord.rules` (`sudo nano …`):

```javascript
polkit.addRule(function(action, subject) {
    if (action.id.indexOf("org.freedesktop.color-manager.") == 0 && subject.isInGroup("sudo")) {
        return polkit.Result.YES;
    }
});
```

*e) Connect:* on the PC with Remote Desktop Connection (Windows: `mstsc`, Linux: Remmina, macOS: Windows App) to `tapgrid` (port 3389), session **Xorg**, user name and password of the Pi. Logging out via the XFCE menu ends the session; just closing the window leaves it running.

The resolution is set by the PC, not the Pi. Windows: before connecting, click **Show Options → Display** and choose the size, and save it as an `.rdp` file with **Save As**; there you can also enter values such as `desktopwidth:i:1600`, `desktopheight:i:900` and `smart sizing:i:1` (picture adapts to the window size). Remmina: **Resolution** in the profile, or **Dynamic resolution update** in the session. A new resolution only applies after logging out via the XFCE menu and connecting again. If the text is too small: increase **Settings → Appearance → Fonts → DPI**, e.g. to 120.

If the window stays black after logging in or closes immediately: check `~/.xsession` and look at the messages (`cat ~/.xsession-errors`, `sudo journalctl -u xrdp-sesman`). Open port 3389 only within the company network, never to the internet.

## 5. Installing the software

tapGrid is installed as a deb package, on the server just like on the clients. `apt` fetches all required libraries by itself, including those missing in Raspberry Pi OS Lite. The program is then located in `/usr/lib/tapgrid` and runs as its own service user `tapgrid`. So it does not matter what your own user is called. Anyone who wants to work on the program itself installs from source instead (5.8).

### 5.1 Installing the packages

On every Pi, server and clients, download and install the two packages of the current version (version number under **Releases** on GitHub):

```bash
cd ~ && V=1.1.0
wget https://github.com/franzhefekranz/tapGrid/releases/download/v$V/tapgrid_${V}_all.deb \
     https://github.com/franzhefekranz/tapGrid/releases/download/v$V/tapgrid-raspberry_${V}_all.deb
sudo apt install ./tapgrid_${V}_all.deb ./tapgrid-raspberry_${V}_all.deb
```

The `./` before the file name is important, otherwise `apt` searches the internet. Without internet on the Pi: download the two files on the PC and bring them to the Pi with `scp` or a USB stick. `tapgrid` contains server, web interface, terminal program and tools; `tapgrid-raspberry` the parts for the Pi's hardware (RC522, LEDs, buzzer, LCD, touch display, real-time clock, offline buffer).

After installation the Pi runs as a server: the output shows the address of the web interface and the first administrator password.

| What | Location |
| --- | --- |
| Program | `/usr/lib/tapgrid` (do not change, replaced on updates) |
| Configuration | `/etc/tapgrid/config.ini` (readable only with `sudo`, contains tokens and passwords) |
| Database, first password, backups | `/var/lib/tapgrid/` (`tapgrid.db`, `ERSTES_PASSWORT.txt`, `sicherung/`) |
| Certificates | `/etc/tapgrid/tls/`, root certificate also at `/etc/tapgrid/ca.crt` and `http://<server>/ca.crt` |
| Offline buffer (clients) | `/var/lib/tgpuffer` (area TGPUFFER, 7.6) |
| Commands | `tapgrid-rolle`, `tapgrid-lesertest`, `tapgrid-terminal`, `tapgrid-server`, `tapgrid-zertifikat`, `tapgrid-spiegel`, `tapgrid-puffer-einrichten` |

### 5.2 Setting the role

One command determines what the Pi does. It switches on the matching services and the others off, and enters mode and display in `config.ini`:

| Command | Role |
| --- | --- |
| `sudo tapgrid-rolle server` | server only (default after installation) |
| `sudo tapgrid-rolle server-touch` | server and touch terminal on the same Pi |
| `sudo tapgrid-rolle server-lcd` | server and LCD 1602 terminal on the same Pi |
| `sudo tapgrid-rolle server-tft` | Server and colour display terminal (ST7789) on the same Pi |
| `sudo tapgrid-rolle client-touch` | touch terminal only, books on the server |
| `sudo tapgrid-rolle client-lcd` | LCD terminal only, books on the server |
| `sudo tapgrid-rolle client-tft` | Colour display terminal (ST7789) only, books at the server |
| `tapgrid-rolle` | shows mode and enabled services |

With the server roles, web interface, nginx, the nightly backup and the real-time clock are switched on; with the client roles, terminal, offline buffer and real-time clock. Clients still need to be registered with the server (5.6).

### 5.3 Adapting config.ini

```bash
sudo nano /etc/tapgrid/config.ini       # save: Ctrl+O, Enter; exit: Ctrl+X
```

| Section | Key | Value | Meaning |
| --- | --- | --- | --- |
| terminal | name | e.g. `Eingang` | appears on the terminal and in the entry log |
| terminal | anzeige | `dsi`, `lcd1602` or `st7789` | Touch display, LCD 1602 or colour display (3.4); set by `tapgrid-rolle` |
| terminal | lcd\_adresse | `0x27` | address of the LCD from `i2cdetect -y 1` (often `0x27` or `0x3f`) |
| terminal | lcd | `nein` | `ja` for an LCD in addition to the touch display |
| terminal | leser | `rc522` | `tastatur` or `pcsc` for USB readers on a PC (15.5) |
| terminal | uid\_format | `auto` | notation of the card number for USB readers (15.5) |
| terminal | sperrzeit\_sekunden | `60` | do not record the same card again within this time |
| terminal | drehung | `0` | `180` (also 90, 270) if the picture is upside down |
| terminal | sprache | empty | language of the terminal (`de`, `en` …); empty = default language of the server (chapter 11) |
| web | session\_minuten | `30` | automatic logout |
| hardware | rst\_gpio, summer\_gpio, led\_gruen\_gpio, led\_rot\_gpio | `25`, `18`, `23`, `24` | only change if wired differently |
| client | server\_url, token, ca\_datei | – | clients only, from the web interface (5.6) |
| spiegel | aktiv, typ, … | `nein` | optional, server only (5.7) |

Then restart the affected service, e.g. `sudo systemctl restart tapgrid-terminal-lcd`. `modus` (server/client) is set by `tapgrid-rolle`; the database is always at `/var/lib/tapgrid/tapgrid.db`. Comments at the end of a line with `#` or `;` are allowed.

### 5.4 First administrator

During installation the package creates the administrator **admin** with a random password:

```bash
sudo cat /var/lib/tapgrid/ERSTES_PASSWORT.txt
```

Log in to the web interface with this account (6.3); the password must be changed in the process. Then delete the file: `sudo rm /var/lib/tapgrid/ERSTES_PASSWORT.txt`. A forgotten password is reset to a new random password with `sudo -u tapgrid tapgrid-server --passwort-zuruecksetzen admin`. This section applies to the **server** only.

### 5.5 HTTPS (server)

The web interface and the terminals only connect encrypted. During installation the package created its own certificate authority (CA) and with it a certificate for the server, issued for the host name, `<hostname>.local` and the Pi's IP addresses. nginx accepts the connections on port 443 and forwards them to the application, which only listens locally; `http://` redirects to `https://` and serves the root certificate at `/ca.crt`.

Which addresses are in the certificate, and re-issuing it (e.g. after an IP change; the CA stays, clients and PCs need not change anything):

```bash
openssl x509 -in /etc/tapgrid/tls/server.crt -noout -ext subjectAltName
sudo tapgrid-zertifikat --neu --ip 192.168.178.50 && sudo systemctl reload nginx
```

The server certificate is valid for 825 days, the CA for 10 years.

To stop browsers from warning, import the root certificate on every office PC. It is available at `http://<server>/ca.crt` (or `/etc/tapgrid/tls/ca.crt`). The file `ca.key` stays on the server and is never passed on.

| PC / browser | How |
| --- | --- |
| Windows (Edge, Chrome, usually Firefox too) | double-click `ca.crt` → Install certificate → Local machine → “Trusted Root Certification Authorities” |
| Firefox (Windows and Linux) | Settings → Privacy & Security → View Certificates → tab **Authorities** → Import → tick “Trust this CA to identify websites” |
| Chrome/Chromium on Linux | `chrome://certificate-manager` → Installed by you → **Trusted certificates** → Import, or in a terminal `certutil -d sql:$HOME/.pki/nssdb -A -t "C,," -n "tapGrid CA" -i ca.crt` (package `libnss3-tools`) |
| Mac (Safari, Chrome) | double-click `ca.crt` → keychain **login** → Add; then in **Keychain Access** double-click “tapGrid CA” → **Trust** → “When using this certificate: **Always Trust**” → close, confirm with the Mac password |
| iPhone / iPad (Safari) | open `http://<server>/ca.crt` in Safari → Allow → Settings → **Profile Downloaded** → Install; then **Settings → General → About → Certificate Trust Settings** → switch on “tapGrid CA” (without this step the warning remains) |
| Android (Chrome) | open `http://<server>/ca.crt` in Chrome (it is downloaded) → Settings → Security and privacy → More security settings → Encryption and credentials → **Install a certificate → CA certificate** → choose the file (names vary by manufacturer; search the settings for “certificate”) |
| Linux system-wide (curl, Python, terminal program) | `sudo cp ca.crt /usr/local/share/ca-certificates/tapgrid-ca.crt && sudo update-ca-certificates` |

Then quit the browser completely and restart it. Typical pitfalls:

- **“… cannot be installed because you do not own its private key”:** the file was imported under “Your certificates”. It belongs under **Authorities** or **Trusted certificates**.
- **Still “not secure” although imported:** “Accept the risk” was clicked on the first visit. Firefox remembers this exception and then does not use the CA: under View Certificates → tab **Servers**, delete the server's entry.
- **Phone or Mac still shows a warning:** close the browser or Safari completely (iPhone: swipe it up in the app switcher, Mac: ⌘Q) and open the page again. On the iPhone the switch under **Certificate Trust Settings** is usually still off. Details for phones: 14.3.
- **On Linux a double-click only opens the file in the editor:** that is normal; there you always import via the browser or the commands above. Firefox as a snap (Ubuntu) only uses its own store.
- **Check without a browser:** `curl --cacert ca.crt -o /dev/null -w "%{http_code}\n" https://<server>/login` prints `200` if certificate, CA and address match; then only the browser is the problem. The address must be one of the addresses in the certificate (`openssl x509 -in /etc/tapgrid/tls/server.crt -noout -ext subjectAltName`).

### 5.6 Registering a client with the server

1. On the server, open **Terminals** in the web interface as administrator, enter a name (e.g. “Workshop”), **Create**.
2. Copy the lines shown (server address and token). The token is shown only once.
3. On the client, set the role, get the root certificate from the server and enter the lines:

```bash
sudo tapgrid-rolle client-lcd                  # or client-touch
sudo curl -o /etc/tapgrid/ca.crt http://tapgrid.local/ca.crt
sudo nano /etc/tapgrid/config.ini
```

```bash
[client]
server_url = https://tapgrid.local
token = <token from the web interface>
ca_datei = /etc/tapgrid/ca.crt

[terminal]
name = Workshop
```

`tapgrid-rolle` has already entered `modus = client` and `anzeige`. Then run `sudo systemctl restart tapgrid-terminal-lcd` (or `tapgrid-terminal`). Test the connection (expected: the response with the terminal name):

```bash
curl --cacert /etc/tapgrid/ca.crt -H "Authorization: Bearer <token>" https://tapgrid.local/api/v1/ping
```

Instead of `tapgrid.local` the server's fixed IP also works; it must be in the certificate (5.5).

### 5.7 Optional: mirroring to an external database (server)

The server keeps working with its local database. The service `tapgrid-spiegel` transfers every change to an external database within about a second, for analysis or as a running backup. Changes are logged in SQLite even if the target is currently unreachable, and transferred later. Password hashes, terminal tokens, phone keys and the session key are not transferred. Values changed in the external database do not flow back.

Preparing PostgreSQL (on the database server):

```bash
sudo -u postgres psql -c "CREATE USER tapgrid_spiegel PASSWORD 'geheim';"
sudo -u postgres psql -c "CREATE DATABASE tapgrid OWNER tapgrid_spiegel;"
```

For MariaDB accordingly `CREATE DATABASE tapgrid; CREATE USER 'tapgrid_spiegel'@'%' IDENTIFIED BY 'geheim'; GRANT ALL ON tapgrid.* TO 'tapgrid_spiegel'@'%';`. The service creates the tables itself.

On the tapGrid server:

```bash
sudo apt install -y python3-psycopg2      # for MariaDB: python3-pymysql
sudo nano /etc/tapgrid/config.ini         # section [spiegel]: aktiv = ja, typ, host, benutzer, passwort
sudo -u tapgrid tapgrid-spiegel --voll    # initial transfer, shows the number of records
sudo systemctl enable --now tapgrid-spiegel
sudo -u tapgrid tapgrid-spiegel --status
```

The status is shown in the web interface under **Settings → Mirroring to external database**: green “In sync” with backlog 0, red with an error message if the target cannot be reached. Switch off: `sudo -u tapgrid tapgrid-spiegel --aus` and `sudo systemctl disable --now tapgrid-spiegel`.

An SQLite file on a mounted NAS drive also works as a target (`typ = sqlite`, `datei = /mnt/nas/tapgrid_spiegel.db`; the user `tapgrid` must be allowed to write there). Mirroring is tested with PostgreSQL 16 and SQLite; MariaDB is implemented but not yet checked against a real server.

### 5.8 Alternative: installing from source

Only for working on the program itself. The project is then in your own home folder, and everything runs under your own user. Do not run the packages from 5.1 and the source installation at the same time.

```bash
sudo apt install -y git unzip i2c-tools util-linux-extra chrony sqlite3 \
     python3-flask python3-openpyxl python3-reportlab python3-waitress python3-cryptography nginx \
     python3-pyqt6 libgbm1 libdrm2 libegl1 python3-spidev python3-gpiozero python3-lgpio python3-smbus
git clone https://github.com/franzhefekranz/tapGrid.git ~/tapgrid
cd ~/tapgrid && mkdir -p daten && cp config.example.ini config.ini
nano config.ini                            # datenbank = /home/<user>/tapgrid/daten/tapgrid.db
python3 tools/init_db.py                   # asks for the administrator's user name and password
sudo sh tools/zertifikat.sh "$(hostname)" 192.168.178.50
sudo cp systemd/nginx-tapgrid.conf /etc/nginx/sites-available/tapgrid
sudo ln -sf /etc/nginx/sites-available/tapgrid /etc/nginx/sites-enabled/tapgrid
sudo rm -f /etc/nginx/sites-enabled/default && sudo nginx -t && sudo systemctl reload nginx
```

The service files in `systemd/` are written for the user `pi`. After copying, switch the copies to your own user (the files in the project folder stay unchanged so that `git pull` runs cleanly):

```bash
sudo cp systemd/tapgrid-web.service systemd/tapgrid-terminal-lcd.service /etc/systemd/system/   # as needed
sudo sed -i "s/^User=pi$/User=$USER/; s#/home/pi#$HOME#g; s/chown pi:pi/chown $USER:$USER/" /etc/systemd/system/tapgrid-*.service
sudo systemctl daemon-reload && sudo systemctl enable --now tapgrid-web tapgrid-terminal-lcd
```

Updates: `cd ~/tapgrid && git pull`, then restart the services. The commands in the following chapters are then `python3 -m zeit.rfid_mfrc522` instead of `tapgrid-lesertest`, `nano ~/tapgrid/config.ini` instead of `/etc/tapgrid/config.ini`, `~/tapgrid/tools/puffer_einrichten.sh` instead of `tapgrid-puffer-einrichten`; set up the backup (8.1) via `crontab`. Switching to the packages: 15.1.

## 6. Testing

### 6.1 RFID reader

Stop the terminal service (otherwise the reader is busy) and query the reader directly:

```bash
sudo systemctl stop tapgrid-terminal tapgrid-terminal-lcd
sudo tapgrid-lesertest
```

Expected: `RC522 Version: 0x92 – Karte vorhalten`. Original chips report 0x91 or 0x92, clones often 0x12, 0x88 or 0xB2; these work as well. When a card is held to the reader, `UID: 04A1B2C3` or similar appears. **Note these UIDs** if you want to assign cards in advance. Exit with Ctrl+C, then start the service again (`sudo systemctl start tapgrid-terminal-lcd` or `tapgrid-terminal`).

| Output | Cause |
| --- | --- |
| `RC522 antwortet nicht (VersionReg=0x00)` or `0xFF` | terminal service still active; check the wiring against the labels (usually MISO/MOSI swapped, SDA not on pin 24 or 3.3 V missing); pin header on the RC522 soldered? Connect RST to 3.3 V for a test. SPI loopback test: bridge MISO (pin 21) and MOSI (pin 19) on the Pi, `python3 -c "import spidev; s = spidev.SpiDev(); s.open(0, 0); print(s.xfer2([0x12, 0x34]))"` must show `[18, 52]` – then the Pi is fine and the module is probably defective |
| `No such file or directory: /dev/spidev0.0` | SPI not enabled (4.2) or no restart |
| Version ok, but no UID | the card is not a 13.56 MHz type (e.g. 125 kHz card) or too far away |

### 6.2 Terminal

After `tapgrid-rolle` the terminal is already running as a service. The touch terminal appears full-screen with a clock and the hint “Please hold card to reader”; at the bottom it says “RFID reader ready”. The LCD shows date, time and “Hold card”. Hold a card that is not yet assigned: “Card unknown”, the red LED lights up, the buzzer gives a long beep.

![Figure 2: Terminal after starting](../bilder/en/bild02.png)

View messages live:

```bash
journalctl -u tapgrid-terminal -f          # or tapgrid-terminal-lcd
```

**LCD:** if it stays empty or only shows boxes, turn the contrast potentiometer and check `lcd_adresse` (`i2cdetect -y 1`). If line 2 says “! Server offline”, the address, token or `ca.crt` is wrong (message in the journal).

### 6.3 Web interface

In the browser on the PC open `https://<hostname>.local` or `https://<IP address>` (IP with `hostname -I`) and log in with `admin` and the password from 5.4. The certificate warning disappears once the root certificate is imported (5.5). Then in this order:

1. **Settings**: enter company name, federal state and default language, save.
2. **Employees → + New employee**: create yourself as a test.
3. **Cards**: assign the unknown card read in 6.2 to the test employee.
4. Hold the card to the reader again: green “CLOCK IN”.
5. Check the entry in the web interface under **My times** of the test employee.

## 7. Services and autostart

All parts run as system services under the user `tapgrid` and start by themselves after every power-on, without a desktop. Which ones are switched on is set by `tapgrid-rolle` (5.2); `tapgrid-rolle` without arguments shows the status.

| Service | Task |
| --- | --- |
| `tapgrid-web` + `nginx` | web interface and interface for terminals and phones (server) |
| `tapgrid-terminal` | touch terminal without desktop |
| `tapgrid-terminal-lcd` | LCD 1602 terminal |
| `tapgrid-rtc` | sets the system time from the DS3231 at start |
| `tapgrid-puffer` | mounts the offline buffer TGPUFFER (clients, 7.6) |
| `tapgrid-sicherung.timer` | nightly backup (server, 8.1) |
| `tapgrid-spiegel` | mirroring to an external database (optional, 5.7) |

Every service restarts 3 seconds after a crash. Status and error messages: `systemctl status <service>` and `journalctl -u <service> -n 50`.

### 7.1 Web interface

```bash
systemctl status tapgrid-web nginx --no-pager    # expected: active (running)
curl -k -o /dev/null -w "%{http_code}\n" https://localhost/login     # 200 = running
```

`502 Bad Gateway` in the browser means: nginx is running, `tapgrid-web` is not.

### 7.2 Touch terminal without desktop

Without a desktop, the terminal draws directly on the display: via the graphics driver (Qt platform `eglfs`), without it via the frame buffer (`linuxfb`). It chooses by itself. The service takes over the first text console (tty1), so no login appears on the display. At start the journal shows “Anzeige ohne Desktop: eglfs”.

If the display stays black or the start aborts with “Could not open display”: `sudo apt install -y libgbm1 libdrm2 libegl1` and reboot. If that does not help, add the line `Environment=QT_QPA_PLATFORM=linuxfb` under `[Service]` with `sudo systemctl edit tapgrid-terminal`. If the terminal reports “Kein Bildschirm angeschlossen” (no screen connected), the Pi does not detect a DSI/HDMI display; for an LCD 1602 the role `…-lcd` is the right one.

### 7.3 Maintenance on the terminal

Tapping the top left 5× ends the touch terminal; the service restarts it after 3 seconds. For maintenance via SSH, stop it and start it again afterwards:

```bash
sudo systemctl stop tapgrid-terminal          # or tapgrid-terminal-lcd; reader, LEDs and display are free
sudo systemctl start tapgrid-terminal
```

The log is in the journal: `journalctl -u tapgrid-terminal -n 100`.

### 7.4 LCD terminal

Runs the same on clients and on a server with LCD (role `client-lcd` or `server-lcd`). On the server it books directly into the database, on clients via HTTPS on the server. The service does not write log files to the SD card.

```bash
journalctl -u tapgrid-terminal-lcd -f        # expected: “RFID-Leser bereit (RC522 v0x92)”
```

If the LCD still shows an old time, no service is writing to it: `anzeige = lcd1602` is missing in `config.ini`, or the service is not running.

### 7.5 Mirror service

Setting up and switching on: 5.7.

### 7.6 Client: offline buffer that survives a power failure

If the server or the network cannot be reached, the client buffers entries and submits them as soon as the server responds again. So that these entries also survive a power failure or restart of the client although the SD card is write-protected (7.7), the client gets a small storage area of its own called `TGPUFFER` (64 MB). Only this area is written to, only during an outage, and every entry is saved permanently right away.

Two options:

**a) Partition on the SD card (recommended).** Shut down the client, remove the SD card and connect it with a USB card reader to the server (or another Linux computer with the package `tapgrid-raspberry`). The card must have been booted in the client at least once.

```bash
lsblk                                            # find the card reader: check the size!
sudo tapgrid-puffer-einrichten sd /dev/sdb
```

The script shrinks the system partition of the card by 64 MB and creates `TGPUFFER` behind it; the data on the card is kept. It asks for confirmation first and never changes the disk of the running system. Careful on the server: its SSD is also connected via USB (usually `/dev/sda`), so the card reader is usually `/dev/sdb`.

**b) USB stick.** Plug a small USB stick into the client and format it (erases the stick):

```bash
lsblk
sudo tapgrid-puffer-einrichten usb /dev/sda
```

`tapgrid-rolle client-…` already switches on the service `tapgrid-puffer`, which mounts the area at start. Then reboot and check:

```bash
sudo reboot
sudo tapgrid-puffer-einrichten status        # expected: TGPUFFER eingehängt … sync … data=journal
```

The area is deliberately not mounted via `/etc/fstab`, because the overlay file system would otherwise write-protect it as well. Nothing needs to be changed in `config.ini` (`puffer = /var/lib/tgpuffer/puffer.jsonl` is the default). If `TGPUFFER` is missing, the terminal still runs and buffers in RAM only; the status line then shows “Buffer in RAM only (TGPUFFER missing)”.

Time of buffered entries: if the client has had contact with the server since it started, it keeps counting with the server's time. If the client restarts during an outage, its clock is only reliable if it is synchronised (4.7). Otherwise it remembers how long ago the entry was made and dates it using the server time at the first contact. If that is not possible either (another restart in between), the entry arrives with the note “submitted after being offline – terminal time uncertain, please check” and should be checked in the monthly view.

### 7.7 Client: write-protect the SD card

Once the client is fully set up and tested, switch on the overlay file system. After that the Pi writes nothing to the SD card except into the buffer area from 7.6; all other changes go to RAM and are gone after a restart. Power failures can then no longer damage the card.

```bash
sudo raspi-config     # Performance Options → Overlay File System → Yes, boot partition write-protected → Yes
sudo reboot
```

Check: `findmnt /` then shows `overlay`, `findmnt /var/lib/tgpuffer` shows the buffer area with `rw`.

Changes later (updates, new token, other server address): switch off the overlay in the same menu, restart, make the change, switch the overlay on again, restart.

## 8. Operation

### 8.1 Automatic backup

Server only. In addition to the backup button in the web interface (and to mirroring, if set up), the service `tapgrid-sicherung.timer` backs up the database every night at 02:15 to `/var/lib/tapgrid/sicherung` and keeps 30 days.

```bash
sudo ls -l /var/lib/tapgrid/sicherung          # existing backups
sudo systemctl start tapgrid-sicherung         # back up now
systemctl list-timers tapgrid-sicherung        # next run
```

This backup is on the same drive as the data. At least once a week store a copy outside the Pi (backup button, NAS or USB stick). Restore: `sudo systemctl stop tapgrid-web`, copy the desired file to `/var/lib/tapgrid/tapgrid.db`, `sudo chown tapgrid:tapgrid /var/lib/tapgrid/tapgrid.db`, `sudo systemctl start tapgrid-web`.

### 8.2 Updates

Once a month outside working hours:

```bash
sudo apt update && sudo apt full-upgrade -y && sudo reboot
```

New versions of tapGrid: download the new packages (5.1) and install them the same way. `config.ini`, database and certificates are kept, the services restart by themselves. On clients with write protection, switch off the overlay first (7.7).

### 8.3 Securing access

The web interface and terminals are encrypted via HTTPS (5.5); the clients check the server certificate against your own CA. Still, never open port 443 to the internet in the router; for access from outside use a VPN (e.g. FRITZ!Box VPN or WireGuard). Block a lost or stolen terminal immediately under **Terminals**.

Protect SSH access: a secure password for your own user, and if possible key-based login instead of a password.

### 8.4 Mounting in the enclosure

![Figure 3: Cutting layout of the enclosure (red = cut, blue = engrave, logo in its original grey tones)](../bilder/en/e_gehaeuse_zuschnitt.png)

1. Glue the display frame behind the front so that the visible area of the display sits centred in the window; insert the display.
2. Glue the RFID frame behind the engraved card symbol. Place the RC522 with the smooth back (without components) facing forward against the front, pin header to the right towards the radio waves; this way the antenna lies behind the card symbol. Solder the angled pin header on the component side so that no pins stick out to the front. Fix with hot glue or an adhesive pad. Position and dimensions: figure 3b and the table below.
3. Press the LEDs into the holes in the front from the inside (green on the left at “OK”, red on the right at “FEHLER”).
4. Insert sides, lid and bottom; lid and bottom have the ventilation holes.
5. Feed the power cable and, if used, the network cable from below through the opening in the bottom panel (the plugs fit through) and connect them. Slide the cable cover over it from the outside: USB cable into the narrow slot, network cable into the wide slot. Fasten the cover with two M3 screws (10 mm) and nuts on the inside; afterwards there is only room for the cables.
6. Screw the back panel to the standoffs through the slots and fit it.
7. Put two screws horizontally into the wall 80 mm apart (let the heads stick out about 3 mm), hang the enclosure on the keyholes and pull it down.

Mounting height: card symbol about 110–130 cm above the floor, not in direct sunlight and not above a radiator.

**Position of the RC522** (dimensions in mm from the outer edge of the front, front view; applies to the laser-cut enclosure and the 3D print):

![Figure 3b: Position of the RC522 in the front](../bilder/en/e_rc522_masse.png)

| Enclosure | Front outside | Board from top | from bottom | from left/right | Centre (from left / from top) | RFID frame 70.5 × 50: from top / left |
| --- | --- | --- | --- | --- | --- | --- |
| Touch (DSI), 2 mm and 3D print | 128 × 150 | 89.2 | 21.2 | 34 | 64 / 109 | 84 / 28.8 |
| LCD, ESP32, ESP32-C3, 2 mm and 3D print | 110 × 135 | 60.2 | 35.2 | 25 | 55 / 80 | 55 / 19.8 |
| Touch (DSI), 3 mm | 130 × 152 | 90.2 | 22.2 | 35 | 65 / 110 | 85 / 29.8 |
| LCD, ESP32, ESP32-C3, 3 mm | 112 × 137 | 61.2 | 36.2 | 26 | 56 / 81 | 56 / 20.8 |
| Colour display (Pi, ESP32, C3), 2 mm and 3D print | 110 × 150 | 75.2 | 35.2 | 25 | 55 / 95 | 70 / 19.8 |
| Colour display (Pi, ESP32, C3), 3 mm | 112 × 152 | 76.2 | 36.2 | 26 | 56 / 96 | 71 / 20.8 |

The board (60 × 39.5 mm) sits horizontally and centred, with the pin header on the right (seen from the front). The antenna coil then lies on the left behind the engraved card symbol. The back of the front has a light engraving as a stop for the RFID frame. For your own enclosure: at most about 5 mm of wood or plastic between the antenna and the outside, no metal in front of it or directly behind it; at least 10 mm distance to display, Pi and cables. Print the dimensions for all variants: `python3 gehaeuse/rc522_masse.py --tabelle`.

**LCD variant** (`gehaeuse_tapgrid_lcd.svg`): screw the LCD module to the front from the inside with four M3 screws so that the black frame sits in the cut-out. The Pi is mounted horizontally on the back panel with standoffs (slots): component side facing forward, GPIO header at the top, USB-C socket at the bottom towards the cable opening, USB and network sockets on the right as seen from the front. The slots are offset so that the board then sits centred in the enclosure. RFID frame and LEDs as above.

**ST7789 colour display** (`gehaeuse_tapgrid_tft.svg` with Pi, `gehaeuse_tapgrid_esp32_tft.svg`, `gehaeuse_tapgrid_c3_tft.svg`): like the LCD or ESP32 enclosures, but 15 mm taller (110 × 150 mm). The front has a window for the visible area (29 × 33.6 mm, rounded corners).

![Figure 3c: Cutting layout with ST7789 colour display (110 × 150 × 44 mm)](../bilder/en/e_gehaeuse_tft.png)

1. Glue the display frame inside behind the front so that its opening is centred around the window (the light engraving on the inside shows the position). The display board (31.4 × 48.6 mm) is upright with the pin header at the bottom; the board starts 9 mm below the top edge (Figure 3b).
2. Place the display in the frame with the glass facing forward: the glass (30.5 × 37.6 mm, corner radius 5 mm) rests against the front inside the frame, the board rests on the back of the frame. Insert four M2 × 8 mm screws from the front through the front, the frame and the holes of the board (centre distance 24.1 × 44 mm) and tighten them hand-tight with M2 nuts at the back – not too tight, otherwise the board bends and presses on the glass. In the 3D-printed enclosure the board rests on four printed posts instead of the frame.
3. Remove the protective film first. If the picture is upside down, set `drehung = 180` in `config.ini` (ESP32: `TFT_DREHUNG 2` in `config.h`).
4. Before laser cutting, measure your own display: the values are `TFT_GLAS_W/H/R` (glass), `TFT_AKTIV_W/H` (visible area) and `TFT_LOCH_X/Y` (hole spacing of the board) in `gehaeuse/gehaeuse.py`. If the glass is not centred on the board, enter the offset in `TFT_GLAS_DY` and regenerate the files (`python3 gehaeuse.py --variante tft`).

**3 mm plywood instead of 2 mm:** use the files ending in `_3mm` (e.g. `gehaeuse_tapgrid_lcd_3mm.svg`, generated with `python3 gehaeuse.py --variante lcd --material 3`). The inner dimensions stay the same, the enclosure becomes 2 mm larger on the outside in every direction; finger joints, cut-outs and engraving adapt. The RC522 reads through 3 mm of wood just as reliably; it only has to sit directly against the inside of the front. The screws of the LCD module need to be 1 mm longer.

**3D printing instead of laser** (`gehaeuse/3d/`): the enclosure is one piece, the lid (back panel) snaps in with four latches. Dimensions, cut-outs and engraving are the same as for the laser enclosure; the display and RFID frames are printed onto the inside of the front.

![Figure 3a: 3D-printed enclosure (LCD variant), lid with snap latches](../bilder/en/e_gehaeuse_3d.png)

- **Files:** `stl/tapgrid3d_<variante>_gehaeuse_de.stl` (English engraving: `_en`) and `stl/tapgrid3d_<variante>_deckel.stl`, variants `dsi`, `lcd`, `esp32`, `c3` plus `tft`, `esp32_tft` and `c3_tft` with colour display. To customise, use the OpenSCAD files `tapgrid3d_<variante>_<sprache>.scad`.
- **Printing:** enclosure with the front face down, lid with the outside down, both without supports. PETG works best because the latches stay springy in it; PLA works too. 0.2 mm layer height, 3 walls.
- **Coloured lettering:** the engraving is 0.6 mm deep. Start with the colour of the front, switch to the lettering colour after 0.6 mm (after the 3rd layer at 0.2 mm layer height) and back two layers later.
- **Assembly:** fit the display or LCD, RC522 and LEDs as above; fix the RC522 in the printed frame with hot glue. The Pi or ESP32 sits on the lid. Feed the cables from below through the opening in the bottom and fasten the cable cover (`stl/tapgrid3d_kabelblende.stl`) with two M3 screws and nuts, then put the lid on and press it in until all four latches click audibly into the windows in the side walls.
- **Opening:** push the four latches inwards one after the other through the windows with a small screwdriver and pull off the lid.
- **Changes:** after changing `gehaeuse/gehaeuse.py`, regenerate the files with `python3 gehaeuse/gehaeuse3d.py`; the workflow “3D-Gehäuse rendern” renders the STL files and preview images after the push.

### 8.5 Acceptance checklist

- [ ] Pi starts without intervention after a power interruption, terminal appears in full screen
- [ ] Display does not switch off even after 15 minutes without touch
- [ ] Time on the terminal is correct (`timedatectl`: synchronized yes)
- [ ] Card readable through the wood: green “CLOCK IN”, presenting it again after 60 s blue “CLOCK OUT”
- [ ] LEDs and buzzer respond
- [ ] Unknown card appears under **Cards** in the web interface
- [ ] Web interface reachable from an office PC, login as admin works
- [ ] Company, federal state, language and holidays set, all employees created and cards assigned
- [ ] Second admin account created
- [ ] Nightly backup runs (check the file in `/var/lib/tapgrid/sicherung` the next day), first copy stored outside the Pi
- [ ] Test entries deleted or test employee deactivated

Additionally for server and clients:

- [ ] Server runs from the SSD (`findmnt /` shows `/dev/sda2`)
- [ ] `sudo hwclock -r` returns the correct time; after a restart without network cable the clock is right
- [ ] Web interface only reachable via `https://`, `http://` redirects; no certificate error on the office PCs
- [ ] Every client appears as online under **Terminals**
- [ ] Unplug the network cable at the client, present a card: orange “SAVED”; plug the cable back in: the booking appears in the web interface within 30 s
- [ ] Clients: `findmnt /` shows `overlay`, `sudo tapgrid-puffer-einrichten status` shows `TGPUFFER eingehängt`
- [ ] Unplug the network cable at the client, present a card, disconnect the client from power and start it again, plug the cable back in: the entry still arrives
- [ ] Mirroring (if set up): settings show “In sync”, a new entry is visible in the external database

## 9. Troubleshooting

### Terminal and hardware

| Problem | Check / solution |
| --- | --- |
| Display stays black | lines in `config.txt` (4.1), DSI cable the right way round and latched; on the Pi 5 DSI1 or `,dsi0` |
| Display shows a picture, touch does not work | check the display model (4.3-DSI-TOUCH-A needs its own driver); restart |
| Display switches off after a few minutes | screen blanking off (4.2), restart |
| Terminal does not start automatically | `systemctl status tapgrid-terminal`, `journalctl -u tapgrid-terminal -n 50`; black display: notes in 7.2 |
| “RFID reader error” on the terminal | stop the terminal and run `sudo tapgrid-lesertest` (6.1) |
| Card is not read through the wood | RC522 directly on the inside of the front? Metal nearby? Hold the card flat and centred |
| Buzzer/LEDs not working | Polarity of the LEDs, BC547 connections; search the journal (`journalctl -u tapgrid-terminal`) for “GPIO-Rückmeldung deaktiviert” |
| Web interface not reachable | `systemctl status tapgrid-web`, `journalctl -u tapgrid-web -n 50`; check the IP address with `hostname -I`; `.local` names do not work in every network, then use the IP |
| Wrong time | `timedatectl`; internet access; Pi 4 without internet: RTC module (4.5) |
| Admin password forgotten | `sudo -u tapgrid tapgrid-server --passwort-zuruecksetzen admin` (shows a new random password) |

### Server, clients and network

| Problem | Check / solution |
| --- | --- |
| Client: “Server NOT reachable – Certificate invalid” | `ca.crt` missing or from another CA; the server address must match the certificate (name or IP from 5.5) |
| Client: “Terminal not authorised on the server” | wrong token or terminal blocked (web interface → **Terminals**) |
| Client buffers although the server is running | `curl` test from 5.6; is nginx running? (`systemctl status nginx`) |
| Changes on the client gone after restart | Overlay is on (intended); switch it off to make changes (7.7) |
| Status line “Buffer in RAM only” | `sudo tapgrid-puffer-einrichten status`; `systemctl status tapgrid-puffer`; create the area (7.6) |
| Entry with “terminal time uncertain” | The client was offline, was restarted and had no set clock; check and correct the time |
| LCD stays empty or shows an old time | contrast potentiometer, `i2cdetect -y 1`, `anzeige = lcd1602` and `lcd_adresse` in `/etc/tapgrid/config.ini`, `journalctl -u tapgrid-terminal-lcd` |
| `hwclock: command not found` | `sudo apt install -y util-linux-extra` |
| `hwclock: Cannot access the Hardware Clock` | line `dtoverlay=i2c-rtc,ds3231` missing or I²C wiring |
| Mirroring red in the settings | credentials in `[spiegel]`, firewall/port of the external database, `journalctl -u tapgrid-spiegel -n 50` |
| Browser shows “502 Bad Gateway” | nginx runs, the application does not: `systemctl status tapgrid-web` |

Useful commands:

```bash
hostname -I                               # IP address of the Pi
vcgencmd measure_temp                     # temperature (below 70 °C in the enclosure)
vcgencmd get_throttled                    # 0x0 = power supply OK
journalctl -u tapgrid-terminal -f              # or tapgrid-terminal-lcd
```

Sources for the display setup: [Waveshare wiki 4.3inch DSI LCD](https://waveshare.com/wiki/4.3inch_DSI_LCD), [Waveshare wiki 43H-800480](https://waveshare.com/wiki/43H-800480-IPS).

## 10. PC as server or terminal (Windows and Linux)

Server and terminals do not have to be Raspberry Pis. Any Windows or Linux PC can be the server, serve as a clocking station with a USB reader, or both. All kinds can be mixed: a Windows server serves Pi terminals, ESP32 terminals, phones and PC terminals just like a Pi server, because they all book via the same HTTPS interface.

| Task | Windows 10/11 | Linux PC (Debian, Ubuntu, Mint) |
| --- | --- | --- |
| Server | installer with the “Server” task (10.2) | deb package (10.3) |
| Server that also clocks | plus the terminal program (10.2, step 8) | `sudo tapgrid-rolle pc-terminal` (10.3) |
| Terminal only, books on the server | installer without “Server” (10.4) | deb package + `sudo tapgrid-rolle client` (10.5) |

Downloading the packages: chapter 15. Readers for PCs: 15.5.

### 10.1 What a server PC needs

- **Always on** while people clock in: no sleep, no hibernation. If the server fails, the terminals buffer and send the entries later, but the web interface is gone.
- **Fixed IP address** in the company network (have the router always give the PC the same address). Terminals and phones address the server via this address, and it is in the certificate.
- **Firewall** open for TCP 443 (HTTPS) and 80 (root certificate, redirect), for Pi terminals also UDP 123 (time).
- **Backup:** the packages back up the database every night at 02:15 and keep 30 days. These backups are on the same PC – also include the backup folder in the existing backup (NAS, server backup).
- **Time:** the server clocks with its own time. Windows and Linux set it themselves via the internet or the domain. Pi terminals get their time from the server (4.7); for that the PC has to be a time server (10.2 step 6, 10.3 step 4).

An existing company server is well suited if it runs permanently and is backed up anyway. A virtual machine is not needed: tapGrid runs directly on Windows or Linux.

### 10.2 Windows PC as server

1. Give the PC a fixed address in the router, e.g. `192.168.178.20`.
2. Run `tapGrid-Setup-<version>.exe` as administrator and leave the tasks **Server on this PC**, **Trust root certificate** and **Open firewall** ticked (details 15.3).
3. At the end the editor shows the first password; the browser opens `https://localhost/`. Log in with `admin` and this password, set a new password, delete the file `C:\ProgramData\tapGrid\ERSTES_PASSWORT.txt`.
4. In the web interface enter the company, state and employees (user manual, chapters 4 and 5).
5. **Power options:** Settings → System → Power & sleep → the screen may turn off, but **Sleep: Never**. Schedule Windows updates with restarts for the night (Settings → Windows Update → Advanced options → Active hours). After a restart the server starts by itself, even without anyone logging in.
6. **Time server for Pi terminals** (only needed if Pi terminals are added) – in a PowerShell as administrator:

```bash
reg add HKLM\SYSTEM\CurrentControlSet\Services\W32Time\TimeProviders\NtpServer /v Enabled /t REG_DWORD /d 1 /f
reg add HKLM\SYSTEM\CurrentControlSet\Services\W32Time\Config /v AnnounceFlags /t REG_DWORD /d 5 /f
sc.exe config w32time start= auto
net stop w32time; net start w32time
netsh advfirewall firewall add rule name="tapGrid Zeit" dir=in action=allow protocol=UDP localport=123
```

On the Pi terminals, enter the PC's IP instead of `tapgrid.local` in `/etc/chrony/conf.d/tapgrid.conf` (4.7).
7. **Backup:** every night to `C:\ProgramData\tapGrid\daten\sicherung` (scheduled task “tapGrid Sicherung”), immediately via Start menu → tapGrid → **Back up now**. Include this folder in the company backup.
8. **Clocking on the server PC itself:** connect a USB reader and start **tapGrid Terminal**. It books directly into the database, without a token. For a clocking PC at the entrance, tick **Start terminal at logon** during installation and set `vollbild = ja` in `config.ini` (exit with Ctrl+Q).

Then create the terminals (5.6) and set up phones (chapter 14) – with the PC's IP, e.g. `https://192.168.178.20`.

### 10.3 Linux PC as server

1. Fixed address as in 10.2 step 1.
2. Install the package: `sudo apt install ./tapgrid_<version>_all.deb`. The output shows the address and the first password (also in `/var/lib/tapgrid/ERSTES_PASSWORT.txt`). Log in, change the password, delete the file.
3. **Firewall** (if `ufw` is active):

```bash
sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw allow 123/udp
```

4. **Time server for Pi terminals:** `sudo apt install chrony`, then add the lines `allow 192.168.0.0/16` and `local stratum 10` to `/etc/chrony/conf.d/tapgrid.conf` (adapt the network) and run `sudo systemctl restart chrony`.
5. **Switch off sleep** (desktop PCs go to sleep otherwise):

```bash
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
```

6. **Backup:** every night to `/var/lib/tapgrid/sicherung` (timer `tapgrid-sicherung.timer`), immediately with `sudo systemctl start tapgrid-sicherung`. Include the folder in the company backup.
7. **Clocking on the server PC itself:** `sudo tapgrid-rolle pc-terminal`, then create a terminal in the web interface under **Terminals** and enter its token in `/etc/tapgrid/config.ini` under `[client]`. Add your own user to the group `tapgrid` (`sudo adduser $USER tapgrid`, log in again) and start **tapGrid Terminal** from the start menu. On Linux the terminal on the server books via HTTPS like a client, because only the service may write the database.

**Single-user notebook (variant D, 0.6):** A notebook is not a permanent server; therefore the following differences apply:

- Windows: additionally tick the task **Single user for the self-employed** in the installer. Linux: after installation `sudo tapgrid-server --einrichten --einzelplatz`. Both switch on single-user mode, mobile clocking, orders and field assignment days; later also under **Settings → Single user** (user manual 5.3).
- A fixed IP address is not needed; time server, terminals and disabling sleep are dropped (skip steps 1, 4–6 or 1, 3–5; the firewall for 443/tcp stays open).
- If the network changes (office Wi-Fi, phone hotspot), the server adds the new IP address to the certificate within 30 seconds, on Linux via a NetworkManager hook. The current addresses are shown under **Mobile clocking**. On a hotspot the notebook is a guest in the phone's network; the phone reaches it under the address shown there (usually `192.168.43.x` or `172.20.10.x`). If the app does not find it by itself, enter it once in the app (user manual 3.7).
- Without a shared network: export a file from the phone app and import it on the notebook (user manual 4.11).

### 10.4 Windows PC as terminal

1. On the **server**, in the web interface **Terminals** → name (e.g. “Reception”) → **Create**; note the server address and token (5.6).
2. On the terminal PC run `tapGrid-Setup-<version>.exe`, untick **Server on this PC**, tick **Start terminal at logon**.
3. Get the server's root certificate: open `http://<server>/ca.crt` in the browser (Pi server, Linux server or Windows server) and save the file as `C:\ProgramData\tapGrid\ca.crt`. If it does not load, use `https://<server>/ca.crt` and confirm the warning once.
4. Start menu → tapGrid → **Edit configuration** and change:

```bash
[allgemein]
modus = client

[client]
server_url = https://192.168.178.20
token = <token from step 1>
ca_datei = C:\ProgramData\tapGrid\ca.crt

[terminal]
name = Reception
leser = tastatur        ; or pcsc (15.5)
vollbild = ja           ; clocking PC at the entrance
```

5. Start **tapGrid Terminal**; the status line at the bottom shows the reader and the connection to the server. Hold a card to the reader. Unknown cards appear on the server under **Cards**.

Without network the terminal buffers in `C:\ProgramData\tapGrid\puffer.jsonl` and sends the entries later. Windows sets the PC's time; buffered entries carry the PC's time.

### 10.5 Linux PC as terminal

1. Create the terminal on the server as in 10.4 step 1.
2. On the PC:

```bash
sudo apt install ./tapgrid_<version>_all.deb
sudo tapgrid-rolle client
sudo curl -o /etc/tapgrid/ca.crt http://<server>/ca.crt
sudo adduser $USER tapgrid           # then log out and in again
sudo nano /etc/tapgrid/config.ini    # [client] server_url, token; [terminal] name, leser
```

3. Start **tapGrid Terminal** from the start menu. Automatically at logon: `mkdir -p ~/.config/autostart && cp /usr/share/applications/tapgrid-terminal.desktop ~/.config/autostart/`.

`tapgrid-rolle client` switches off the web interface and nginx on this PC and creates the offline buffer in `/var/lib/tapgrid-puffer`. PC/SC readers: 15.2.

## 11. Languages

tapGrid can be fully translated: web interface, terminal (touch and LCD), exports and these guides. German and English are included. Further languages can be added without programming knowledge, also with an online translator.

### 11.1 Setting the language

| Where | Setting |
| --- | --- |
| Web interface | language selection at the bottom of every page or under **Password**; without a choice of your own the browser language, otherwise the default language |
| Default language | web interface → **Settings → Default language** |
| Terminal | follows the default language of the server; its own language with `sprache = en` in the `[terminal]` section of `config.ini` |
| Exports | in the language of the person exporting |

### 11.2 Where the texts are

All texts are stored as tables in the `i18n/` folder: one row per text, one column per language. The files are CSV (UTF-8, semicolon) and can be opened and saved directly with Excel or LibreOffice Calc.

| File | Content |
| --- | --- |
| `i18n/texte.csv` | web interface, terminal, LCD and exports; columns `schluessel`, `bereich`, `max`, `hinweis`, followed by one column per language |
| `i18n/anleitung_bedienung.csv` | user guide, one paragraph, list item or table row per row |
| `i18n/anleitung_einrichtung.csv` | setup guide |

Rules for translations:

- Text in curly braces such as `{name}` or `{n}` is a placeholder and stays unchanged; `\n` is a line break.
- Column `max`: at most this many characters (the LCD 1602 has 16 characters per line).
- Rows with the area `format` are date and number formats such as `%d.%m.%Y`: only adapt the order and separators.
- In the guides, Markdown characters are kept: `**bold**`, `` `code` `` and links `[text](address)`; only the text is translated.
- Empty cells show the German text.

### 11.3 New language with an online translator

Example French. On a PC with Python 3 and `openpyxl`, or directly on the server in the project folder:

1. Create the language: `python3 tools/sprachen.py neu fr "Français"`. This adds the column `fr` to all tables.
2. Export the texts to be translated: `python3 tools/sprachen.py export fr`. This creates `uebersetzung/fr.xlsx` (only column A with the German texts, without keys) and `uebersetzung/fr.zuordnung.json`.
3. Upload `fr.xlsx` to an online translator, e.g. DeepL (**Translate files**) or Google Translate (**Documents**), choose the target language and download the translated file. Do not re-sort or delete any rows.
4. Bring it back: `python3 tools/sprachen.py import fr uebersetzung/fr_uebersetzt.xlsx`. The tool writes the texts into the column `fr` and warns if a placeholder was changed.
5. Check: `python3 tools/sprachen.py pruefen --ausfuehrlich`. Correct the reported cells (broken placeholders, LCD texts that are too long) by hand in Excel.
6. In `texte.csv`, adapt the rows `format.*` for the language, e.g. `%d/%m/%Y` and `,` as decimal separator.
7. Generate the guides: `python3 tools/sprachen.py anleitungen`. This writes `docs/anleitung/fr/`.
8. Restart the web interface (`sudo systemctl restart tapgrid-web`): “Français” appears in the language selection. Also copy the new version to the terminals (8.2).

Commands in the code blocks of the guides are not translated by machine; they appear in the English version until someone fills in the cells by hand. Free online translators limit the file size; in that case export and import separately with `--teil texte`, `--teil bedienung` and `--teil einrichtung`. `python3 tools/sprachen.py liste` shows how complete each language is.

### 11.4 Without the tool: directly in Excel

1. Open `i18n/texte.csv` with Excel (a double-click is enough, special characters are kept).
2. Add a new column on the right and enter the language code in row 1, e.g. `fr`.
3. Select the `de` column, copy it, paste it into the text field of an online translator, copy the result and paste it into the new column from row 2. With very many rows, work in blocks.
4. Enter the name of the language in the row `sprache.name` (`Français`) and adapt the rows `format.*`.
5. Save as **CSV UTF-8 (comma delimited)**. tapGrid recognises semicolon and comma as separators.
6. Run `python3 tools/sprachen.py pruefen`.

The guide tables work the same way; afterwards run `python3 tools/sprachen.py anleitungen`.

### 11.5 Guides, images and PDFs

- The template is the German guides in `docs/anleitung/de/`. After changes there, run `python3 tools/sprachen.py anleitungen`: new or changed paragraphs appear in the tables with an empty translation, unchanged ones keep their translation.
- Images: if an image with the same name exists in `docs/anleitung/bilder/<language>/`, it is used instead of the German one. `python3 tools/screenshots.py fr` creates the screenshots of the web interface and the terminal images with test data in that language (needs Playwright and Chrome, see the top of the file).
- PDFs: `python3 tools/anleitungen_pdf.py` builds both guides for every language into `dist/anleitungen/`. On GitHub the workflow **Anleitungen als PDF** does this on every change under `docs/anleitung/` or `i18n/`.

### 11.6 Limits

- The LCD 1602 only knows Latin letters and German umlauts; accents are dropped (é → e), other scripts appear as “?”.
- The PDF export uses the DejaVu Sans font if it is installed (package `fonts-dejavu-core`, included in Raspberry Pi OS). This also covers Greek and Cyrillic; for Chinese, Japanese or Arabic the font is missing.
- Holidays and break rules follow German law, regardless of the language.

## 12. ESP32 terminal (WiFi)

Instead of a Raspberry Pi, an ESP32 can also serve as a client terminal. Like the Pi clients it records entries on the server via HTTPS with its own token, shows the messages on an LCD 1602 and gives the same signals via LEDs and buzzer. Advantages: parts for about €15, no operating system and no SD card, starts within a few seconds, and buffered entries survive even a power failure in flash memory. There is no touch display in this variant.

| Part | Note |
| --- | --- |
| ESP32 DevKit (ESP32-WROOM-32, 30 or 38 pins) | with USB connector; “ESP32 Dev Module” in the Arduino IDE; smaller and cheaper: ESP32-C3 Super Mini (12.7) |
| RC522 RFID module 13.56 MHz | as for the Pi |
| LCD 1602 with I²C adapter (PCF8574) | address 0x27 or 0x3F |
| I²C level shifter (BSS138, 2 channels) | or remove the pull-up resistors on the LCD adapter |
| LED green and red, 2× 330 Ω, BC547, 1 kΩ, buzzer 5 V | as for the Pi |
| USB power supply 5 V / 1 A and USB cable | micro USB or USB-C, depending on the board |
| Enclosure `gehaeuse_tapgrid_esp32.svg` | 110 × 135 × 38 mm, 2 mm plywood |

### 12.1 Wiring

![Figure 4: Circuit diagram of the ESP32 terminal](../bilder/en/e_esp32_schaltplan.png)

The ESP32 works with 3.3 V, so the RC522 is connected to 3V3. The LCD needs 5 V (pin VIN or 5V, supplied by the USB port), but the resistors on its adapter pull the I²C lines up to 5 V. Put a level shifter in between, or remove the two pull-up resistors on the adapter; the internal pull-ups of the ESP32 are sufficient for the short cable. The GPIO numbers are printed on the board; the position of the pins differs between 30-pin and 38-pin boards.

**ST7789 colour display instead of LCD 1602:** In `config.h` enable the line `#define ANZEIGE_ST7789` and additionally install the libraries “Adafruit ST7735 and ST7789 Library” and “Adafruit GFX Library” in the Arduino IDE. The display sits on the RC522's SPI bus with its own CS and needs neither a level shifter nor I²C. It shows the same screens as on the Pi (Figure 1d); umlauts are transliterated (ä → ae) because the library fonts only know ASCII.

| Display | ESP32 DevKit | ESP32-C3 Super Mini |
| --- | --- | --- |
| VCC, GND | 3V3, GND | 3V3, GND |
| SCL, SDA | GPIO18, 23 (as RC522 SCK, MOSI) | GPIO4, 6 (as RC522 SCK, MOSI) |
| CS | GPIO13 | GPIO9 (instead of LCD SCL) |
| DC | GPIO4 | GPIO8 (instead of LCD SDA) |
| RES | GPIO16 | to 3V3 |
| BLK | GPIO17 | to 3V3 |

Size and orientation are set by `TFT_BREITE`, `TFT_HOEHE` and `TFT_DREHUNG` in `config.h`.

### 12.2 Preparing the server

1. The server certificate must contain the IP address of the server (section 5.5, second parameter of `zertifikat.sh`). The ESP32 cannot resolve `.local` names; it connects via the fixed IP address.
2. In the web interface, create a new terminal under **Terminals** (e.g. “ESP32 workshop”) and note the token.
3. Show and copy the content of `/etc/tapgrid/tls/ca.crt`: `cat /etc/tapgrid/tls/ca.crt`.

### 12.3 Uploading the firmware

1. Install Arduino IDE 2, enter `https://espressif.github.io/arduino-esp32/package_esp32_index.json` under **File → Preferences → Additional boards manager URLs** and install **esp32** by Espressif in the boards manager (version 3.0 or newer).
2. In the library manager, install **MFRC522** and **LiquidCrystal I2C** (Frank de Brabander).
3. Open the folder `client_esp32/tapgrid_esp32/`, copy `config.example.h` to `config.h` and fill it in: WiFi, `SERVER_URL` with the IP address, `NTP_SERVER`, token, name and the content of `ca.crt`.
4. Choose the board **ESP32 Dev Module** and the USB port, **Upload**.
5. The serial monitor (115200 baud) shows the I²C address of the LCD, the version of the RC522, the WiFi address and the time. If the LCD address is not 0x27, change `LCD_ADRESSE` in `config.h` and upload again.

The terminal then shows date, time and “Hold card here”; under **Terminals** it appears as online. The language follows the default language of the server unless `SPRACHE` is set in `config.h`. After changes to the LCD texts in `i18n/texte.csv`, `python3 tools/esp32_texte.py` regenerates the file `texte.h`; then upload the firmware again.

### 12.4 Behaviour in operation

| Situation | Display |
| --- | --- |
| Idle | weekday, date, time; below it the greeting from the settings or “Hold card here” |
| Entry | as on the LCD terminal with a Pi: type, time, name, then today and balance |
| Server not reachable | “Saved” with the time; when idle “Buffered: n”. Up to 300 entries stay in flash and are submitted every 15 seconds as soon as the server answers again |
| No WiFi | “! No WiFi”; the ESP32 reconnects by itself |
| No time | “No time yet”: without the time it cannot buffer; check the NTP server and the network |

Figure 12a shows the firmware flow as a program flowchart: `setup()` runs once after power-on, `loop()` runs continuously afterwards, `karteGelesen()` for every new card. The code is commented in detail in `client_esp32/tapgrid_esp32/tapgrid_esp32.ino`; background information is in `docs/ENTWICKLER.md` (German).

![Figure 12a: Program flowchart of the ESP32 firmware](../bilder/en/e_esp32_ablauf.png)

### 12.5 Enclosure

![Figure 5: Cutting layout of the ESP32 enclosure (110 × 135 × 38 mm)](../bilder/en/e_gehaeuse_esp32.png)

The front is the same as for the LCD variant. The three holding strips are glued to the inside of the back panel: centred behind the RFID area, open end facing down. The ESP32 board serves as a template when gluing. The board lies between the strips with the pin headers facing forward and is secured with a drop of hot glue. The USB cable runs down through the cable opening in the bottom and the cable cover.

### 12.6 Troubleshooting

| Problem | Check / solution |
| --- | --- |
| LCD stays empty or shows boxes | contrast potentiometer on the adapter, `LCD_ADRESSE`, level shifter or pull-ups |
| “! Server offline”, serial monitor reports an SSL error | `ca.crt` pasted completely? Is the IP address in `SERVER_URL` contained in the certificate? Is the time available? |
| “Error HTTP 401” | wrong token or terminal blocked (web interface → **Terminals**) |
| Card is not read | RC522 on 3V3, SPI lines according to the diagram; the serial monitor shows the version (0x00 or 0xFF = wiring) |
| “No time yet” | `NTP_SERVER` must be reachable; chrony on the server allows your own network (4.6) |
| ESP32-C3 Super Mini does not find the Wi-Fi or loses it | `WLAN_SENDELEISTUNG` in `config.h` (12.7); do not fit the header pin at pin 21; move closer to the access point |

### 12.7 ESP32-C3 Super Mini instead of ESP32 DevKit

The ESP32-C3 Super Mini (about 22 × 18 mm, USB-C) is sufficient as well: it has enough memory for HTTPS and the flash buffer and 13 usable GPIOs, of which the terminal needs 10. The firmware is the same; in `config.h` you only enable the line `#define BOARD_C3_SUPERMINI`.

| Connection | ESP32-C3 Super Mini |
| --- | --- |
| RC522 SCK, MISO, MOSI, SDA (CS), RST | GPIO4, 5, 6, 7, 10 – RC522 to 3V3 |
| LCD SDA, SCL | GPIO8, 9 via the level shifter; LCD VCC to 5V |
| LED green, red | GPIO0, 1 (330 Ω each) |
| Buzzer | GPIO3 → 1 kΩ → BC547 |
| leave unused | GPIO2 (boot pin), GPIO20/21 (UART; pin 21 is next to the crystal) |

GPIO8 and GPIO9 are boot pins and must be high at startup; the I²C pull-ups take care of that. In the Arduino IDE select the board **ESP32C3 Dev Module** and set **USB CDC On Boot: Enabled**, otherwise the serial monitor stays empty.

**Wi-Fi:** many Super Mini boards have a weak antenna and lose the connection at full transmit power. The firmware therefore sets 8.5 dBm (`WLAN_SENDELEISTUNG` in `config.h`); with good reception more is possible. If that does not help: leave out the header pin at pin 21, mount the terminal closer to the access point or use a board from a different batch. When buying, make sure the boards have flash memory (some do not).

**Enclosure:** `gehaeuse_tapgrid_c3.svg` (laser) or `gehaeuse/3d/stl/tapgrid3d_c3_*.stl` (3D printing) – like the ESP32 variant, only with a smaller holder for the board, USB-C pointing down.

## 13. Schematics (KiCad)

All circuits are also available as a KiCad project (KiCad 8 or 9) in the folder `schaltplan/kicad/`, with its own part library `tapgrid.kicad_sym`. Connections are made via net labels: identical names are connected. The pin assignment is the same as in chapters 3 and 12; the electrical rules check (ERC) reports no errors.

- **View and print:** `schaltplan/kicad/export/tapGrid_schematics_en.pdf` contains all schematics (German: `tapGrid_Schaltplaene_de.pdf`), plus an SVG file per schematic.
- **ST7789 colour display:** The same three schematics with a colour display instead of the LCD 1602 are called `tapgrid_pi_st7789`, `tapgrid_esp32_st7789` and `tapgrid_esp32c3_st7789`. On the ESP32 the level shifter is not needed because display and RC522 both run on 3.3 V.
- **Edit:** open the matching `.kicad_pro` file (e.g. `tapgrid_pi.kicad_pro`) in KiCad.
- **Regenerate:** the schematics are created by `python3 schaltplan/kicad/kicad_erzeugen.py`; after the push, the workflow “KiCad-Schaltpläne” checks them with KiCad and exports PDF and SVG again.

![Figure 5: Raspberry Pi (terminal or server) with RC522, LEDs, buzzer, LCD 1602 and DS3231](../bilder/en/e_kicad_pi.png)

![Figure 6: ESP32 terminal with level shifter and LCD 1602](../bilder/en/e_kicad_esp32.png)

![Figure 7: terminal with ESP32-C3 Super Mini](../bilder/en/e_kicad_esp32c3.png)

![Figure 7a: Raspberry Pi with ST7789 colour display (display on SPI0 CE1, RC522 on CE0)](../bilder/en/e_kicad_pi_st7789.png)

![Figure 7b: ESP32 terminal with ST7789 colour display, no level shifter](../bilder/en/e_kicad_esp32_st7789.png)

![Figure 7c: ESP32-C3 Super Mini with ST7789 colour display](../bilder/en/e_kicad_esp32c3_st7789.png)

## 14. Mobile clocking with phones

Employees in the field, in the home office or on assembly jobs (abroad too) clock in with their phones. There is no app from an app store: the phone opens the page `https://<server>/mobil/` and puts it on the home screen as a web app. Entries are stored on the phone and transferred as soon as it is back on the company Wi-Fi. **The server stays unreachable from outside**; port 443 is not opened and no VPN is needed.

### 14.1 How it works

- **Pairing:** HR creates a pairing code (8 characters, 24 h, single use). When pairing on the company Wi-Fi, the phone receives its own 256-bit key. The browser stores it as a non-readable key (WebCrypto, `extractable=false`); not even the employee can copy it.
- **Clocking:** every entry gets a sequence number, the phone time in UTC, time zone and UTC offset, the fingerprint of the previous entry (chain) and an HMAC-SHA256 signature.
- **Transfer:** as soon as `/api/mobil/ping` is reachable (i.e. only on the company Wi-Fi) – when the app is opened, when switching back to it, and every minute while it is open. The server recognises entries sent twice by their number.
- **Checks** (`zeit/mobil.py`): signature, unbroken chain, offset between phone clock and server clock since the last connection (changed clock, tolerance 2 min; time zone changes do not count), time before the last transfer, in the future or older than *n* days, order, clock-in/clock-out alternating, work block longer than *n* hours.
- **Acceptance:** inconspicuous entries count immediately and are listed for HR spot checks. Conspicuous ones are recorded as “not validated” with the reason and also appear under **Validation**.
- **Time zones:** both local time (determines the work day and the time shown) and UTC (for duration, breaks and balance) are stored. A shift from 07:30 to 17:15 local time in Shanghai gives 9:45 gross, even though the server is in Germany.

**Limits you should know:** someone who briefly changes the phone clock, clocks in and changes it back before the next connection is not always detected (the offset is the same again); implausible order and gaps are detected, though. This can only be ruled out completely with company phones whose time is locked by MDM. Someone who clears the browser data loses entries not yet transferred (they cannot be forged, but they can be suppressed) – missing times are noticed by the employees themselves. So mobile clocking does not replace trust, but it makes tampering laborious and visible; HR's spot checks are part of it.

### 14.2 Preparing the server

1. **Switch on:** web interface → **Settings** → **Allow mobile clocking with phones**. Adjust the two review limits if needed (default: 30 days, 14 hours).
2. **Root certificate reachable:** `http://<server>/ca.crt` must load the file in the browser. With the package this is set up. With an installation from source before December 2026, run `git pull` once and copy `systemd/nginx-tapgrid.conf` to `/etc/nginx/sites-available/tapgrid` again (5.8).

3. **Choose the address:** phones do not resolve `.local` names reliably. Use the fixed IP, e.g. `https://192.168.178.50/mobil/`. It must be in the certificate (5.5). **Always use the same address** – storage and key belong to the address; with a different address the phone is not paired.
4. **Wi-Fi:** on the company Wi-Fi the phone must be able to reach the server. A guest Wi-Fi with client isolation does not work.

### 14.3 Installing the root certificate on the phone

The phone page needs a secure connection (for the service worker, storage and key). For that the phone has to trust the tapGrid CA. Once per phone, on the company Wi-Fi:

**Android:**

1. In Chrome open `http://192.168.178.50/ca.crt` (with **http**); the file is downloaded.
2. **Settings → Security and privacy → More security settings → Encryption and credentials → Install a certificate → CA certificate** (names vary slightly by manufacturer; search the settings for “certificate”). Confirm the warning and choose `ca.crt` from Downloads.
3. Restart Chrome and open `https://192.168.178.50/mobil/`: no more warning.

**iPhone / iPad:**

1. In **Safari** open `http://192.168.178.50/ca.crt` → **Allow**. “Profile Downloaded” appears.
2. **Settings → Profile Downloaded** (at the top) → **Install**, enter the passcode, confirm **Install**.
3. **Important:** **Settings → General → About → Certificate Trust Settings** → switch on full trust for “tapGrid CA …”. Without this step the warning remains.

The employee then pairs the phone with the code from HR (user manual 3.7) and puts the page on the home screen. This matters on the iPhone: Safari may delete data of websites not used for seven days; web apps on the home screen are exempt.

### 14.4 NFC: clocking with a tag

- **Android (Chrome):** the app shows **Read NFC tag** (hold the company card or any tag to the phone, clock-in/clock-out alternating) and **Write tag**. The latter writes the address `https://<server>/mobil/?stempeln=1` onto a writable NFC sticker (NTAG213/215). Tapping it then opens the app and records an entry right away. Such a sticker can be placed e.g. in the company car or at the home-office desk. Company cards (MIFARE Classic) cannot be written, only read.
- **iPhone:** websites are not allowed to read NFC there. Two ways: (a) use a sticker written as above – when tapped, the iPhone shows a notification, and tapping it opens the page and records an entry; (b) in the **Shortcuts** app → **Automation → New Automation → NFC**, scan the tag, add the action **Open URL** with `https://<server>/mobil/?stempeln=1` and choose **Run Immediately**. The sticker is written once with an Android phone or an NFC app.
- `?stempeln=kommen` or `?stempeln=gehen` instead of `?stempeln=1` always records that type (e.g. two stickers at the front door).

### 14.5 Operation

- **Phone lost or replaced:** HR blocks it under **Mobile clocking** and pairs the new one with a new code.
- **Employee deactivated:** pairing with a new code is no longer possible; block paired phones.
- **Server time:** the phone clock check compares against the server clock. It must be correct (DS3231/time server, 4.5 and 4.6).
- **Log:** pairing codes, pairings, blocking, transfers (number, of which for review) and spot checks are listed under **Log**.
- **Mirroring (5.7):** the mirror service creates the new booking columns (`ts_utc`, `tz`, `utc_offset`, `geraet_id`, `stichprobe`) in the external database by itself. The table `mobile_geraete` is mirrored without key and pairing code.

| Problem | Cause | Solution |
| --- | --- | --- |
| “needs a secure connection (https)” | certificate missing / no full trust (iPhone), or page opened with `http://` | complete 14.3, use the address with `https://` |
| `http://…/ca.crt` does not load | old nginx configuration | 14.2 step 2 |
| Certificate warning despite installed CA | address is not in the certificate | run `zertifikat.sh` again with the IP (5.5) |
| Pairing: “Server not reachable” | phone not on the company Wi-Fi, guest Wi-Fi, server off | check Wi-Fi, open `https://<server>/api/mobil/ping` in the browser |
| Pairing: “Mobile clocking is switched off” | setting off | 14.2 step 1 |
| Many entries “phone clock was changed” | automatic time switched off on the phone, or server clock wrong | switch on automatic time on the phone; check server time (`timedatectl`) |
| “Not paired” after changing the address | storage belongs to the old address | keep using the old address or pair again (transfer open entries with the old address first) |
| NFC buttons missing | iPhone or browser without Web NFC | normal; use Chrome on Android, iPhone see 14.4 |

## 15. Ready-made packages: Windows, Linux PC and Raspberry Pi

All packages are attached to every version under **Releases** in the GitHub project (`https://github.com/franzhefekranz/tapGrid/releases`):

| File | for | contains |
| --- | --- | --- |
| `tapGrid-Setup-<version>.exe` | Windows 10/11 (64-bit) | installer: server with web interface (starts with Windows), terminal program |
| `tapGrid-portabel-<version>.zip` | Windows, no installation | the same to unzip, e.g. onto a USB stick; all data in the program folder |
| `tapgrid_<version>_all.deb` | Debian, Ubuntu, Raspberry Pi OS (PC and Pi) | server behind nginx/HTTPS, terminal program, tools |
| `tapgrid-raspberry_<version>_all.deb` | additionally on the Raspberry Pi | RC522, LEDs/buzzer, LCD 1602, touch terminal without desktop, RTC, offline buffer |

On first start, all packages create the administrator **admin** with a **random password**. The password is in the file `ERSTES_PASSWORT.txt` (location see below) and must be changed at the first login; delete the file afterwards. An update keeps database, configuration and certificates.

### 15.1 Raspberry Pi with the deb package

Installation, roles, configuration and services on the Raspberry Pi: chapters 5 to 8. In addition here:

**Remove:** `sudo apt remove tapgrid-raspberry tapgrid`; the time data in `/var/lib/tapgrid` is kept even with `purge`.

**Switching from an installation from source** (folder `~/tapgrid`, 5.8): install the packages (5.1), then remove the old service files – they take precedence over those from the package –, take over the database and set the role:

```bash
for f in /etc/systemd/system/tapgrid*.service; do sudo systemctl disable --now "$(basename "$f")"; done
sudo rm -v /etc/systemd/system/tapgrid*.service && sudo systemctl daemon-reload
sudo systemctl stop tapgrid-web
sudo cp ~/tapgrid/daten/tapgrid.db /var/lib/tapgrid/tapgrid.db
sudo chown tapgrid:tapgrid /var/lib/tapgrid/tapgrid.db
sudo tapgrid-rolle server-lcd               # or the role of the Pi (5.2)
```

Transfer your own entries from `~/tapgrid/config.ini` (e.g. `[hardware]`, `[terminal]`, `[spiegel]`) to `/etc/tapgrid/config.ini`. Remove an old `crontab` entry for the backup (`crontab -e`); the package backs up by itself (8.1). The certificates in `/etc/tapgrid/tls` remain valid; clients and phones do not need to install anything again. Once everything works, first rename the old folder (`mv ~/tapgrid ~/tapgrid_alt`) and delete it after a few days.

### 15.2 Linux PC (Debian, Ubuntu, Mint)

```bash
sudo apt install ./tapgrid_1.1.0_all.deb
```

The PC is then a server with the web interface at `https://<PC>/`. The terminal program starts from the start menu (**tapGrid Terminal**) or with `tapgrid-terminal`; it works with USB readers (15.5). If the PC should only be a terminal booking on the server: in `/etc/tapgrid/config.ini` enter `modus = client`, `server_url`, `token`, copy the root certificate to `/etc/tapgrid/ca.crt` and run `sudo systemctl disable --now tapgrid-web nginx`.

For PC/SC readers (ACR122U) also run `sudo apt install pcscd python3-pyscard`. With the ACR122U, the NFC kernel module often blocks the reader on Linux: `echo "blacklist pn533_usb" | sudo tee /etc/modprobe.d/tapgrid-acr122u.conf` and reboot.

### 15.3 Windows with the installer

Run `tapGrid-Setup-<version>.exe` (administrator rights). The tasks in the installer:

- **Server on this PC** (default): database, web interface and HTTPS on port 443. Runs as the scheduled task “tapGrid Server” at system start under the SYSTEM account – even without a logged-in user, without a window; after a crash it restarts after one minute.
- **Trust root certificate:** adds the tapGrid CA to Windows so that Edge, Chrome and Firefox do not warn on this PC.
- **Open firewall** for ports 80 and 443: needed for phones, other PCs and terminals.
- **Start terminal at logon** (off): for a clocking PC at the entrance.

At the end the installer shows the first password and opens the web interface. In the start menu under **tapGrid** you find the web interface, the terminal, **Edit configuration**, **Data folder** and the **Root certificate** (for phones and other PCs: copy the file, or open `http://<PC>/ca.crt` on the phone).

| What | Location |
| --- | --- |
| Program | `C:\Program Files\tapGrid` |
| Configuration, database, certificates, first password | `C:\ProgramData\tapGrid` (`config.ini`, `daten\tapgrid.db`, `tls\`, `ERSTES_PASSWORT.txt`) |

After changing `config.ini`, restart the server: Task Scheduler → “tapGrid Server” → End, then Run (or restart the PC). **Update:** install the new installer over the old version. **Uninstall:** Windows Settings → Apps; `C:\ProgramData\tapGrid` with the time data is kept.

If port 443 or 80 is already in use (e.g. IIS), set other ports in `config.ini` under `[server]` (e.g. `https_port = 8443`); the address is then `https://<PC>:8443/`. For phones (chapter 14) the PC needs a fixed IP; at start the server automatically issues its certificate for the current IP addresses and keeps the previous ones.

### 15.4 Windows portable

Unzip `tapGrid-portabel-<version>.zip`, e.g. to `D:\tapGrid` or onto a USB stick, and double-click **tapGrid starten.cmd**. A console window shows the address and the first password, and the browser opens. To stop: close the window. All data (`config.ini`, `daten\`, `tls\`, `ERSTES_PASSWORT.txt`) is in the unzipped folder – recognisable by the file `portabel.txt`. Intended for trying out, demonstrations or a single clocking PC; for permanent operation use the installer.

### 15.5 USB readers on a PC

On a PC (Windows or Linux) the terminal program clocks with a USB reader. The same cards as on the Pi work:

| Property | Value |
| --- | --- |
| Frequency | 13.56 MHz, ISO/IEC 14443 type A |
| Cards/tags | MIFARE Classic 1K/4K (common cards and key fobs), MIFARE Ultralight, NTAG213/215/216, DESFire, MIFARE Plus |
| What is read | only the serial number (UID, 4 or 7 bytes); nothing is written, no key needed |
| **Not** suitable | 125 kHz readers and cards (EM4100/EM4102, T5577, HID Prox) – many cheap “RFID USB readers” are 125 kHz |

Two kinds of readers, set in `config.ini` under `[terminal]`:

- **`leser = tastatur`** (default on a PC): readers that type the number like a keyboard and finish with Enter (search term “13.56 MHz USB reader keyboard emulation”). No driver needed. The terminal window must be in the foreground.
- **`leser = pcsc`**: readers with a PC/SC driver, e.g. **ACR122U**, ACR1252U, Identiv uTrust. Also works when the window is not in the foreground. With several readers, choose the right one with `pcsc_leser = ACR122` (part of the name).

**Notation of the card number:** the RC522 and PC/SC readers deliver the UID as hex, e.g. `A1B2C3D4`. Keyboard readers often type it in decimal with reversed byte order, e.g. `3569595041`. With `uid_format = auto` (default) tapGrid recognises this by itself and tries all notations when clocking – so a card enrolled on the Pi also works on the PC and vice versa. Only if a reader has an unusual output, set the format explicitly: `hex`, `hex_umgekehrt`, `dez` or `dez_umgekehrt`. When assigning a card in the web interface (card number field), the decimal number of a USB reader may be entered as well; it is converted.

**Testing:** open a text editor and hold a card to the keyboard reader – the number appears as text. In the terminal program the status line shows “Keyboard/USB reader active” or “RFID reader ready (ACS ACR122U …)”. An unknown card appears in the web interface under **Cards** and can be assigned there.

**PC as clocking station, server elsewhere:** in `config.ini` set `modus = client`, under `[client]` `server_url` and `token` (create the terminal in the web interface, 5.6), and `ca_datei` pointing to the server's root certificate. If the network fails, the terminal buffers in `puffer.jsonl` in the configuration folder and sends the entries later.

### 15.6 Troubleshooting packages

| Problem | Cause | Solution |
| --- | --- | --- |
| `apt install` reports missing dependencies | package lists outdated | `sudo apt update`, then again |
| “502 Bad Gateway” after installation | service `tapgrid-web` not running | `sudo systemctl status tapgrid-web`, `journalctl -u tapgrid-web -n 50` |
| nginx does not start, port 80 in use | other website/Apache | `sudo ss -ltnp \| grep -E ':80 \|:443 '`; switch off the other service |
| First password lost | – | `sudo cat /var/lib/tapgrid/ERSTES_PASSWORT.txt` or `C:\ProgramData\tapGrid\ERSTES_PASSWORT.txt`; already changed and forgotten: `sudo -u tapgrid tapgrid-server --passwort-zuruecksetzen admin`, or on Windows in a command prompt as administrator `"C:\Program Files\tapGrid\tapgrid-server.exe" --passwort-zuruecksetzen admin` |
| Windows: web interface not reachable | task not running or port in use | Task Scheduler → “tapGrid Server” → History; for testing, start `tapgrid-server.exe` in a command prompt – the messages show the error |
| Windows: browser still warns | certificate not trusted | Start menu → tapGrid → Root certificate → Install certificate → Local machine → “Trusted Root Certification Authorities” |
| `http://<PC>/ca.crt` reports 404 or does not load | port 80 already in use on Windows (IIS, http.sys) | load the root certificate via `https://<PC>/ca.crt` (confirm the warning once) or copy the file from the start menu |
| Keyboard reader does not clock | terminal window not in the foreground, `leser` not `tastatur` | click the window; check `config.ini` |
| Card “unknown” on the PC, known on the Pi | 125 kHz reader or unusual format | check the reader (13.56 MHz?); compare the number shown in the editor with the UID in the web interface, set `uid_format` explicitly |
| PC/SC: “No PC/SC reader found” | driver/service missing | Windows: manufacturer's driver; Linux: install `pcscd`, block `pn533_usb` for the ACR122U (15.2) |
