"""สร้างคู่มือ PDF: วิธีตั้งค่า GX Simulator3 ให้เชื่อมต่อกับ Logiq

  python tools/make_setup_pdf.py [--crop-from <โฟลเดอร์ภาพหน้าจอ>]

ภาพประกอบเก็บใน docs/images/setup/  (--crop-from ใช้ตัดภาพจากหน้าจอดิบครั้งแรก)
ผลลัพธ์: docs/คู่มือตั้งค่า_GX_Simulator3.pdf  (render ด้วย Chrome เพื่อให้สระ/วรรณยุกต์ไทยถูกต้อง)
"""
import base64
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "docs" / "images" / "setup"
OUT_HTML = ROOT / "docs" / "setup_guide.html"
OUT_PDF = ROOT / "docs" / "คู่มือตั้งค่า_GX_Simulator3.pdf"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# ชื่อไฟล์ผลลัพธ์: (ภาพต้นฉบับ, กรอบตัด x1,y1,x2,y2 ในพิกัด 1280x800)
CROPS = {
    "01_project_menu.png": ("s8.png", (0, 20, 250, 215)),
    "02_change_type.png": ("s16.png", (470, 262, 810, 495)),
    "03_confirm.png": ("s17.png", (450, 238, 830, 520)),
    "04_parameter.png": ("s30.png", (150, 112, 1110, 490)),
    "05_rebuild.png": ("s34.png", (455, 235, 825, 525)),
    "06_sim_menu.png": ("s4.png", (290, 20, 670, 130)),
    "07_simulator.png": ("s41.png", (1055, 460, 1277, 674)),
    "08_monitor.png": ("s42.png", (345, 135, 1110, 490)),
}
# 09_trainer.png = ภาพหน้าจอ Logiq (ผังอุปกรณ์) ขณะต่อกับ GX จริง — คัดลอกมาทั้งภาพ ไม่ต้องตัด


def crop_from(src_dir: Path):
    from PIL import Image
    IMG.mkdir(parents=True, exist_ok=True)
    for name, (src, box) in CROPS.items():
        Image.open(src_dir / src).crop(box).save(IMG / name)
        print("crop", name)


def img(name: str, width: str = "100%") -> str:
    data = base64.b64encode((IMG / name).read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" style="width:{width}">'


def figs(*items) -> str:
    """ภาพหลายภาพเรียงกันกลางหน้า แทรกในเนื้อหาของขั้นได้"""
    return '<div class="imgs">' + "".join(f"<figure>{img(n, w)}</figure>" for n, w in items) + "</div>"


def build_html() -> str:
    steps = [
        ("1", "เปิดโปรเจกต์และเปลี่ยนชนิด CPU เป็น R04",
         """<p>GX Simulator3 จะตอบ SLMP กับโปรแกรมภายนอก <b>เฉพาะโปรเจกต์ RCPU (iQ-R)</b> เท่านั้น
         ถ้าโปรเจกต์ของคุณเป็น FX5U ให้เปลี่ยนชนิด CPU ก่อน (ladder ที่เขียนไว้จะยังอยู่ครบ)</p>
         <ol><li>ไปที่เมนู <b>Project → Change Module Type/Operation Mode...</b></li>
         <li>ตั้ง <b>Series = RCPU</b> และ <b>Type = R04</b> แล้วกด <b>OK</b></li>
         <li>หน้าต่างยืนยันจะบอกว่าโปรแกรมและพารามิเตอร์จะถูกย้ายไปด้วย กด <b>OK</b></li>
         <li>จากนั้นใช้ <b>Project → Save As</b> บันทึกเป็นไฟล์ใหม่ เช่น <code>test_r04.gx3</code></li></ol>
         <div class="note">💡 ถ้าเริ่มโปรเจกต์ใหม่ ให้เลือก Series = RCPU และ Type = R04 ตั้งแต่ตอน Project → New</div>""",
         [("01_project_menu.png", "300px"), ("02_change_type.png", "330px"), ("03_confirm.png", "330px")]),
        ("2", "อนุญาตให้โปรแกรมภายนอกเขียนค่า (SLMP)",
         """<ol><li>ที่หน้าต่าง <b>Navigation</b> ไปที่ <b>Parameter → R04CPU → Module Parameter</b> แล้วดับเบิลคลิก
         <br><span class="small">(ถ้าไม่เห็น Navigation ให้ไปที่ View → Docking Window → Navigation)</span></li>
         <li>ในหัวข้อ <b>Own Node Settings</b> หาบรรทัด <b>Enable/Disable Online Change</b></li>
         <li>เปลี่ยนจาก "Disable All (SLMP)" เป็น <b>"Enable All (SLMP)"</b> แล้วกด <b>Apply</b> ที่มุมขวาล่าง</li></ol>
         <div class="warn">⚠️ ถ้าไม่ตั้งค่านี้ Logiq จะอ่านค่าได้ แต่กดปุ่ม X แล้วจะไม่มีผล</div>""",
         [("04_parameter.png", "100%")]),
        ("3", "Convert โปรแกรม",
         """<p>กด <b>F4</b> (Convert) ถ้ามีคำถามว่า <i>Rebuild All</i> ให้กด <b>Yes</b>
         รอจนคำว่า Project ในหน้าต่าง Navigation ไม่เป็นสีแดงแล้ว</p>""",
         [("05_rebuild.png", "330px")]),
        ("4", "เริ่ม Simulation",
         """<ol><li>ไปที่เมนู <b>Debug → Simulation → Start Simulation</b></li>
         <li>รอให้หน้าต่าง <i>Write to PLC</i> ทำงานเสร็จ แล้วกด Close</li>
         <li>หน้าต่าง <b>GX Simulator3</b> ต้องแสดง <b>R04CPU</b> สวิตช์อยู่ที่ <b>RUN</b> และไฟ <b>P RUN</b> เป็นสีเขียว</li></ol>
         <div class="note">ℹ️ ถ้าไฟ ERROR เป็นสีแดงแต่ P RUN ยังเขียวอยู่ ladder ก็ยังทำงานได้ตามปกติ
         (จากการทดสอบ ส่วนสาเหตุของไฟ ERROR ยังไม่ได้ตรวจสอบ)</div>""",
         [("06_sim_menu.png", "380px"), ("07_simulator.png", "220px")]),
        ("5", "(แนะนำ) เปิด Monitor ladder",
         """<p>ดับเบิลคลิก <b>Program → Scan → MAIN → ProgPou → ProgramBody</b>
         แล้วคลิกในหน้า ladder หนึ่งครั้งก่อนกด <b>F3</b> (Start Monitoring)
         จะเห็นหน้าสัมผัส คอยล์ และค่า T/C เปลี่ยนตามจริงไปพร้อมกับ Logiq</p>""",
         [("08_monitor.png", "100%")]),
        ("6", "เชื่อมต่อจาก Logiq",
         """<ol><li>เปิดไอคอน <b>Logiq</b> บน Desktop</li>
         <li>ที่แถบบน ช่อง PLC เลือก <b>GX Simulator3 (SLMP)</b> · ตั้ง Host <code>127.0.0.1</code>, Port <code>5511</code> ที่ปุ่ม ⚙</li>
         <li>กด <b>เชื่อมต่อ</b> ไฟ <b>ONLINE</b> ที่มุมขวาล่างต้องเป็นสีเขียว</li>
         <li>โปรแกรมเปิดเป็นหน้าเปล่า: กด <b>เปิด</b> เลือก <code>default.plcpanel</code> แล้วที่แท็บผังอุปกรณ์ คลิกปุ่ม <b>Start (X0)</b> แล้วดูว่าหลอด Y0 ทั้งในโปรแกรมและใน GX Works3 ติดตามกัน</li>
         <li>ถ้าจะจัดผังเอง กด <b>✎ แก้ไขผัง</b> แล้วลากอุปกรณ์จากแผงอุปกรณ์มาวาง จากนั้นตั้ง Address ในแผงคุณสมบัติ ให้ตรงกับ ladder ของคุณ</li></ol>
         <div class="note">💡 iQ-R ใช้เลข X/Y ฐาน 16 ดังนั้นปุ่มที่ต่อกับ X8–XF ใช้ได้ (ช่อง Address จะเตือนถ้าพิมพ์เลขที่ไม่มีจริง)</div>""",
         [("09_trainer.png", "100%")]),
        ("7", "PLC รุ่นอื่น: FX5U · FX3U · Q · GX Simulator2",
         """<p>ที่ปุ่ม ⚙ เลือก <b>รุ่น PLC</b> แล้วโปรแกรมจะตั้ง frame / พอร์ต / เลขฐาน X/Y ให้ (เลขฐาน X/Y มีผลหลังเปิดโปรแกรมใหม่)</p>
         <table>
           <tr><th>รุ่น</th><th>เลือกใน Logiq</th><th>ตั้งค่าฝั่ง PLC</th></tr>
           <tr><td>FX5U ตัวจริง (Ethernet ในตัว)</td><td>PLC = GX Simulator3 (SLMP) · รุ่น = FX5U · Host = IP ของ PLC</td>
               <td>GX Works3: Module Parameter → Ethernet Port → External Device Configuration เพิ่ม <b>SLMP Connection Module</b>
                   (TCP, binary, พอร์ต 5562) แล้ว Write to PLC และรีเซ็ต PLC</td></tr>
           <tr><td>Q series (QnU Ethernet / QJ71E71)</td><td>รุ่น = Q · พอร์ต 5000</td>
               <td>GX Works2: Built-in Ethernet Port Setting → Open Setting เพิ่ม MC Protocol (TCP) และเปิด
                   <b>Enable online change (FTP, MC Protocol)</b></td></tr>
           <tr><td>FX3U-ENET / FX3U-ENET-ADP / FX3GE</td><td>รุ่น = FX3U (MC 1E) · พอร์ต 5551</td>
               <td>FX Configurator-EN หรือ GX Works2: ตั้ง Open Setting เป็น <b>MC Protocol</b>, TCP, binary และอนุญาตเขียนตอน RUN</td></tr>
           <tr><td>GX Simulator2 (GX Works2 โปรเจกต์ FX3U / FX3G / FX3S)</td><td>PLC = <b>GX Simulator2 (GX Works2)</b></td>
               <td>ไม่ต้องตั้งค่าอะไร ไม่ต้องลงโปรแกรมเพิ่ม — ดูขั้นที่ 8</td></tr>
           <tr><td>โปรเจกต์ FX5 ใน GX Simulator3 / โปรเจกต์ Q ใน GX Simulator2</td><td>PLC = <b>MX Component</b></td>
               <td>ติดตั้ง MX Component (ของ Mitsubishi) · ตั้ง Logical Station Number = 1 ใน Communication Setup Utility
                   (ปลายทาง = GX Simulator) แล้วเริ่ม Simulation ก่อนกดเชื่อมต่อ</td></tr>
         </table>
         <div class="warn">⚠ รุ่นตัวจริง (FX5U / Q / FX3U-ENET) ทดสอบกับตัวจำลองโปรโตคอลในเครื่องแล้ว แต่ยังไม่ได้ทดสอบกับฮาร์ดแวร์จริง — ถ้าเชื่อมต่อไม่ได้ ให้ตรวจ IP/พอร์ต/ไฟร์วอลล์ก่อน</div>""",
         []),
        ("8", "GX Works2: ต่อ GX Simulator2 ตรง (FX3U / FX3G / FX3S)",
         """<p>Logiq อ่าน/เขียนค่าใน GX Simulator2 ได้โดยตรง <b>ไม่ต้องตั้งพารามิเตอร์ ไม่ต้องลง MX Component</b>
         — ใช้ได้กับโปรเจกต์ <b>FXCPU</b> ใน GX Works2 เท่านั้น</p>
         <h3>ฝั่ง GX Works2</h3>
         <ol><li><b>Project → New</b>: Series = <b>FXCPU</b>, Type = <b>FX3U/FX3UC</b> (หรือ FX3G / FX3S), Project Type = Simple Project,
             Language = Ladder · หรือเปิดโปรเจกต์ FX3 ที่มีอยู่</li>
         <li>เขียน ladder แล้วกด <b>F4</b> (Convert) ให้ส่วนที่แก้ไม่เป็นสีเทาแล้ว</li>
         <li><b>Debug → Start/Stop Simulation</b> — รอหน้าต่าง <i>Write to PLC</i> ขึ้น <b>Completed</b> แล้วกด Close</li>
         <li>หน้าต่าง GX Simulator2 ต้องอยู่ที่ <b>RUN</b> (ไฟ RUN เขียว) — ถ้าอยู่ STOP ให้สลับเป็น RUN</li>
         <li>GX Works2 เข้าโหมด Monitor ให้เอง (แท็บขึ้นว่า <i>Monitor Executing</i>) — ถ้าไม่เข้า ใช้ <b>Online → Monitor → Start Monitoring</b> (F3)
             จะเห็นหน้าสัมผัสและค่า T/C เปลี่ยนไปพร้อมกับ Logiq</li></ol>
         """ + figs(("g01_new_project.png", "300px"), ("g02_debug_menu.png", "330px")) +
         figs(("g03_write_done.png", "190px"), ("g04_simulator2.png", "190px")) + """
         <h3>ฝั่ง Logiq</h3>
         <ol><li>ปุ่ม ⚙ ข้างช่อง PLC → <b>รุ่น PLC</b> เลือก <b>FX3U</b> (X/Y เป็นเลขฐาน 8: X0–X7, X10…)
             <br><span class="small">ถ้าเดิมตั้งไว้เป็น iQ-R / Q ต้องเปลี่ยนแล้ว<b>ปิดเปิด Logiq ใหม่</b> ไม่งั้น X10 ขึ้นไปจะชี้ผิดตัว</span></li>
         <li>ช่อง PLC เลือก <b>GX Simulator2 (GX Works2)</b> แล้วกด <b>⏻ เชื่อมต่อ</b>
             (หรือปุ่มเชื่อมต่อ ▸ GX Simulator2) — ไม่ต้องใส่ Host / Port</li>
         <li>ไฟ <b>ONLINE</b> มุมขวาล่างเป็นสีเขียว → กดปุ่มบนผัง แล้วดูว่า X ใน GX Works2 (Monitor) เปลี่ยนตาม และ Y ที่ ladder สั่งแสดงบนผัง</li></ol>
         """ + figs(("g05_monitor.png", "75%")) + """
         <p class="small">ภาพบน: Logiq สั่ง X0 ติด → ladder ใน GX Simulator2 สั่ง Y0 ติด (สีน้ำเงิน = ON ในโหมด Monitor)</p>
         <table>
           <tr><th>อุปกรณ์ที่ใช้ได้</th><th>หมายเหตุ</th></tr>
           <tr><td>X Y M S</td><td>X/Y เลขฐาน 8 ตาม FX3 · M8000 ขึ้นไป (เช่น M8000, M8013) อ่านได้</td></tr>
           <tr><td>T C (หน้าสัมผัส + ค่าปัจจุบัน)</td><td>C200–C255 เป็นตัวนับ 32 บิต อ่านค่าได้ครบ</td></tr>
           <tr><td>D</td><td>D0 ขึ้นไป และ D8000 ขึ้นไป (ค่าพิเศษของระบบ)</td></tr>
         </table>
         <div class="note">💡 <b>ปิด Simulation แล้วเปิดใหม่</b> (หรือเขียนโปรแกรมลงใหม่) ให้กด <b>⏻ เชื่อมต่อ</b> ใน Logiq อีกครั้ง
         เพราะ Simulator ตัวใหม่เป็นคนละ process กับตัวเดิม<br>
         💡 ladder จาก GX Works2: <b>Edit → Write to CSV File</b> แล้วกด <b>นำเข้า CSV</b> ในแท็บ Ladder — คำสั่ง FX3 (M8000, T200…) แปลงให้เอง
         · ส่ง ladder ที่วาดใน Logiq กลับไปใช้ปุ่ม <b>→ GX Works2</b> (เลือก FX3U หรือ Q) โปรแกรมจะบอกคำสั่งที่รุ่นนั้นไม่มี</div>
         <table>
           <tr><th>อาการ</th><th>วิธีแก้</th></tr>
           <tr><td>“ไม่เจอ GX Simulator2”</td><td>ยังไม่ได้กด Debug → Start/Stop Simulation หรือโปรเจกต์ไม่ใช่ FXCPU</td></tr>
           <tr><td>“GX Simulator2 ยังไม่พร้อม”</td><td>Simulator เปิดแล้วแต่ยังเขียนโปรแกรมไม่เสร็จ — รอ Write to PLC ขึ้น Completed แล้วกดเชื่อมต่ออีกครั้ง</td></tr>
           <tr><td>“สิทธิ์ไม่พอ”</td><td>คลิกขวาไอคอน Logiq → <b>Run as administrator</b></td></tr>
           <tr><td>“อ่านหน่วยความจำไม่ได้” / หลุดกลางทาง</td><td>Simulator ถูกปิดหรือเริ่มใหม่ — เริ่ม Simulation แล้วกดเชื่อมต่อใหม่</td></tr>
           <tr><td>กดปุ่มบนผังแล้ว X ใน GX ไม่ติด หรือติดผิดตัว</td><td>ตรวจรุ่น PLC ใน ⚙ ให้เป็น FX3U (ฐาน 8) และ Address ของปุ่มตรงกับ ladder · Simulator ต้องอยู่ RUN</td></tr>
         </table>""",
         []),
    ]

    body = []
    for num, title, html, images in steps:
        if num:
            body.append(f'<section><h2><span class="num">{num}</span>{title}</h2>')
        else:
            body.append("<section>")
        body.append(html)
        body.append('<div class="imgs">' + "".join(f"<figure>{img(n, w)}</figure>" for n, w in images) + "</div>")
        body.append("</section>")

    trouble = """
    <section class="trouble"><h2><span class="num">?</span>แก้ปัญหาที่พบบ่อย</h2>
    <table>
      <tr><th>อาการ</th><th>สาเหตุ / วิธีแก้</th></tr>
      <tr><td>เชื่อมต่อแล้วขึ้น timed out หรือ connection reset</td>
          <td>โปรเจกต์ยังเป็น FX5U ให้เปลี่ยนเป็น R04 ตามขั้นที่ 1 หรือยังไม่ได้กด Start Simulation</td></tr>
      <tr><td>อ่านค่าได้ แต่กด X แล้วไม่มีผล</td>
          <td>ยังไม่ได้ตั้ง <b>Enable All (SLMP)</b> ตามขั้นที่ 2 ตั้งแล้วอย่าลืม Apply, F4 และ Start Simulation ใหม่</td></tr>
      <tr><td>Y ติดค้างจากการทดสอบครั้งก่อน</td>
          <td>กด X1 (Stop) / X3 (Reset C0) หรือกด RESET ที่หน้าต่าง GX Simulator3</td></tr>
      <tr><td>ไม่แน่ใจว่าเชื่อมต่อได้หรือไม่</td>
          <td>รัน <code>.venv\\Scripts\\python tools\\probe_gx.py 5511</code> ในโฟลเดอร์โปรแกรม
              ถ้าขึ้น ✔ และ SM400 = [1] แปลว่าเชื่อมต่อได้</td></tr>
    </table>
    <p class="small">หมายเหตุ: iQ-R ใช้เลข X/Y ฐาน 16 (X0–XF, X10…) ส่วน FX5U ใช้ฐาน 8 (X0–X7, X10…)
    ถ้าใช้แค่ X0–X7 / Y0–Y7 ชื่อจะเหมือนกันทั้งสองแบบ</p>
    </section>"""

    return f"""<!doctype html><html lang="th"><head><meta charset="utf-8">
<title>คู่มือตั้งค่า GX Simulator3 สำหรับ Logiq</title>
<style>
@page {{ size: A4; margin: 14mm 14mm 16mm; }}
body {{ font-family: "Leelawadee UI", "Tahoma", sans-serif; font-size: 11.5pt; color: #1d2430; line-height: 1.55; }}
header {{ background: #212830; color: #fff; padding: 18px 22px; border-left: 6px solid #1F8FD6; margin-bottom: 14px; }}
header h1 {{ margin: 0; font-size: 21pt; }}
header p {{ margin: 4px 0 0; color: #b9c3cf; font-size: 10.5pt; }}
.req {{ background: #eef5fb; border: 1px solid #c9dff0; padding: 8px 14px; margin-bottom: 10px; font-size: 10.5pt; }}
section {{ margin: 0 0 12px; }}
h2 {{ page-break-after: avoid; }}
figure {{ page-break-inside: avoid; }}
h2 {{ font-size: 14.5pt; margin: 14px 0 6px; color: #12324d; border-bottom: 2px solid #1F8FD6; padding-bottom: 3px; }}
.num {{ display: inline-block; background: #1F8FD6; color: #fff; width: 26px; height: 26px; line-height: 26px;
        text-align: center; border-radius: 50%; margin-right: 8px; font-size: 12pt; }}
ol {{ margin: 4px 0 6px 0; padding-left: 22px; }} li {{ margin: 2px 0; }}
code {{ background: #eef1f5; padding: 0 4px; border-radius: 3px; font-family: Consolas, monospace; font-size: 10pt; }}
.imgs {{ text-align: center; margin: 6px 0; }}
figure {{ display: inline-block; margin: 4px 6px; }}
figure img {{ border: 1px solid #9aa4b2; box-shadow: 0 1px 4px rgba(0,0,0,.18); }}
.note {{ background: #f3f8ec; border-left: 4px solid #5ea83a; padding: 6px 10px; margin: 6px 0; font-size: 10.5pt; }}
.warn {{ background: #fff6e5; border-left: 4px solid #e8a317; padding: 6px 10px; margin: 6px 0; font-size: 10.5pt; }}
.small {{ font-size: 9.5pt; color: #5b6676; }}
table {{ border-collapse: collapse; width: 100%; font-size: 10.5pt; }}
th, td {{ border: 1px solid #c4ccd6; padding: 5px 8px; vertical-align: top; text-align: left; }}
th {{ background: #212830; color: #fff; }}
</style></head><body>
<header><h1>คู่มือตั้งค่า GX Simulator3</h1>
<p>สำหรับเชื่อมต่อกับโปรแกรม Logiq ผ่าน SLMP · ทดสอบกับ GX Works3 เวอร์ชัน 1.110Q · ใช้ GX Works2 ดูขั้นที่ 8</p></header>
<div class="req"><b>สิ่งที่ต้องมี:</b> GX Works3 (มี GX Simulator3 ติดมาด้วย) · โปรแกรม Logiq
· โปรเจกต์ ladder ตัวอย่าง <code>gx_projects\\test_r04.gx3</code> (ตั้งค่าตามคู่มือนี้ไว้แล้ว สามารถเปิดแล้วข้ามไปขั้นที่ 4 ได้เลย)</div>
{''.join(body)}
{trouble}
</body></html>"""


def main():
    if "--crop-from" in sys.argv:
        crop_from(Path(sys.argv[sys.argv.index("--crop-from") + 1]))
    OUT_HTML.write_text(build_html(), encoding="utf-8")
    tmp = OUT_PDF.with_name("_tmp_print.pdf")
    tmp.unlink(missing_ok=True)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={tmp}", OUT_HTML.as_uri()], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    try:
        tmp.replace(OUT_PDF)
    except PermissionError:
        sys.exit(f"✖ ไฟล์ {OUT_PDF.name} ถูกเปิดอยู่ — ปิดโปรแกรมอ่าน PDF แล้วรันใหม่ (ไฟล์ใหม่อยู่ที่ {tmp})")
    print("PDF:", OUT_PDF, OUT_PDF.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
