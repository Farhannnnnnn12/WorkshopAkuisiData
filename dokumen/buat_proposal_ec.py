"""Membuat formulir proposal revisi EC dalam PDF dan Word."""

from html import escape
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
)


FOLDER = Path(__file__).resolve().parents[1]
NAMA = "Proposal Workshop Akuisisi Data - KELOMPOK 4 - Revisi EC"
WARNA = "173B50"

# Setiap kelompok bagian menjadi satu halaman, mengikuti bidang formulir asli.
HALAMAN = [
    [
        ("Nama / kelompok", [
            "Kelas 4 TRI B / Kelompok 4",
            "1. Muqsith Barru Pamungkas (2423600035)",
            "2. Muhammad Farhan Surya Pratama (2423600040)",
            "3. R. Gusti Aryakusuma Dewa Wijaya (2423600058)",
        ]),
        ("Topik dipilih", [
            "Topik 1. Sinyal Sensor: Audit dan Pemilihan Filter.",
            "Fokus: audit kualitas data dan pemilihan filter pada sinyal konduktivitas listrik (EC) air tambak.",
        ]),
        ("Studi kasus", [
            "Studi kasus D dari katalog: data sensor lain. Penelitian menggunakan data asli pengukuran konduktivitas listrik (EC) dari perangkat pemantau kualitas air tambak Tambak_01. Seluruh audit, pembersihan, dan perbandingan filter difokuskan pada sinyal EC.",
            "Audit memeriksa kelengkapan nilai EC, rentang ADC, pola sinyal, waktu kosong, dan pergantian sesi setelah restart. Penelitian bertujuan memilih filter yang dapat mengurangi gangguan tambahan pada sinyal EC sambil mempertahankan pola perubahannya.",
        ]),
        ("Sumber data", [
            "File lokal: Data sensor baru.csv, sekitar 0,90 MB; berisi 5.000 baris dan 18 kolom. Timestamp yang tersedia bertanggal 25 Oktober 2026, sekitar pukul 10.05-12.52 WIB.",
            "Kolom yang digunakan: ec sebagai sinyal yang dianalisis; ec_adc dan ec_mv sebagai informasi pembacaan sensor EC; measured_at, uptime_ms, boot_id, dan seq untuk audit waktu serta sesi; device_id dan calibration_version untuk identitas perangkat serta versi pencatatan.",
            "Terdapat 6 sesi dan 95 measured_at kosong. Median interval uptime adalah 1,112 detik, setara frekuensi sampling sekitar 0,899 Hz dan Nyquist sekitar 0,450 Hz.",
            "EC lengkap pada 5.000 baris, dengan rentang nilai 37,300-106,075 dan ADC 1437-4094. Seluruhnya lolos aturan kelengkapan dan rentang ADC; akurasi fisik tetap memerlukan verifikasi kalibrasi.",
        ]),
        ("Penggunaan data", [
            "Data EC pada file Data sensor baru.csv merupakan data asli hasil pengukuran perangkat pemantau kualitas air tambak Tambak_01. Label versi yang tercatat pada kolom calibration_version adalah data-ec-v1. Dataset ini digunakan sebagai sumber utama untuk audit kualitas data dan perbandingan filter sinyal EC.",
            "Nilai dan RMSE sementara ditulis dalam satuan data EC; satuan fisik pada label grafik akan mengikuti konfigurasi alat yang dikonfirmasi. Data sumber disimpan utuh; penandaan, penggantian nilai, dan hasil filter disimpan pada salinan analisis EC.",
        ]),
    ],
    [
        ("Pertanyaan eksplorasi", [
            "1. Berapa persentase data EC yang memenuhi aturan kelengkapan dan rentang ADC, berapa outlier yang terdeteksi, serta bagaimana kualitas waktu pengukurannya pada setiap sesi?",
            "2. Filter serta parameter mana yang menghasilkan RMSE terendah pada sinyal EC setelah ditambah noise Gaussian, spike, dan gabungannya?",
            "3. Bagaimana pengaruh ukuran jendela atau cutoff terhadap penghalusan EC dan pemeliharaan perubahan sinyal?",
        ]),
        ("Rencana ukuran kualitas", [
            "Sinyal acuan s adalah ec_bersih: salinan kolom ec setelah validasi dan penanganan outlier, sebelum penambahan noise buatan. Acuan ini masih dapat mengandung noise dan bias sensor, sehingga evaluasi mengukur pemulihan terhadap acuan tersebut.",
            "RMSE = sqrt[(1/N) x sum((y_i - s_i)^2)]. y_i adalah keluaran filter dan s_i adalah acuan pada sampel yang sama. RMSE awal memakai sinyal bernoise sebelum filter.",
            "Penurunan RMSE (%) = 100 x (RMSE awal - RMSE filter) / RMSE awal. Jika RMSE awal nol, persentase tidak dihitung. Ringkasan dihitung atas gabungan galat seluruh sampel; RMSE per sesi juga dilaporkan.",
            "Target rancangan adalah penurunan RMSE minimal 25% pada setiap skenario. Target tersebut belum dinyatakan tercapai; RMSE dan filter terbaik EC akan dihitung setelah implementasi diperbarui.",
        ]),
        ("Skenario noise", [
            "Gunakan skala S, yaitu simpangan baku sampel dari gabungan acuan EC yang telah dibersihkan. S dihitung sekali, lalu digunakan pada semua kandidat filter agar pengujian adil. Angka pengali berikut adalah rancangan eksperimen, bukan perkiraan noise bawaan sensor.",
            "N1: noise Gaussian dengan rata-rata nol dan simpangan baku 0,5 x S.",
            "N2: spike acak sebesar +2,5 x S atau -2,5 x S pada sekitar 5% sampel per sesi, dengan lokasi berbeda tanpa pengulangan.",
            "N3: gabungan Gaussian dan spike dengan besaran yang sama. Nilai seed awal 42; seluruh kandidat menerima sinyal bernoise yang sama pada setiap skenario.",
            "Besaran relatif digunakan agar noise mengikuti skala EC. Jika S nol atau tidak terdefinisi, uji relatif dihentikan dan kelayakan sinyal diperiksa.",
        ]),
        ("Ukuran pendamping", [
            "Persentase data EC valid; jumlah nilai EC kosong, pembacaan ADC jenuh, dan outlier EC; jumlah serta alasan penggantian nilai pada log; jumlah timestamp yang diisi; RMSE prediksi waktu pada baris yang memiliki timestamp; serta perubahan bentuk sinyal EC dan spektrum FFT.",
        ]),
    ],
    [
        ("Rencana kreasi", [
            "1. Baca CSV dan ambil kolom EC beserta informasi waktu serta perangkat yang diperlukan. Periksa kelengkapan kolom, tipe numerik EC, nilai kosong, waktu, dan urutan seq. Sesi dibentuk dari perubahan boot_id dalam urutan rekaman.",
            "2. Rekonstruksi waktu kosong per sesi. Ubah waktu acuan ke milidetik secara eksplisit dengan dt.as_unit('ms'). Hitung median selisih waktu terhadap uptime_ms, lalu tambahkan offset tersebut ke uptime setiap baris kosong. Timestamp yang tersedia dipertahankan; waktu estimasi diberi penanda.",
            "3. Validasi data EC. Nilai ec harus tersedia dan berupa angka terhingga; ec_adc harus berada pada 0-4094. ADC 4095 ditandai jenuh, sedangkan nilai ADC kosong atau di luar rentang ditandai tidak valid. ec_mv digunakan sebagai informasi pendukung pembacaan EC. Kelolosan aturan audit tidak otomatis membuktikan akurasi pengukuran.",
            "4. Bersihkan salinan EC per sesi. Hampel membandingkan tiap nilai dengan median lokal 21 sampel. Titik ditandai jika selisihnya melebihi 3 x 1,4826 x MAD lokal. MAD nol ditangani tanpa pembagian; outlier diganti median hanya pada ec_bersih. Nilai yang diisi/interpolasi ditandai, dan celah panjang tidak dihubungkan tanpa evaluasi.",
            "5. Tambahkan noise N1-N3 pada acuan EC, lalu bandingkan empat filter dan beberapa parameter. Semua pemrosesan dilakukan di dalam sesi sehingga tidak melintasi jeda restart.",
        ]),
        ("Kandidat filter", [
            "Moving average: jendela 5, 9, 15, 21, dan 31 sampel.",
            "Median: kernel 3, 5, 7, 11, dan 15 sampel.",
            "Butterworth low-pass: orde 4, penerapan maju-mundur melalui sosfiltfilt; cutoff 0,02; 0,04; 0,06; 0,10; 0,15; dan 0,20 Hz. Cutoff harus di bawah Nyquist sesi tersebut.",
            "Savitzky-Golay: polinom orde 3, jendela 11, 21, 31, 41, dan 51 sampel. Ukuran jendela harus sesuai panjang segmen.",
            "Parameter dipilih berdasarkan RMSE terendah dalam daftar kandidat yang ditetapkan. Grafik RMSE terhadap parameter dan FFT digunakan untuk membahas pengaruh penghalusan. Penilaian pada data yang sama tidak membuktikan generalisasi ke rekaman lain.",
        ]),
        ("Keluaran rencana", [
            "Satu perintah python main.py; parameter pada config.json. Keluaran CSV meliputi audit EC, validitas EC per sesi, log pembersihan EC, ringkasan waktu dan sesi, evaluasi semua kandidat filter EC, filter terbaik, serta sinyal perbandingan EC.",
            "Grafik PNG: linimasa sesi, persentase EC valid per sesi, EC sebelum/sesudah pembersihan, FFT EC per sesi, RMSE terhadap parameter, hasil filter EC, dan perbandingan RMSE N1-N3. Versi library dan sumber input dicatat untuk reproduksi.",
        ]),
    ],
    [
        ("Risiko dan cadangan", [
            "1. File kosong/hilang atau kolom penting tidak tersedia: hentikan proses dengan pesan yang menjelaskan file atau kolom bermasalah, khususnya ec, ec_adc, uptime_ms, boot_id, seq, dan measured_at.",
            "2. Kesesuaian satuan dan kalibrasi EC: sesuaikan pencantuman satuan fisik dengan konfigurasi alat serta catatan kalibrasi. Selama satuan belum dicantumkan, hasil analisis ditulis dalam satuan data EC dan tidak digunakan untuk menyimpulkan kondisi fisik air berdasarkan ambang tertentu.",
            "3. Rekonstruksi waktu sesi 6: audit sebelumnya menunjukkan RMSE sekitar 88,26 detik karena offset waktu terhadap uptime berubah. Penyebabnya belum diketahui. Sebanyak 17 waktu estimasi pada sesi ini perlu ditandai sebagai perkiraan; evaluasi pada waktu tercatat tidak membuktikan galat aktual waktu yang hilang.",
            "4. Sampling tidak seragam, seq terputus, atau celah panjang: periksa interval uptime per sesi. Pisahkan segmen atau lakukan resampling yang terdokumentasi sebelum FFT/Butterworth; jangan langsung menganggap median interval membuktikan sampling seragam.",
            "5. EC jenuh atau segmen terlalu pendek: laporkan bagian yang tidak layak, pilih segmen EC valid dengan panjang mencukupi, dan gunakan parameter filter yang sesuai. Jika segmen valid belum mencukupi, lakukan pengambilan ulang data EC sebelum melanjutkan perbandingan filter.",
            "6. Target penurunan RMSE belum tercapai: laporkan hasil apa adanya dan bahas keterbatasannya. Pengujian tambahan dicatat sebagai eksperimen lanjutan. Tidak ada klaim batas minimum RMSE sensor tanpa acuan independen.",
        ]),
        ("Tahap pelaksanaan", [
            "Revisi ini menetapkan rancangan penelitian berbasis EC. Tahap berikutnya adalah menyesuaikan kode dan konfigurasi, menjalankan ulang pengujian, lalu memperbarui laporan dan PPT berdasarkan hasil EC yang benar-benar diperoleh.",
        ]),
        ("Persetujuan dosen", [
            "Disetujui / Revisi / Tidak disetujui (coret yang tidak perlu)",
            "Catatan: ........................................................................................",
            "...................................................................................................",
            "Tanggal persetujuan: .................................................................",
            "Tanda tangan:",
            "",
            "",
            "Afifah Dwi Ramadhani, S.ST., M.Tr.T.",
            "NIP. 199602082022032008",
        ]),
    ],
]


def buat_pdf():
    fonts = Path("C:/Windows/Fonts")
    for name, fn in [("Proposal", "calibri.ttf"), ("ProposalBold", "calibrib.ttf")]:
        pdfmetrics.registerFont(TTFont(name, str(fonts / fn)))
    styles = getSampleStyleSheet()
    isi = ParagraphStyle("IsiProposal", fontName="Proposal", fontSize=10.3,
                         leading=13.5, spaceAfter=5, textColor=colors.HexColor("#202A31"))
    label = ParagraphStyle("LabelProposal", parent=isi, fontName="ProposalBold",
                           textColor=colors.HexColor("#" + WARNA))
    judul = ParagraphStyle("JudulProposal", parent=isi, fontName="ProposalBold",
                           fontSize=16, leading=19, alignment=TA_CENTER, spaceAfter=6)
    sub = ParagraphStyle("SubProposal", parent=isi, fontSize=11.5, alignment=TA_CENTER)
    meta = ParagraphStyle("MetaProposal", parent=isi, fontSize=9, leading=12,
                          alignment=TA_CENTER, textColor=colors.HexColor("#465962"))
    doc = SimpleDocTemplate(str(FOLDER / (NAMA + ".pdf")), pagesize=(612, 792),
                            rightMargin=36, leftMargin=36, topMargin=32, bottomMargin=37,
                            title="Formulir Proposal Proyek Akhir - Revisi EC - Kelompok 4",
                            author="Kelompok 4 - 4 TRI B")
    story = []
    for i, bagian in enumerate(HALAMAN):
        if i:
            story.append(PageBreak())
        story.append(Paragraph("FORMULIR PROPOSAL PROYEK AKHIR", judul))
        story.append(Paragraph("Workshop Akuisisi Data | Revisi fokus: EC", sub))
        if i == 0:
            story.append(Paragraph("Dosen pengampu: Afifah Dwi Ramadhani, S.ST., M.Tr.T.", meta))
            story.append(Paragraph("Proposal awal: 16 November 2026 | Revisi: 2 Desember 2026", meta))
        else:
            story.append(Paragraph("Kelompok 4 | Kelas 4 TRI B | Revisi 2 Desember 2026", meta))
        story.append(Spacer(1, 10))
        for nama, paragraf in bagian:
            teks = [Paragraph(escape(x) if x else "&#160;", isi) for x in paragraf]
            tabel = Table([[Paragraph(escape(nama), label), teks]], colWidths=[97, 443])
            tabel.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EDF3F5")),
                ("BOX", (0, 0), (-1, -1), 0.45, colors.HexColor("#CAD5DB")),
                ("LINEAFTER", (0, 0), (0, -1), 0.45, colors.HexColor("#CAD5DB")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.extend([tabel, Spacer(1, 6)])
    def footer(canvas, doc):
        canvas.setFont("Proposal", 8)
        canvas.setFillColor(colors.HexColor("#596B76"))
        canvas.drawString(36, 22, "Kelompok 4 | Audit dan Pemilihan Filter Sinyal EC")
        canvas.drawRightString(576, 22, f"Halaman {doc.page}")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def buat_word():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11)
    sec.top_margin = Inches(0.45)
    sec.bottom_margin = Inches(0.5)
    sec.left_margin = sec.right_margin = Inches(0.5)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.3)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.05
    foot = sec.footer.paragraphs[0]
    foot.text = "Kelompok 4 | Audit dan Pemilihan Filter Sinyal EC"
    foot.runs[0].font.size = Pt(8)
    for i, bagian in enumerate(HALAMAN):
        if i:
            doc.add_page_break()
        for txt, size, bold in [
            ("FORMULIR PROPOSAL PROYEK AKHIR", 16, True),
            ("Workshop Akuisisi Data | Revisi fokus: EC", 11.5, False),
        ]:
            par = doc.add_paragraph()
            par.alignment = 1
            run = par.add_run(txt)
            run.font.size, run.bold = Pt(size), bold
            run.font.color.rgb = RGBColor.from_string(WARNA)
        par = doc.add_paragraph()
        par.alignment = 1
        if i == 0:
            par.text = ("Dosen pengampu: Afifah Dwi Ramadhani, S.ST., M.Tr.T.\n"
                        "Proposal awal: 16 November 2026 | Revisi: 2 Desember 2026")
        else:
            par.text = "Kelompok 4 | Kelas 4 TRI B | Revisi 2 Desember 2026"
        for run in par.runs:
            run.font.size = Pt(9)
        table = doc.add_table(rows=0, cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        table.columns[0].width = Inches(1.35)
        table.columns[1].width = Inches(6.15)
        table.style = "Table Grid"
        for nama, paragraf in bagian:
            row = table.add_row()
            row.cells[0].width, row.cells[1].width = Inches(1.35), Inches(6.15)
            for cell in row.cells:
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            label = row.cells[0].paragraphs[0]
            run = label.add_run(nama)
            run.bold = True
            run.font.color.rgb = RGBColor.from_string(WARNA)
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), "EDF3F5")
            row.cells[0]._tc.get_or_add_tcPr().append(shd)
            for j, txt in enumerate(paragraf):
                par = row.cells[1].paragraphs[0] if j == 0 else row.cells[1].add_paragraph()
                par.add_run(txt)
    doc.core_properties.title = "Formulir Proposal Proyek Akhir - Revisi EC"
    doc.core_properties.author = "Kelompok 4 - 4 TRI B"
    doc.save(FOLDER / (NAMA + ".docx"))


if __name__ == "__main__":
    buat_pdf()
    buat_word()
    print(FOLDER / (NAMA + ".pdf"))
    print(FOLDER / (NAMA + ".docx"))
