# Knit

One app that connects your laptop, your phone, your tablet and more: shared storage, input, output, screen and use. In the same Wi-Fi everything stays in it. If you switch it on, the same works over the internet. There is no account.

From the phone or tablet:
- see and control the laptop (1080p, about 40 pictures a second, or 60 with a switch in the settings), by touch or like a touchpad, with all special keys
- be an **extra screen** of the laptop (up to 60 pictures a second)
- be its **touchpad and keyboard**. The laptop sees a real mouse and keyboard, so it works on the lock screen too
- be its **microphone**, **camera** or **loudspeaker**
- set the laptop's volume with the phone's **volume buttons**, also with the phone's screen dark
- set volume, brightness, music; lock, sleep, switch off; start commands that you wrote yourself
- send files (Share, "Send with Knit") and the clipboard

From the laptop: see and control the phone with mouse and keyboard, send files (window, drag and drop, or right click in Files: Scripts, "Send with Knit"), send text and links, make it ring, see its battery and notifications.

Phone and tablet can do the same with each other, through the laptop or, when it is off, directly.

## New in version 5: out of reach, together, and without the laptop

**A phone that nobody is near.** Your phone charges in another room and you want to play its game on the laptop: open its screen without a tap on the phone, with sound. The mouse is the finger, Ctrl and the wheel (or the wheel button in the bar) zooms with two fingers.

- Set up once for each phone: Knit on the laptop, menu of the phone, *Use it from afar…*. It shows the steps: Developer options, *Wireless debugging*, a code of six digits. With a USB cable it needs no code.
- Then choose **on the phone** who may do it: Settings, *When I am not near it*. Nobody may at first. All others still have to be allowed on the phone each time.
- Afterwards switch *Wireless debugging* off again if you like, but leave *USB debugging* on. After the phone was restarted, switch *Wireless debugging* on once, and Knit starts the rest itself.
- A locked phone stays locked: you type its PIN from afar. When you are done, it is dark and locked again if it was before.
- Knit's helper runs with the rights that Android gives to "debugging". It obeys Knit only. *Switch it off completely* ends it. Some bank apps do not start while USB debugging is on.

**Use them together.** The laptop's programs, the tablet as its screen, the phone as its mouse, sound where you sit: choose it once, give it a name, start it with one press from any of them. *Use them together*, on the laptop and on the phone.

**Without the laptop.** When the laptop is off, phones and tablets connect to each other after about ten seconds: screens, touch, files, clipboard, sound, cameras. One of them stands in for the laptop; within half a minute after it is back, it takes over again. They must have been connected to the laptop once with version 5; it introduces them to each other, each pair with a key of its own. This works in the same Wi-Fi; *Without the laptop, also over the internet* in the settings of the phone (off at first) makes it work from anywhere. Keyboards and mice of one phone on another, and *Use them together*, need the laptop.

## New in version 4: shared storage, and over the internet

**Storage.** What is stored on one device can be opened on every other: folders, **pendrives, memory cards and USB disks**, whatever is plugged in where.

- Phone: button *Storage* on the laptop's card. It shows every device; tap through to a pendrive in the laptop, open a file, or hold to choose several, *Copy* or *Move*, go to any folder of any device, *Copy it here*. *Take it out safely* works from there too.
- Laptop: the folder button of a device; *Copy to a folder or pendrive*, or lift files from one device and drop them on another. A second computer has the same list, "Storage there".
- Browser page (iPhone, Windows, TV): tab *Storage*: open, download, upload, copy between devices. The laptop asks you first.
- In other Android apps: "Open" and "Save" show the laptop as a place.
- A phone shares nothing until you say so: Settings, *Shared folders*, choose folders or *Whole storage* (with its card or stick). The laptop shares Downloads and what is plugged in; more folders, or no drives: Settings, This laptop.
- What is copied is checked with a checksum. Too little space is said before it starts. Hidden files and everything outside the shared places stay closed.

**Over the internet.** Settings, Connection, *Over the internet*. It is off at first. Devices that are connected at home learn the way by themselves; a new code contains it as well. Then phone, tablet or second computer connect from any network, also over mobile data: storage, screen, sound, input, everything. The picture adapts to a slow line, sound is packed.

- The devices find each other by a public key and connect directly where the routers allow it. If not, the data goes through relays of n0 (the makers of iroh). It is encrypted from end to end: a relay sees internet addresses and amounts, not contents.
- The key only finds the laptop. To get in, a device must have been paired.
- The browser page works in the same network only.

## New in version 3: everything plugs into everything

Page **Connections**, on the laptop, on every phone and in the browser. It lists every camera, microphone, loudspeaker, screen, keyboard, mouse and controller of all your devices. Press + (on a phone: tap it) and choose where it shall work. Any number of devices, both directions, several at once.

| What | Can go to |
| --- | --- |
| Microphone | a loudspeaker of any device; the laptop's programs, as a microphone |
| What a device plays | the loudspeaker of any device. "Only there" makes a phone a loudspeaker in the laptop's sound settings |
| Camera (each lens) | the screen of any device; the laptop's programs, as a camera |
| Screen | any other screen |
| Keyboard, mouse | any other device. **Ctrl Alt K** brings them back and there again |
| Controller | games on the laptop |

- What is plugged in or pulled out appears and goes by itself. A connection stays wanted: when the thing is there again, it goes on.
- The owner is asked before a microphone or camera is used, and always sees that it is in use.
- **A device without the app** (iPhone, a Windows computer, a TV): "Add a device", *Show how* under "Without the app". Open the address in a browser and type six digits. The browser warns once, because the laptop signs its own certificate.
- **A second Linux computer:** install Knit there, then "Make this computer part of another one", or `knit join`.

What cannot be done: Android and browsers do not let any app add a microphone or camera to *other* apps, so there a laptop's camera or microphone is seen and heard in Knit only. To use a phone's keyboard or mouse elsewhere, its Knit page stays open.

## New in version 2

**The laptop's own apps, from the phone.** Card *Apps on the laptop*: Ubuntu Doctor, Earmark, Downpour, Shift VPN, Cueline, Castaloud, Paintbox, Notekeep, Anyform, Folio (when open) and Passalong show their most useful buttons there. Knit only shows and passes on; each app does its own work and its own checks. *Short texts* takes a backup of Codeword Fill, or texts you type.

**The phone as a tool**
- **Pen:** a drawing tablet with pressure. **Touchpad:** choose what three fingers do. **Controller:** sticks, triggers, own buttons, tilting. **Presenter:** next, back, timer, dark screen.
- **Terminal** of the laptop. **Files** of the laptop: look, fetch, rename, sort, and shared folders of the phone the other way round.
- **Camera** with light, zoom, turn and a sharper picture on demand; **microphone** with noise filter and a loudness bar; the phone's own sound on the laptop.
- One picture from the phone's camera, a page from Scanleaf, or a photo goes straight to the laptop.

**Seeing the screen:** quality by purpose (little data, balanced, best, games, reading), only a part of the screen, several monitors, zoom by pinching, extra screen on any side and in any size. **Record** the laptop's screen (with sound) or a phone's screen (without sound); films are in Videos, Knit.

**Workspaces:** apps, files, pages, volume, a profile and more with one press, shown before they start, and *Back to how it was*. **Rules:** "when my tablet connects", "at 9 on weekdays", "battery under 20 %", then do this. **Ask in words:** "open vs code and turn the volume to 30"; it shows what it understood before it does it. This works without any AI service.

**Inbox and history:** everything that came, clipboard history (passwords are left out), kept notes, notifications with answering.

**Who may do what:** for each device: files, clipboard, sound, screen, hands, apps, power: *always*, *ask*, or *no*; for some hours only, or as a guest. *Private apps* hide the picture while they are open. Pairing also works without a camera: both screens show the same six digits. `Ctrl Alt P` in the window, or `knit cut` anywhere, stops everything at once.

**From elsewhere:** an address that also works from outside (your VPN or a forwarded port), and a direct link when there is no router. (Since version 4 there is an easier way, see above.)

In the terminal: `knit send FILE…`, `knit space NAME`, `knit cut`, `knit state`.

## Start

1. Laptop: `./install.sh` (no password needed), then open **Knit** from the menu.
2. Phone, tablet: install `Knit.apk` (Android 8 or newer).
3. Laptop: **Add a device**. Phone: **Scan the code**.

They find each other again by themselves. No common Wi-Fi? Switch on the phone's hotspot and connect the laptop to it.

The laptop has a firewall? "Add a device" then shows a button that lets your devices in, from home networks only.

## Three things need a switch once

- **Phone as camera:** Knit on the laptop, menu, "Phone as camera", *Set up*. It loads the kernel's own module for virtual cameras and asks for your password. Then choose "Phone camera" in your video app.
- **Control the phone from other devices:** Knit on the phone, settings, "Let my devices control this one". Android calls this Accessibility. If it says "Restricted setting": app page of Knit, three dots, "Allow restricted settings".
- **Phone notifications on the laptop:** the same page, "Show notifications on the laptop".

Each time a phone's screen is to be shown, Android itself asks on that phone, unless you have set that phone up for use from afar.

## Safety

A paired device can control the laptop completely, like someone who sits at it. Pair only your own. The code works once and for five minutes; everything is encrypted (TLS), and each device keeps the fingerprint of the laptop, so nobody in the same Wi-Fi can pretend to be it. "Forget this device" locks one out at once.

## Limits

- "Smoother picture" is off at first. It rearranges GNOME's screens while you watch. An early version of it crashed GNOME when two devices watched at once. That is fixed and was tried many times, but only on a hidden test desktop, not on a real graphics card. If GNOME ever crashes, all open programs close, so save your work before the first try.
- GNOME on Wayland is needed (Ubuntu 24.04 or newer). Made and tested on Ubuntu with GNOME 50.
- How smooth it is depends on the Wi-Fi: use 5 GHz. The button with the bars in the picture shows pictures per second and delay.
- Films with copy protection and bank apps stay black, the system does that.
- To type into apps on Android 12 and older, the text field is rewritten as a whole.
- "Wake it up" on the phone works only if the laptop's network card listens while it sleeps. Many Wi-Fi cards do not.
- Files over 4 GB do not fit on a pendrive with FAT32; Knit says so. For people far away use Passalong.
- The way over the internet needs a 64-bit phone (nearly all since 2017) and, on the laptop side, x86-64.
- An Android app cannot open other apps' private folders (`Android/data`), not even with *Whole storage*.
- The pen's pressure needs a pen or a screen that measures it; a finger draws with even pressure.
- The direct link without a router was built but not tried on real devices.
- An iPhone cannot be controlled, neither by Knit nor by others.
- *Use it from afar* was tested on Android 15 only. Phones of Xiaomi, Oppo and Vivo have one more switch in the Developer options, such as "USB debugging (Security settings)"; without it touch may not work.
- Playing over the internet has the delay of the way there and back. For quick games use the same Wi-Fi.

Remove: `./install.sh remove`

## Build and test

`android/build.sh` builds the app with the tools of App Builder. `tests/go.sh tests/hub.py` tests the hub with a phone made of Python; `app1.py` to `app11.py` and `ui.py` use the real app on an emulator.

GPL 3. The code reader is from ZXing (Apache 2.0). The way over the internet: dumbpipe and iroh by n0 (MIT or Apache 2.0), adb from the Android platform tools (Apache 2.0), JNA (Apache 2.0 or LGPL), Kotlin coroutines (Apache 2.0).
