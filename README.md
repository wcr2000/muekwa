<p align="center">
  <img src="brand/banner.svg" width="840" alt="MueKwa. Say it. Your right hand on the desktop does it.">
</p>

# MueKwa (มือขวา)

**MueKwa คือผู้ช่วยที่ทำงานบนคอมพิวเตอร์แทนคุณ** พูดหรือพิมพ์สิ่งที่อยากให้ทำ แล้วมันจะคลิกและพิมพ์ในโปรแกรมให้
ใช้ได้บน macOS, Windows และ Linux เลือกโมเดลเองได้ รวมถึงโมเดลที่รันบนเครื่องหรือ server ขององค์กรคุณ

*MueKwa ("right hand" in Thai) is a desktop agent for macOS, Windows and Linux. Say or type a task, and it clicks and
types through your apps to do it, with any model, including one on your own server.*

<p align="center">
  <b><a href="#download">Download</a></b> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-leaves-your-computer">Privacy</a> ·
  <a href="docs/README.md">Guides</a> ·
  <a href="UPSTREAM.md">Upstream</a>
</p>

> [!WARNING]
> ยังเป็นรุ่นทดลอง โปรแกรมนี้เห็นหน้าจอและกดแทนคุณได้ ให้เฝ้าดูตอนใช้งาน กด **Esc สองครั้ง** เพื่อหยุดทันที

## Download

<p>
  <a href="https://github.com/wcr2000/muekwa/releases/latest/download/MueKwa-macOS.dmg"><img src="brand/download-macos.svg" width="260" alt="Download MueKwa for macOS 14 or later on Apple silicon (DMG)"></a>
  <a href="https://github.com/wcr2000/muekwa/releases/latest/download/MueKwa-Windows-setup.exe"><img src="brand/download-windows.svg" width="260" alt="Download MueKwa for Windows x64 (setup .exe)"></a>
  <a href="https://github.com/wcr2000/muekwa/releases/latest/download/MueKwa-Linux.deb"><img src="brand/download-linux.svg" width="260" alt="Download MueKwa for Linux x64 (.deb)"></a>
</p>

ปุ่มใช้ได้เมื่อมี [release](https://github.com/wcr2000/muekwa/releases) แรกแล้ว ก่อนหน้านั้นให้ [build เอง](docs/building.md)
ตัวติดตั้งยังไม่ได้ผ่านการรับรองจาก Apple หรือ Microsoft ระบบจึงเตือนตอนเปิดครั้งแรก ([วิธีติดตั้ง](docs/install.md))

**ตรวจไฟล์ก่อนติดตั้ง:** เก็บ [SHA256SUMS](https://github.com/wcr2000/muekwa/releases/latest/download/SHA256SUMS)
ไว้โฟลเดอร์เดียวกับตัวติดตั้ง แล้วรัน

| System | Command | Expected result |
| --- | --- | --- |
| macOS | `shasum -a 256 -c --ignore-missing SHA256SUMS` | `MueKwa-macOS.dmg: OK` |
| Linux | `sha256sum -c --ignore-missing SHA256SUMS` | `MueKwa-Linux.deb: OK` |
| Windows | `Get-FileHash MueKwa-Windows-setup.exe -Algorithm SHA256` | The hash in `SHA256SUMS` (the comparison ignores case) |

## Quick start

### Run your first desktop task

1. ติดตั้งแล้วเปิด MueKwa
2. เลือกผู้ให้บริการโมเดล หรือเลือก **Other server** แล้วใส่ที่อยู่ server ของคุณ ([โมเดล](docs/models.md))
3. บน Mac ให้สิทธิ์ **Accessibility** และ **Screen Recording** ตามที่หน้าจอบอก
4. พิมพ์งานสั้น ๆ เช่น "เปิดเครื่องคิดเลข คำนวณ 12 × 7"

ลองจากโค้ดโดยไม่ต้องมี API key และไม่กดอะไรจริง:

```bash
git clone https://github.com/wcr2000/muekwa && cd muekwa
scripts/start.sh --demo
```

ตรวจความพร้อมของเครื่อง: [Setup check](docs/setup-check.md)

## What leaves your computer

งาน ข้อความบนหน้าจอ และภาพหน้าจอจะถูกส่งไปที่โมเดลที่คุณเลือก ถ้าใช้โมเดลในเครื่องหรือ server ขององค์กร ข้อมูลส่วนนี้จะไปแค่ที่นั่น
การพูดบน Windows ใช้ระบบของ Microsoft ซึ่งอาจส่งเสียงออกไป รายละเอียดทั้งหมดอยู่ใน [Privacy](docs/privacy.md)

## How it works

หน้าต่างโปรแกรมเขียนด้วย [Tauri](https://tauri.app) และคุยกับ agent ภาษา Python ซึ่งสั่งงานเครื่องผ่าน openJiuwen
ดู [Architecture](docs/architecture.md) และ [Contributing](CONTRIBUTING.md)

## Acknowledgements

MueKwa พัฒนาต่อจาก **[openSkydive](https://github.com/ThinkFlowLab/openSkydive)** (Apache-2.0) โดย ThinkFlow Lab และผู้ร่วมพัฒนา
และยัง [ดึงการปรับปรุงจากเขามาต่อเนื่อง](UPSTREAM.md) โปรเจกต์นี้ไม่มีความเกี่ยวข้องกับ ThinkFlow Lab หรือ OpenAI

- [openJiuwen computer-use](https://github.com/openJiuwen-ai/computer-use) (Apache-2.0): ตัวควบคุมเมาส์ คีย์บอร์ด และหน้าจอ
- [GUI-Actor](https://github.com/microsoft/GUI-Actor) (MIT, Copyright (c) 2025 Microsoft): โมเดลหาตำแหน่งบนหน้าจอ

## License

[Apache-2.0](LICENSE) ดูที่มาและการแก้ไขใน [NOTICE](NOTICE)
