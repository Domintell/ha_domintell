# Domintell Integration for Home Assistant

This integration allows Home Assistant to connect and interact with Domintell home automation installations. It provides control and monitoring of various Domintell devices, enabling seamless integration into your smart home ecosystem.

## High-Level Description

Domintell is a robust and flexible home automation system known for its reliable wired technology. This integration bridges the gap between your Domintell installation and Home Assistant, allowing you to control lights, switches, sensors, and more through the Home Assistant interface.

## Installation

### Prerequisites

- A functioning Domintell installation with a network interface (e.g., a Master or a DNET).
- Home Assistant installation.
- Knowledge of your Domintell system's configuration, including module addresses.

### Enable the API

You have to enable the local API to allow Home Assistant to communicate with your Domintell installation. Do this in GoldenGate application:

- **NewGen DGQG without DNET02 (DGQG02/04/...):**
  Domintell Pilot/LightProtocol on WebSocket (17481/tcp) must be enable in the
  parameter dialog of the DGQG02/04/... module.

- **NewGen DGQG with DNET02 (DGQG02/04/...):**
  Domintell Pilot/LightProtocol on WebSocket (17481/tcp) must be enable in the
  parameter dialog of the DNET02 module

### Installation Steps

1. **Using the Home Assistant Marketplace (Recommended - HA 2026.11.0+):**
   - Navigate to the **Marketplace** in Home Assistant
   - Search for **"Domintell"** in the Integrations section.
   - Click **Install** and restart Home Assistant.
2. **Using HACS (Legacy - HA versions prior to 2026.11.0):**
   - Open **HACS** in your Home Assistant instance.
   - Search for **"Domintell"** in the Integrations section.
   - Click **Install** and restart Home Assistant.
3. **Manual Installation:**
   - Download the latest release from the GitHub repository.
   - Copy the `domintell` folder into your Home Assistant's `custom_components` directory.
   - Restart Home Assistant.

## Configuration

To add the Domintell integration to your Home Assistant instance, use this My button:

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Domintell&repository=ha_domintell&category=Integration)

Domintell bridges can be auto-discovered by Home Assistant. If an instance was found, it will be shown as Discovered. You can then set it up right away.

### Manual configuration steps

If it wasn’t discovered automatically, don’t worry! You can set up a manual integration entry:

- Browse to your Home Assistant instance.
- Go to Settings > Devices & Services.
- In the bottom right corner, select the Add Integration button.
- From the list, select Domintell.
- Follow the instructions on screen to complete the setup.

### Installation Parameters

During installation, you will be prompted for:

- **Host:** The IP address or hostname of your Domintell bridge (Master or DNET).
- **Username:** (Optional) The username to connect to your Domintell system.
- **Password:** (Optional) The password to connect to your Domintell system.

If your Domintell installation is configured with a password, you will need to provide the correct username and password during the installation process.

The account must have the **Administrator** role in GoldenGate. Since PROG M 43.7, an account with the **Viewer** (read-only) role can only read the configuration and the statuses: Home Assistant shows the states, but every command (lights, switches, shutters, thermostats, device actions...) is refused by the gateway.

## Supported Devices and Features

This integration supports the following Domintell modules:

- **Masters:**
  - DGQG02
  - DGQG04
- **Network interface:**
  - DNET01
  - DNET02
- **Power supply:**
  - DALI04
  - DALI05
- **Inputs:**
  - DDIR01
  - DISM04/08/20
  - DAXPB01/02/04/06
  - DAXPBLCD01/02
  - DNIPB01/02/04/06
  - DNKPB04/06
  - DPBC01/02/04/06
  - DPBL01/02/04
  - DPBR02/04/06
  - DPBRLCD02
  - DPBRT02/04/06
  - DPBTLCD01/02
  - DPBU01/02/04/06
- **Outputs:**
  - DBIR01
  - DMR01
  - DMR02
  - DTRP01
  - DMV01
  - DLED01
- **Dimmers:**
  - DDIM01
  - DOUT10V02
  - DRGBW01
- **Shutters:**
  - DTRP02
  - DTRV01
  - DTRVBT01
- **Output interface:**
  - DLB01
  - DDIMLV01
  - DDMX01
  - DDMX02
  - DINTDALI01
  - Airco ModBus module
  - Generic ModBus module
- **Sensors:**
  - DTEM01/02
  - DIN10V02
  - DMOV01/02/05
  - DMOV06
  - DMOV07
  - DWIND01
  - DFAN01 (Read Only)
  - DPBRTHERMO01
  - DELEC01
- **Screens:**
  - DTSC02/04
  - DTSC05
- **Others:**
  - DAMPLI01
  - DOORSTATION
- **Features:**
  - Scene
  - Group
  - Variable
  - System Variable
  - Thermostat
  - Execute links: run the links of push buttons, inputs, motion detectors and gestures
- **Comming soon:**
  - DMONOELEC01

## Unsupported Devices and features

- **Devices never supported:**
  - DGQG01
  - DVIP01
  - DVIP02
  - DINTMB01
  - MBDEV01
  - DETH02
  - DRS23201
  - DRS23202
  - DLCD01
  - DLCD03
  - DTSC01/03
  - DIREMIT01
  - DTRIELEC01

- **Features:**
  - Camera
  - Clock
  - Zone
  - Radio
  - Temperature profile

## Known limitations

- **Doorstations:** Only Doorbird devices are supported, Ring Bell events and electric strike control are functional. Video and audio streaming support are outside the scope of this integration.
- **Airco ModBus modules:** Control of the vanes is not currently supported.
- **Shutter modules:** The position information showed in Home Assistant is not accurate. Currently, modules do not provide this information. When the shutter is moving, the position is 50%. If the shutter is stopped, after an upward movement, the position will be 90%, after a downward movement the position will be 10%.
- **Variables:** Variables defined as "Master Only" are not exposed in Home Assistant.
- **System variables:** Presence simulation is currently not available for NewGen Masters.
- **Push buttons:** Depending on the configuration of your Domintell system within the GoldenGate software and the overall installation setup, not all press types are available.
  - **Example:** If the installation does not have a DNET02 and the push button module is a legacy module, it is not possible to distinguish between a long press and a short press. Only device trigger "push" is usable.
- **Thermostat:**
  - For legacy modules, the status update may occur in two steps.
  - The available modes and presets follow the configuration made in GoldenGate. A mode or preset hidden in the configuration is not shown in Home Assistant. If the "off" mode is hidden, the thermostat cannot be turned off or on from Home Assistant.
  - In "heat/cool" (mixed) mode, only the low (heating) and high (cooling) setpoints can be changed. A single target temperature is refused: automations and voice assistants must use `target_temp_low` and `target_temp_high`.
  - In "off" mode, the setpoints cannot be changed.
  - The setpoint limits and step come from the configuration (PROG M 37.0 or later). A setpoint outside these limits is refused. With an older PROG M, the default limits are used (heating 10.0 to 30.0 °C, cooling 20.0 to 40.0 °C, step 0.5 °C).
  - With a configuration generated by PROG M 42.0 to 42.3.1, the "auto", "dry" and "fan only" modes may be shown on classic temperature sensors that do not support them. Generate and send the configuration again with PROG M 42.3.2 or later.
- **Device actions (Domintell links):**
  - An action is offered only for the links programmed in GoldenGate: none for an input without link, a short press only for "short push" links, a short and a long press for "long push" links. Gestures offer up and down only.
  - A long press lasts 0.3 s by default (minimum 0.3 s). Its duration can be set in the action, for example to dim a light for a given time.
- **DFAN01:** Changing mode or speed has no effect. This module is driven by a sensor and its temperature profile.
- **DGQG01:** Compatibility with masters DGQG01 in association with the DNET01 module is not longer guaranteed.
- **Colour lights (DRGBW01, DDMX01, DDMX02):**
  - Home Assistant shows the colour at full value and the brightness on its own. Without an intensity channel (DRGBW01, DMX RGB and RGBW), the brightness scales the colour. With an intensity channel (DMX RGBI and RGBWI), the brightness is the intensity channel, and the white channel is scaled by the integration, because the intensity channel does not act on white.
  - The HSV control of the DRGBW01 is not used: the light is controlled with its R, G, B and W channels.
  - Each DMX slave is one light in Home Assistant. On a DDMX01, the light type follows the roles of its channels set in GoldenGate (RGB, RGBI, RGBW, RGBWI, or brightness only), in any order.
  - A DMX slave whose channels do not make a colour light (for example two intensity channels, or three red channels) has a single brightness: all its channels are always set to the same level. To control them separately, configure them as separate DMX slaves in GoldenGate.
  - A DDMX02 slave with no type in GoldenGate (type 0) is an on / off light only, and a warning is logged. Set its type in GoldenGate to control its colour or brightness.
  - The DDMX01 and the groups of DRGBW01 or DMX outputs only accept commands channel by channel. A colour change sends one command per channel, so the light may show intermediate colours for a moment.
  - While the colour cycle of a DDMX01 is running, Home Assistant keeps the last known colour. The colour cycle cannot be started or stopped from Home Assistant.

## Troubleshooting

You can’t find your bridge or there is an error during inclusion. This can be caused by the following:

- **Connection Issues:**
  1.  Verify the IP address/hostname of your Domintell bridge. Check your network connectivity.
  2.  If the bridge and the Home Assistant instance are on different networks, ensure that the network configuration allows communication between them. This may involve configuring port forwarding, firewall rules, or VPN settings.
  3.  If your bridge is a Master, only two simultaneous connections are allowed, check that there are no other applications currently connected to your installation

It may happen that a module they won’t show up in the integration setup. This can be caused by the following:

- **Module not appearing in the list:**
  1.  The module has not been added to the Domintell installation. Add the module via the GoldenGate configuration software.
  2.  The module is not properly powered or connected to the communication bus.
  3.  The module is currently not supported by this version of the integration.
  4.  The module is not supported by your current master OS version. Updating to the latest version is required.
  5.  An error occurred while retrieving the module list. Check the Home Assistant log file.

## Remove integration

This integration follows standard integration removal.

TO REMOVE AN INTEGRATION INSTANCE FROM HOME ASSISTANT

- Go to Settings > Devices & services and select the integration card.
- From the list of bridges, select the integration instance you want to remove.
- Next to the entry, select the three-dot menu. Then, select Delete.
