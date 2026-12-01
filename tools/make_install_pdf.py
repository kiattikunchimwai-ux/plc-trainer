"""สร้างคู่มือ PDF: ดาวน์โหลดและติดตั้ง Logiq

  python tools/make_install_pdf.py

ภาพประกอบใน docs/images/install/ (ภาพตัวติดตั้งปิดชื่อผู้ใช้ Windows แล้ว — ถ่ายใหม่ต้องปิดชื่ออีกครั้ง)
และ docs/images/manual/01_overview.png
ผลลัพธ์: docs/คู่มือดาวน์โหลดและติดตั้ง_Logiq.pdf  (render ด้วย Chrome เพื่อให้สระ/วรรณยุกต์ไทยถูกต้อง)
"""
import base64
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from plc_game import __version__ as VER  # noqa: E402

IMG = ROOT / "docs" / "images"
OUT_HTML = ROOT / "docs" / "install_guide.html"
OUT_PDF = ROOT / "docs" / "คู่มือดาวน์โหลดและติดตั้ง_Logiq.pdf"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SITE = "https://kiattikunchimwai-ux.github.io/plc-trainer/"
RELEASES = "https://github.com/kiattikunchimwai-ux/plc-trainer/releases/latest"


def img(name: str, width: str = "100%") -> str:
    data = base64.b64encode((IMG / name).read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" style="width:{width}">'


def figs(*items) -> str:
    return '<div class="imgs">' + "".join(f"<figure>{img(n, w)}</figure>" for n, w in items) + "</div>"


def build_html() -> str:
    steps = [
        ("1", "เลือกไฟล์ที่จะดาวน์โหลด", f"""
         <table>
           <tr><th>ไฟล์</th><th>เหมาะกับ</th><th>อัปเดต</th></tr>
           <tr><td><b>Logiq-{VER}-setup.exe</b><br><span class="small">ตัวติดตั้ง (แนะนำ)</span></td>
               <td>เครื่องของตัวเอง / เครื่องในห้องเรียนที่ใช้ประจำ — ได้ไอคอนบน Desktop และ Start menu</td>
               <td>กด ⬆ ในโปรแกรม ติดตั้งให้เองแล้วเปิดใหม่</td></tr>
           <tr><td><b>Logiq-{VER}-portable.exe</b><br><span class="small">ไฟล์เดียว ไม่ต้องติดตั้ง</span></td>
               <td>เครื่องที่ติดตั้งโปรแกรมไม่ได้ หรือพกใส่แฟลชไดรฟ์</td>
               <td>กด ⬆ ในโปรแกรม สลับไฟล์ให้เอง</td></tr>
           <tr><td><b>Logiq-{VER}-win64.zip</b></td>
               <td>อยากได้ทั้งโฟลเดอร์ (เปิดเร็วกว่าแบบไฟล์เดียว)</td>
               <td>กด ⬆ แล้วโปรแกรมเปิดหน้าดาวน์โหลดให้</td></tr>
         </table>
         <div class="req"><b>ความต้องการของเครื่อง:</b> Windows 10 หรือ 11 แบบ 64 บิต · พื้นที่ว่างประมาณ 200 MB
         · <b>ไม่ต้องใช้สิทธิ์แอดมิน</b> · ไม่ต้องต่ออินเทอร์เน็ตตอนใช้งาน (ใช้แค่ตอนเช็กเวอร์ชันใหม่)</div>""", []),
        ("2", "ดาวน์โหลด", f"""
         <ol><li>เปิดเว็บ <code>{SITE}</code></li>
         <li>กด <b>ดาวน์โหลดตัวติดตั้ง</b> (หรือ <b>ไฟล์เดียว ไม่ต้องติดตั้ง</b>) · ลิงก์ zip อยู่ใต้ปุ่ม</li>
         <li>ถ้าเบราว์เซอร์เตือนว่าไฟล์ไม่ค่อยมีคนดาวน์โหลด ให้กด <b>…</b> หรือลูกศรข้างคำเตือน แล้วเลือก <b>เก็บไว้ (Keep)</b></li></ol>
         <div class="note">💡 ทุกเวอร์ชันและคู่มือ PDF อยู่ที่หน้า Releases: <code>{RELEASES}</code></div>""",
         [("install/i01_site.png", "100%")]),
        ("3", "ติดตั้ง (ไฟล์ setup.exe)", """
         <ol><li>ดับเบิลคลิกไฟล์ <b>Logiq-…-setup.exe</b> ที่ดาวน์โหลดมา (ปกติอยู่ในโฟลเดอร์ Downloads)</li>
         <li>ถ้าขึ้นหน้าจอสีน้ำเงิน <b>Windows protected your PC</b> ให้กด <b>More info</b> แล้วกด <b>Run anyway</b>
             <br><span class="small">ขึ้นเพราะโปรแกรมยังไม่ได้เซ็นดิจิทัล ไม่ใช่ไวรัส · ถ้าถามภาษา เลือก ไทย</span></li>
         <li><b>เลือกสถานที่ติดตั้ง</b> — ใช้ค่าเดิมได้เลย แล้วกด <b>ถัดไป</b></li>
         <li><b>เลือกงานเพิ่มเติม</b> — ติ๊ก <i>สร้างทางลัดเดสก์ท็อป</i> ไว้ แล้วกด <b>ถัดไป</b></li>
         <li><b>พร้อมติดตั้ง</b> — กด <b>ติดตั้ง</b> รอจนเสร็จ แล้วกด <b>เสร็จสิ้น</b> (ติ๊กให้เปิด Logiq ได้เลย)</li></ol>""",
         [("install/i02_dir.png", "320px"), ("install/i03_tasks.png", "320px"), ("install/i04_ready.png", "320px")]),
        ("", "", """
         <div class="note">💡 <b>ใช้แบบไฟล์เดียว (portable.exe)</b>: ย้ายไฟล์ไปไว้ในโฟลเดอร์ที่ต้องการ (เช่น Desktop หรือแฟลชไดรฟ์) แล้วดับเบิลคลิกได้เลย ·
         <b>ใช้แบบ zip</b>: คลิกขวาไฟล์ zip → <b>Extract All…</b> ก่อน แล้วดับเบิลคลิก <code>Logiq.exe</code> ในโฟลเดอร์ที่แตกออกมา
         (อย่าเปิดจากในไฟล์ zip ตรง ๆ)</div>""", []),
        ("4", "เปิดโปรแกรมครั้งแรก", """
         <ol><li>เปิดจากไอคอน <b>Logiq</b> บน Desktop หรือพิมพ์ <i>Logiq</i> ใน Start menu
             <br><span class="small">ใน Start menu มี <b>Logiq (Demo)</b> ด้วย — เปิดโหมดสาธิตวิธีใช้งานกับ PLC จำลอง</span></li>
         <li>ครั้งแรกโปรแกรมจะเปิด <b>บทเรียนนำทาง</b> ให้ ทำตามได้เลย หรือกดข้าม</li>
         <li>ไม่มี PLC ก็เล่นได้: เลือก <b>PLC ในตัว</b> หรือ <b>Mock PLC</b> แล้วเริ่มด่าน 1</li>
         <li>เปลี่ยนภาษาไทย/อังกฤษที่ปุ่ม <b>🌐 ภาษา</b> ในแท็บหน้าแรก (มีผลเมื่อเปิดโปรแกรมใหม่)</li></ol>""",
         [("manual/01_overview.png", "92%")]),
        ("5", "ต่อกับ GX Works / PLC จริง", """
         <table>
           <tr><th>ใช้กับ</th><th>อ่านคู่มือ</th></tr>
           <tr><td>GX Works3 / GX Simulator3</td><td>คู่มือตั้งค่า GX Simulator3 ขั้นที่ 1–6</td></tr>
           <tr><td>GX Works2 / GX Simulator2 (FX3U/FX3G/FX3S)</td><td>คู่มือตั้งค่า GX Simulator3 ขั้นที่ 8 — ไม่ต้องตั้งค่าอะไร</td></tr>
           <tr><td>FX5U / Q / FX3U-ENET ตัวจริง</td><td>คู่มือตั้งค่า GX Simulator3 ขั้นที่ 7</td></tr>
           <tr><td>การใช้งานทุกเมนู</td><td>คู่มือการใช้งาน Logiq</td></tr>
         </table>
         <p class="small">คู่มือทั้งหมดเป็น PDF ดาวน์โหลดได้จากหน้า Releases (ใต้รายการไฟล์โปรแกรม)</p>""", []),
        ("6", "อัปเดต และถอนการติดตั้ง", """
         <ul><li><b>อัปเดต</b>: โปรแกรมเช็กเวอร์ชันใหม่วันละครั้งตอนเปิด ถ้ามีจะขึ้นปุ่ม <b>⬆ v…</b> ที่แถบบน กดแล้วรอให้โปรแกรมเปิดใหม่เอง ·
             เช็กเองได้ที่ปุ่ม <b>ℹ</b> หรือพิมพ์ <code>ABOUT</code> ในช่องคำสั่ง</li>
         <li>ผัง ด่าน และคะแนน เก็บอยู่ที่ <code>%APPDATA%\\Logiq</code> — <b>ไม่หายเมื่ออัปเดต</b>
             · ข้อมูลจากรุ่นเก่า (PLC Trainer) ย้ายมาให้เองตอนเปิดครั้งแรก</li>
         <li><b>ถอนการติดตั้ง</b>: Settings → Apps → Installed apps → <b>Logiq</b> → Uninstall
             · ถ้าจะลบผังและคะแนนด้วย ให้ลบโฟลเดอร์ <code>%APPDATA%\\Logiq</code> เอง</li></ul>""", []),
    ]

    body = []
    for num, title, html, images in steps:
        body.append(f'<section><h2><span class="num">{num}</span>{title}</h2>' if num else "<section>")
        body.append(html)
        if images:
            body.append(figs(*images))
        body.append("</section>")

    trouble = """
    <section class="trouble" style="page-break-before:always"><h2><span class="num">?</span>แก้ปัญหาที่พบบ่อย</h2>
    <table>
      <tr><th>อาการ</th><th>วิธีแก้</th></tr>
      <tr><td>ขึ้น Windows protected your PC แต่ไม่มีปุ่ม Run anyway</td>
          <td>กด <b>More info</b> ก่อน ปุ่มจะขึ้น · ถ้ายังไม่มี แปลว่าเครื่องถูกตั้งนโยบายห้าม (เครื่องโรงเรียน/บริษัท) ให้แจ้งผู้ดูแลเครื่อง</td></tr>
      <tr><td>โปรแกรมป้องกันไวรัสลบไฟล์หรือกักไฟล์ไว้</td>
          <td>เป็นการเตือนผิดที่เจอบ่อยกับโปรแกรมที่ไม่ได้เซ็นดิจิทัล — กู้ไฟล์คืน (Restore / Allow) แล้วดาวน์โหลดใหม่จากเว็บด้านบนเท่านั้น</td></tr>
      <tr><td>แบบ zip เปิดแล้วไม่ขึ้นอะไร หรือขึ้นว่าหาไฟล์ไม่เจอ</td>
          <td>ต้อง <b>Extract All</b> ก่อน อย่าดับเบิลคลิกจากในไฟล์ zip</td></tr>
      <tr><td>ติดตั้งแล้วหาไอคอนไม่เจอ</td>
          <td>กดปุ่ม Start พิมพ์ <i>Logiq</i> · หรือติดตั้งใหม่แล้วติ๊ก <i>สร้างทางลัดเดสก์ท็อป</i></td></tr>
      <tr><td>อยากตรวจว่าไฟล์ที่โหลดมาไม่เสีย</td>
          <td>เปิด PowerShell ในโฟลเดอร์ที่โหลด พิมพ์ <code>Get-FileHash .\\Logiq-…-setup.exe</code>
              แล้วเทียบกับไฟล์ <code>SHA256SUMS.txt</code> ในหน้า Releases</td></tr>
      <tr><td>ไม่ขึ้นปุ่ม ⬆ ทั้งที่มีเวอร์ชันใหม่</td>
          <td>ต้องต่ออินเทอร์เน็ต · กดปุ่ม ℹ เพื่อเช็กเอง · หรือดาวน์โหลดตัวติดตั้งใหม่มาติดตั้งทับ (ข้อมูลไม่หาย)</td></tr>
    </table>
    </section>"""

    return f"""<!doctype html><html lang="th"><head><meta charset="utf-8">
<title>คู่มือดาวน์โหลดและติดตั้ง Logiq</title>
<style>
@page {{ size: A4; margin: 14mm 14mm 16mm; }}
body {{ font-family: "Leelawadee UI", "Tahoma", sans-serif; font-size: 11.5pt; color: #1d2430; line-height: 1.55; }}
header {{ background: #212830; color: #fff; padding: 18px 22px; border-left: 6px solid #1F8FD6; margin-bottom: 14px; }}
header h1 {{ margin: 0; font-size: 21pt; }}
header p {{ margin: 4px 0 0; color: #b9c3cf; font-size: 10.5pt; }}
.req {{ background: #eef5fb; border: 1px solid #c9dff0; padding: 8px 14px; margin: 8px 0; font-size: 10.5pt; }}
section {{ margin: 0 0 12px; }}
h2 {{ font-size: 14.5pt; margin: 14px 0 6px; color: #12324d; border-bottom: 2px solid #1F8FD6; padding-bottom: 3px; page-break-after: avoid; }}
.num {{ display: inline-block; background: #1F8FD6; color: #fff; width: 26px; height: 26px; line-height: 26px;
        text-align: center; border-radius: 50%; margin-right: 8px; font-size: 12pt; }}
ol, ul {{ margin: 4px 0 6px 0; padding-left: 22px; }} li {{ margin: 2px 0; }}
code {{ background: #eef1f5; padding: 0 4px; border-radius: 3px; font-family: Consolas, monospace; font-size: 10pt; }}
.imgs {{ text-align: center; margin: 6px 0; }}
figure {{ display: inline-block; margin: 4px 6px; page-break-inside: avoid; }}
figure img {{ border: 1px solid #9aa4b2; box-shadow: 0 1px 4px rgba(0,0,0,.18); }}
.note {{ background: #f3f8ec; border-left: 4px solid #5ea83a; padding: 6px 10px; margin: 6px 0; font-size: 10.5pt; }}
.small {{ font-size: 9.5pt; color: #5b6676; }}
table {{ border-collapse: collapse; width: 100%; font-size: 10.5pt; }}
th, td {{ border: 1px solid #c4ccd6; padding: 5px 8px; vertical-align: top; text-align: left; }}
th {{ background: #212830; color: #fff; }}
</style></head><body>
<header><h1>คู่มือดาวน์โหลดและติดตั้ง Logiq</h1>
<p>เกมฝึกเขียน PLC Ladder · เวอร์ชัน {VER} · Windows 10/11 64 บิต · ใช้ฟรี</p></header>
{''.join(body)}
{trouble}
</body></html>"""


def main():
    OUT_HTML.write_text(build_html(), encoding="utf-8")
    tmp = OUT_PDF.with_name("_tmp_print_install.pdf")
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
