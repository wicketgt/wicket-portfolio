# Classroom Game Servers â€” How to Join

**Server:** `<classroom-lan-server-ip>` â€” all four servers run on the same classroom PC/network. You must be on the same wired network to join. No VPN needed.

| Game | Address to enter | Version you need | Password |
|---|---|---|---|
| Garry's Mod | `<classroom-lan-server-ip>:27015` | Current Steam version | `[redacted - ask the server admin]` |
| Minecraft (Paper survival) | `<classroom-lan-server-ip>:25566` | **Java 1.16.5 exactly** | None (sign in with Microsoft account in launcher) |
| Halo CE | `<classroom-lan-server-ip>:2302` | Custom Edition **1.0.10 patched** | None |
| Luanti (VoxeLibre) | `<classroom-lan-server-ip>` port `30000` | Current Luanti client | First join: `[redacted - ask the server admin]`, then set your own |

## 1. Garry's Mod

**Download:** Steam â€” Garry's Mod (search Steam, or `store.steampowered.com/app/4000`). You must own it on Steam.
**Server name:** Class GMod Sandbox | **Map:** gm_construct (Sandbox) | **Password:** `[redacted - ask the server admin]`

1. Install Garry's Mod from Steam and launch it once so it finishes downloading.
2. Main menu â†’ **Servers** â†’ **LAN** tab â†’ refresh and find **Class GMod Sandbox**, or **Favorites** â†’ Add server `<classroom-lan-server-ip>:27015`.
3. Join and enter the password `[redacted - ask the server admin]` when prompted.
4. Console alternative: press `~` in game, then `password [redacted - ask the server admin]` and `connect <classroom-lan-server-ip>:27015`.

## 2. Minecraft â€” Paper Survival (1.16.5)

**Download:** Official Minecraft Launcher from `minecraft.net`, or Lunar Client from `lunarclient.com`.
**Server name:** Class Paper 1.16.5 Survival (LAN) | **Mode:** Survival, normal difficulty

**Don't own a copy of Minecraft?** Come to William â€” he may have a spare copy to sort you out, or be able to help fix your install.

1. Install the launcher and sign in with your Microsoft account (you must own Minecraft Java).
2. **Select version 1.16.5 exactly** (Lunar: version selector on the Play screen; official launcher: create/select a 1.16.5 installation). Wrong version = instant disconnect.
3. Multiplayer â†’ **Add Server** â†’ Server Address: `<classroom-lan-server-ip>:25566` â†’ Done, then Join.
4. First connection may take a bit while the world loads around you â€” that's normal.

## 3. Halo: Combat Evolved â€” Custom Edition

**Guide:** `haloce.org` | **Server name:** Class Halo CE | **Maps:** bloodgulch â†’ hangemhigh â†’ chillout (Team Slayer)

Halo CE is a free download for owners of Halo PC â€” the installer asks for your Halo PC product key during setup. Use a different key for each PC. Write your key in by hand below; never share it in chat or photos of this sheet.

**Need a Halo CE product key?** Come to William â€” he may be able to help you get set up.

**Your Halo PC product key (fill in by hand):** ________________________________

1. Download the installer: `http://vaporeon.io/hosted/halo/original_files/halocesetup_en_1.00.exe`
2. Run it, enter YOUR product key when asked, skip GameSpy Arcade if offered. No CD drive needed.
3. Then download and run the 1.0.10 patch: `http://vaporeon.io/hosted/halo/original_files/update_installers/haloce-patch-1.0.10.exe`
4. Launch Halo Custom Edition â†’ Multiplayer â†’ Join Game â†’ **LAN** tab and refresh for **Class Halo CE**, or use Direct IP / in-game console (`~`): `connect <classroom-lan-server-ip>:2302`
5. Optional (fixes widescreen/resolution on modern PCs): Chimera mod from `github.com/SnowyMouse/chimera/releases` â€” back up `Strings.dll` to `strings-old.dll` first, then copy Chimera's `strings.dll`, `chimera.ini` and `fonts` into the Halo CE folder and set 1920Ã—1080 windowed/borderless in `chimera.ini`.

Note: Halo PC (retail) and Minecraft: Master Chief Collection cannot join a Halo CE server â€” you need Halo **Custom Edition 1.0.10** itself.

## 4. Luanti â€” VoxeLibre (free)

**Download:** `https://www.luanti.org/downloads/` (Windows, free & open-source, no account needed)
**Server name:** Class VoxeLibre | **Game:** VoxeLibre (survival sandbox, Minecraft-like)

1. Install Luanti from the link above.
2. Multiplayer / Join Game â†’ Address: `<classroom-lan-server-ip>`, Port: `30000`, pick a username.
3. First join password: `[redacted - ask the server admin]`. Then in-game set your own with `/setpassword` (ask in chat if unsure of the exact command syntax).
4. If it offers to download the VoxeLibre game/content from the server, say yes â€” that's normal.

## Troubleshooting

- **"Server not found" in a list:** LAN lists use broadcast discovery and can be flaky. Use the direct address/port above (Favorites / Add Server / Direct IP / `connect`) â€” that always works on this network.
- **Wrong-version disconnect:** Minecraft must be **1.16.5 exactly**; Halo CE must be **1.0.10 patched**.
- **Can't reach anything:** confirm you're plugged into the classroom network (same wire as the server PC). The server is `<classroom-lan-server-ip>` only â€” no VPN, no internet needed to join.
- **Still stuck?** Ask the server admin â€” they'll sort you out.

*Class-internal sheet â€” keep it in the classroom. Server addresses/password above are for this LAN only.*
