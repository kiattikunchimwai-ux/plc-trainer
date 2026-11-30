# บันทึกการเปลี่ยนแปลง / Changelog

<!--
รูปแบบ (tools/make_release.py อ่านส่วนของเวอร์ชันใน plc_game/__init__.py):
## <เวอร์ชัน> — <ปี ค.ศ.-เดือน-วัน>
### th
- ข้อแรกจะใช้เป็นข้อความสั้นในหน้า About (ปุ่มเช็กเวอร์ชัน)
### en
- First bullet is the short note shown in the About dialog
-->

## 1.2.0 — 2026-12-01
### th
- ชื่อใหม่ Logiq · เดินสายไฟจริงบนผัง (ไฟ DC / 1 เฟส / 3 เฟส) · อุปกรณ์ตามยี่ห้อ · IoT · ส่งออก Excel/PDF · อัปเดตในโปรแกรมได้
- ชื่อและโลโก้ใหม่ Logiq (Control Lab) — ผัง ด่าน และคะแนนจากรุ่นเดิมย้ายมาให้เอง
- ดาวน์โหลดได้ทั้งตัวติดตั้ง (Setup.exe) และไฟล์เดียว (portable.exe) · มีเวอร์ชันใหม่ขึ้นปุ่ม ⬆ กดอัปเดตในโปรแกรมได้เลย
- เดินสายไฟ: ปุ่ม 🔌 เดินสาย อยู่ที่แท็บหน้าแรก ลากจากขั้วไปขั้ว ผังทำงานตามสายจริง · ลากปรับแนวสายได้ คลิกขวาเพิ่มมุมหัก/จัดแนวอัตโนมัติ · 📟 มัลติมิเตอร์วัด 24 / 220 / 380 V
- แหล่งจ่ายไฟใหม่: DC ปรับแรงดัน 5/12/24 V, 1 เฟส 220 V, 3 เฟส 380 V · ตัว PLC เลือกรุ่นได้ FX5U, FX3U, Q, S7-1200, CP1E, M221
- ไฟกำลัง 3 เฟส: เบรกเกอร์ → คอนแทคเตอร์ → โอเวอร์โหลด → มอเตอร์ U V W · สลับเฟส = หมุนกลับ · ขาดเฟส · เฟสชนเฟส/L ชน N เบรกเกอร์ทริป · ผังตัวอย่างกลับทางมอเตอร์ 3 เฟส
- อุปกรณ์เลือกยี่ห้อ Mitsubishi / Schneider / Siemens / Omron ได้ (หน้าตาและรุ่นตามของจริง) · เครื่องวัดรอบมอเตอร์ · เอ็นโค้ดเดอร์ผูกกับเพลามอเตอร์
- นิวเมติก/ไฟฟ้าเพิ่ม, โอเวอร์โหลดและลัดวงจรสมจริงขึ้น, คำสั่ง GX เพิ่ม, ด่านใหม่ 15 (เรือนกระจก IoT) และ 16 (เดินสาย)
- เชื่อม PLC: เลือกรุ่น FX5U / FX3U / Q / iQ-R ตั้งค่าให้เอง · ต่อ GX Simulator2 (GX Works2, FX3U/FX3G) ได้ในตัวทันที ไม่ต้องลงโปรแกรมเพิ่ม (หรือผ่าน MX Component) · อ่าน/เขียน CSV ของ GX Works2
- IoT: แดชบอร์ดมือถือ (สแกน QR), Modbus TCP, MQTT · ส่งออก: ค่าตอนรัน, ladder, ตาราง I/O, BOM, รายงานนักเรียน เป็น Excel/PDF
- AI ใบ้ทีละขั้น และหน้าแรกใหม่ · คู่มือการใช้งานอัปเดตครบทุกฟีเจอร์
### en
- New name Logiq · real wiring on the panel (DC / single-phase / 3-phase) · branded devices · IoT · Excel/PDF export · in-app updates
- New name and logo Logiq (Control Lab) — panels, levels and scores from the old version are moved over automatically
- Download as an installer (Setup.exe) or a single file (portable.exe) · When a new version is out, press ⬆ to update inside the program
- Wiring: the 🔌 Wiring button is on the Home tab; drag terminal to terminal and the panel follows the real wires · Drag wires to re-route them, right-click to add a bend / auto-route · 📟 Multimeter reads 24 / 220 / 380 V
- New supplies: adjustable DC 5/12/24 V, single-phase 220 V, 3-phase 380 V · PLC models FX5U, FX3U, Q, S7-1200, CP1E, M221
- 3-phase power: breaker → contactor → overload → motor U V W · swapping phases reverses · lost phase · phase-to-phase / L-to-N shorts trip the breaker · 3-phase reversing example panel
- Devices in Mitsubishi / Schneider / Siemens / Omron styles (real look and model names) · motor tachometer · encoder linked to the motor shaft
- More pneumatic/electrical devices, more realistic overload and short circuits, more GX instructions, new levels 15 (IoT greenhouse) and 16 (wiring)
- PLC connection: pick FX5U / FX3U / Q / iQ-R and settings are filled in · connect to GX Simulator2 (GX Works2, FX3U/FX3G) built in, nothing extra to install (or via MX Component) · GX Works2 CSV import/export
- IoT: phone dashboard (scan a QR code), Modbus TCP, MQTT · Export: run recordings, ladder, I/O list, BOM and student reports to Excel/PDF
- Step-by-step AI hints and a new home page · User manual updated for every feature

## 1.1.0 — 2026-11-25
### th
- สร้างห้องด่านของตัวเองได้หลายห้อง แยกจากด่านมาตรฐาน (แก้ไม่ได้ แต่ทำสำเนาไปแก้ได้) คะแนนไม่ปนกัน ส่งต่อเป็นไฟล์ .plcroom
- ปุ่ม ➕ สร้างด่านของฉัน: เลือกผัง → แม่แบบ → ตั้งชื่อ แล้วเล่นได้เลย
- ใส่เงื่อนไขด้วยการเลือกเป็นประโยค รู้จักปุ่ม NC เอง เติมค่าพัก/reset ให้ และยังสลับไปตารางคำสั่งเดิมได้
- AI ในเครื่อง (ไม่ใช้อินเทอร์เน็ต) อ่านเงื่อนไขที่ใส่ บอกว่าเข้าใจงานว่าอะไร เตือนข้อขัดแย้ง/ข้อที่ยังไม่ตรวจ แล้วจำลองข้อผิดที่พบบ่อยเพื่อชี้สาเหตุให้นักเรียน (ไม่มีผลต่อคะแนน ปิดตอนสอบ มีปุ่มล้างความจำ)
- พิมพ์ข้อความบนผังได้เลย: ดับเบิลคลิกหรือ F2 ที่ป้าย/ชื่ออุปกรณ์/โซน
- แถบเครื่องมือลอยเหนืออุปกรณ์ที่เลือก, ลากมุมปรับขนาดป้ายและโซน, Ctrl+C/Ctrl+V อุปกรณ์, ปรับสี/ขนาดหลายชิ้นพร้อมกัน, พับกลุ่มคุณสมบัติได้
- แท็บ Ladder และช่อง address พิมพ์ได้แม้แป้นพิมพ์เป็นภาษาไทย
- เอาปุ่ม "ให้ Claude อธิบาย" ออก ใช้เฉพาะ AI ในโปรแกรม ทุกคนใช้ได้เหมือนกัน ไม่ต้องมีบัญชีหรืออินเทอร์เน็ต
- ปุ่มเดียว ▶ รัน Ladder (F4): เชื่อม PLC ในตัวให้เอง ส่ง แล้ว RUN พร้อมข้อความบอกว่าต้องกดอะไรต่อ และปุ่ม ◫ ผัง+Ladder
- แก้: ตัวแก้ไขด่านทำข้อความภาษาอังกฤษของข้อตรวจหายเมื่อบันทึก, กด Enter ในช่องพิมพ์ไปกดปุ่มอื่น, กด Esc แล้วงานที่พิมพ์หายโดยไม่ถาม
- แก้: โปรแกรมปิดตัวเองเมื่อ AI ทำงานพร้อมเปลี่ยนด่านในตัวแก้ไข, กดตรวจในห้องว่าง, ผังด่านมาตรฐานถูกบันทึกทับได้, ด่านใหม่ได้คะแนนของด่านที่ลบไปแล้ว
- สร้างด่านกดง่ายขึ้น: ช่องตัวเลือกมีลูกศร คลิกที่ไหนในช่องก็เปิดรายการ พื้นที่เงื่อนไขใหญ่ขึ้นและลากปรับได้ ตั้งชื่อด่านให้อัตโนมัติ
- ด่านมาตรฐานมีแถบบอกว่าแก้ไม่ได้ พร้อมปุ่มสร้างด่าน/ทำสำเนา
- แก้: ย้ายหรือลบเงื่อนไขแล้วรายการเด้งกลับบนสุด
### en
- Create several level rooms of your own, separate from the standard levels (read-only, but copyable); scores stay separate and rooms can be shared as .plcroom files
- ➕ Create my level: choose a panel → a template → a title, then play
- Enter conditions by choosing sentence parts; NC buttons are handled, idle/reset values are filled in, and the command table is still available
- On-device AI (no internet) reads your conditions, says what it understands, warns about conflicts and missing checks, and simulates common mistakes to point students to likely causes (no effect on scores, off in exams, memory can be cleared)
- Type directly on the panel: double-click or press F2 on a note, device name or zone
- Floating toolbar above the selection, drag a corner to resize notes and zones, Ctrl+C/Ctrl+V devices, change color/size of several items, foldable property groups
- The Ladder tab and address fields accept typing with the Thai keyboard layout
- Removed the "Ask Claude" button; only the built-in AI is used, so everyone has the same features with no account or internet
- One button ▶ Run ladder (F4): connects the built-in PLC, sends and runs, tells you what to press next, plus a ◫ Panel+ladder button
- Fixed: the level editor lost English check texts on save, Enter in a field pressed another button, Esc discarded typed work without asking
- Fixed: the app could close by itself when the AI ran while switching levels in the editor, checking in an empty room, standard level panels could be overwritten, a new level could inherit the score of a deleted one
- Easier level creation: drop-downs show an arrow and open when clicked anywhere, a larger resizable condition area, and a default level name
- Standard levels show a read-only notice with create/copy buttons
- Fixed: the condition list jumped to the top after moving or deleting a condition

## 1.0.1 — 2026-11-24
### th
- เขียน ladder ในโปรแกรมได้เลย (แท็บ Ladder) แล้วรันด้วย PLC ในตัว ดูสถานะสด และตรวจด่านได้โดยไม่ต้องมี GX Works3
- ตรวจ ladder ก่อนส่งลง PLC: บอก rung ที่ผิด ช่องที่ยังไม่ได้กรอก และคำสั่งที่ยังไม่รองรับ
- บันทึก ladder อัตโนมัติแยกตามนักเรียนและด่าน, นำเข้า/ส่งออก CSV ของ GX Works3 (ลองนำเข้าไฟล์ส่งออกกับ GX Works3 จริงแล้ว: R04, FX5U)
- AI อ่าน ladder จากไฟล์ CSV ของ GX Works3 แล้วชี้ step ที่น่าจะผิด (ไม่มีผลต่อคะแนน ปิดอัตโนมัติตอนสอบ)
- ตัวตรวจด่าน: รอ PLC เห็น input จริงก่อนตัดสิน, ยกเลิกเมื่อข้อมูลขาดช่วง, โปรแกรมเปล่าไม่ได้ดาว, ล็อกการกดระหว่างตรวจ
- เตือนสัญญาณอันตราย (เช่น หมุนหน้า-กลับพร้อมกัน) แม้ผ่านทุกข้อ
- ผู้ใช้รุ่นเก่าได้ด่านที่แก้แล้วอัตโนมัติ ส่วนด่าน/ผังที่แก้เองจะไม่ถูกทับ
- ตารางคะแนน, Excel และสรุปผลสอบบอกว่าตรวจกับ PLC ไหน (ดาวที่ได้จาก Mock PLC เท่านั้นมีเครื่องหมาย; ดาวไม่เปลี่ยน)
- ladder: เพิ่มคำสั่ง BCD/BIN และ 32 บิต (DMOV, DINC, DDEC, D+ D- D* D/, DBCD, DBIN, เปรียบเทียบ LDD= ฯลฯ) และกลุ่มบิต K4X0/K4Y0; PLC ในตัวรัน CJ/JMP (JMP เฉพาะ R04) และโปรแกรมย่อย CALL/RET ได้ ทั้งตอนรันและตอน AI อ่าน CSV
- AI วิเคราะห์ ladder ด่าน 5–13 แม่นขึ้น (ค่า K, เครื่องหมายเปรียบเทียบ, D ต้นทาง, RST ที่ขาด) และไม่บอกว่ายืนยันแล้วเมื่อมีหลายจุดที่เป็นไปได้
- ครู: แท็บและแผ่น Excel "ข้อที่พลาดบ่อย" + ข้อสังเกตจาก ladder ในแผ่นรายข้อ (ไม่มีผลต่อคะแนน)
- บทเรียน ladder ทีละขั้น (ปุ่ม 🎓 ในแท็บ Ladder หรือ TUTORIAL LADDER)
- ตัวตรวจด่าน 5, 11, 13 เข้มขึ้น: ladder ที่ผิดบางแบบเคยได้ 3 ดาว
- หน้าตาใหม่ ใช้ง่ายขึ้น: แถบขั้นตอน 1–4 (เลือกด่าน → เชื่อมต่อ → เขียน ladder → ตรวจ), แถบเครื่องมือเตี้ยลงและไม่ทับกัน, แท็บผัง/กราฟ/Ladder อยู่บน, แผงอุปกรณ์กางเองเมื่อแก้ไขผัง, ใช้บนจอ 1280 ได้
- คัดลอก/วาง ladder ไปกลับกับ GX Works3 ได้ด้วย Ctrl+C / Ctrl+V (Ctrl+A เลือกทุก rung; ปิดตอนสอบ)
- เปิดโปรแกรมและแท็บ Ladder เป็นหน้าเปล่า (ladder ฝึกอิสระครั้งก่อนเก็บเป็นไฟล์ให้ ไม่หาย)
- แก้: ด่านที่ครูลบหรือเปลี่ยนรหัสกลับมาเองเมื่อเปิดโปรแกรมใหม่
### en
- Draw ladder inside the app (Ladder tab), run it on the built-in PLC with live monitoring, and check levels without GX Works3
- Ladder is checked before it is sent: points to the wrong rung, slots not filled in, and unsupported instructions
- Ladder autosaves per student and level; import/export GX Works3 CSV (exported files were imported into real GX Works3: R04 and FX5U)
- AI reads the ladder from a GX Works3 CSV and points to the likely wrong step (no effect on the score, off during exams)
- Level checker: waits until the PLC really sees the input, aborts on data gaps, an empty program earns no stars, panel locked while checking
- Warns about dangerous signals (e.g. forward and reverse together) even when every check passes
- Existing users get the corrected levels automatically; levels/panels they edited are never overwritten
- Score table, Excel and exam summary show which PLC was used (stars earned only on the Mock PLC are marked; stars are unchanged)
- Ladder: added BCD/BIN and 32-bit instructions (DMOV, DINC, DDEC, D+ D- D* D/, DBCD, DBIN, LDD= comparisons, ...) and digit-specified bits (K4X0/K4Y0); the built-in PLC runs CJ/JMP (JMP on R04 only) and CALL/RET subroutines for running and for AI reading CSV
- AI ladder analysis is more accurate on levels 5–13 (K values, comparison signs, source D, missing RST) and no longer claims confirmation when several spots are possible
- Teachers: a "Common mistakes" tab and Excel sheet, plus ladder notes in the per-item sheet (no effect on score)
- Step-by-step ladder lesson (🎓 button in the Ladder tab, or TUTORIAL LADDER)
- Stricter checks on levels 5, 11 and 13: some wrong ladders used to get 3 stars
- Easier UI: step bar 1–4 (choose level → connect → write ladder → check), shorter toolbars that never overlap, panel/chart/Ladder tabs on top, device pane opens by itself in edit mode, fits 1280-wide screens
- Copy/paste ladder to and from GX Works3 with Ctrl+C / Ctrl+V (Ctrl+A selects every rung; off in exams)
- The app and the Ladder tab start blank (your previous free ladder is kept as a file)
- Fixed: levels a teacher deleted or renamed came back after restarting the app

## 1.0.0 — 2026-11-18
### th
- รุ่นแรก: 14 ด่าน ตรวจคำตอบจากผล I/O กับ GX Simulator3 หรือ PLC จำลองในตัว
- ผังอุปกรณ์ลากวางเอง อุปกรณ์สมจริงกว่า 40 ชนิด (มอเตอร์ Y-Δ, สเต็ปเปอร์, กระบอกสูบ 5/3, รีเลย์นิรภัย ฯลฯ)
- กราฟ timing สด + กราฟเทียบผลที่ควรได้, AI วิเคราะห์ข้อผิดพลาด (ออฟไลน์)
- เครื่องมือครู: จำลองอุปกรณ์เสีย, ตัวแก้ไขด่าน, โหมดสอบ, ห้องเรียน/ตารางคะแนน (Export Excel), สื่อการสอน
- ด่านหาจุดเสีย, บทเรียนนำทาง, ภาษาไทย/อังกฤษ
### en
- First release: 14 levels graded from I/O behaviour with GX Simulator3 or the built-in simulated PLC
- Drag-and-drop device panels with 40+ realistic devices (star-delta motor, stepper, 5/3 cylinder, safety relay, …)
- Live timing chart + expected-vs-actual overlay, offline AI mistake analysis
- Teacher tools: fault injection, level editor, exam mode, classroom score table (Excel export), teaching aids
- Fault-finding level, guided tutorial, Thai/English UI
