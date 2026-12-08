"""Membuat ulang presentasi proyek dari hasil analisis EC terbaru."""

from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
HASIL = ROOT / "hasil"
KELUARAN = ROOT / "Presentasi_Proyek_UAS_Kelompok_4.pptx"

NAVY = RGBColor(14, 35, 52)
TEAL = RGBColor(23, 129, 143)
CYAN = RGBColor(61, 192, 196)
ORANGE = RGBColor(242, 153, 74)
WHITE = RGBColor(247, 250, 252)
MUTED = RGBColor(180, 199, 209)
DARK = RGBColor(32, 47, 58)
PALE = RGBColor(232, 242, 244)


def kotak(slide, x, y, w, h, warna, radius=False):
    jenis = 5 if radius else 1
    shape = slide.shapes.add_shape(jenis, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = warna
    shape.line.fill.background()
    return shape


def teks(slide, text, x, y, w, h, size=20, color=DARK, bold=False,
         align=PP_ALIGN.LEFT, font="Aptos", valign=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.vertical_anchor = valign
    p = frame.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def bullets(slide, items, x, y, w, h, size=19, color=DARK):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    for i, item in enumerate(items):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.text = item
        p.level = 0
        p.font.name = "Aptos"
        p.font.size = Pt(size)
        p.font.color.rgb = color
        p.space_after = Pt(10)
        p.text = "•  " + p.text
    return box


def dasar(prs, judul, nomor, gelap=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = NAVY if gelap else WHITE
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = bg
    if nomor:
        kotak(slide, 0, 0, 13.333, .12, CYAN)
        teks(slide, "WORKSHOP AKUISISI DATA", .55, .28, 4.2, .35, 10, TEAL if not gelap else CYAN, True)
        teks(slide, str(nomor), 12.25, .28, .5, .35, 10, MUTED, True, PP_ALIGN.RIGHT)
        teks(slide, judul, .55, .72, 12.1, .58, 25, NAVY if not gelap else WHITE, True)
        teks(slide, "KELOMPOK 4  |  4 TRI B", .55, 7.12, 4, .25, 8.5, MUTED if gelap else TEAL, True)
    return slide


def tambah_gambar(slide, nama, x, y, w, h=None):
    path = HASIL / nama
    if h is None:
        slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))
    else:
        slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def kartu_angka(slide, x, y, w, angka, label, warna=TEAL):
    kotak(slide, x, y, w, 1.2, PALE, True)
    teks(slide, angka, x + .18, y + .12, w - .36, .5, 24, warna, True)
    teks(slide, label, x + .18, y + .7, w - .36, .32, 10.5, DARK)


def buat():
    audit = pd.read_csv(HASIL / "audit_ec.csv").iloc[0]
    ringkasan = pd.read_csv(HASIL / "ringkasan_ec.csv").iloc[0]
    sesi = pd.read_csv(HASIL / "ringkasan_sesi.csv")
    terbaik = pd.read_csv(HASIL / "filter_terbaik_ec.csv")
    per_metode = pd.read_csv(HASIL / "filter_terbaik_per_metode_ec.csv")
    transisi = pd.read_csv(HASIL / "ringkasan_transisi_sesi.csv")
    log = pd.read_csv(HASIL / "log_pembersihan_ec.csv").set_index("langkah")["jumlah"]
    nomor = iter(range(2, 100))
    pemenang = {r["skenario"]: r for _, r in terbaik.iterrows()}

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # 1 — Sampul
    slide = dasar(prs, "", 0, True)
    kotak(slide, .62, .62, .18, 5.95, CYAN)
    teks(slide, "PROYEK AKHIR  /  WORKSHOP AKUISISI DATA", 1.15, .8, 8.8, .35, 12, CYAN, True)
    teks(slide, "Audit dan Pemilihan Filter\nSinyal EC Air Tambak", 1.15, 1.45, 10.8, 1.55, 31, WHITE, True)
    teks(slide, "EC = Electrical Conductivity / konduktivitas listrik", 1.15, 3.12, 8.5, .45, 16, MUTED)
    teks(slide, "Data Tambak_01  |  5.000 sampel  |  6 sesi", 1.15, 3.72, 8.5, .4, 15, ORANGE, True)
    teks(slide, "Muqsith Barru Pamungkas  —  2423600035\nMuhammad Farhan Surya Pratama  —  2423600040\nR. Gusti Aryakusuma Dewa Wijaya  —  2423600058", 1.15, 4.55, 7.5, 1.25, 13, WHITE)
    teks(slide, "Dosen pengampu: Afifah Dwi Ramadhani, S.ST., M.Tr.T.", 1.15, 6.35, 9.5, .35, 11, MUTED)

    # 2 — Fokus
    slide = dasar(prs, "Fokus dan pertanyaan penelitian", next(nomor))
    bullets(slide, [
        "Mengaudit kelengkapan, rentang ADC, outlier, waktu, dan sesi pada sinyal EC.",
        "Membandingkan empat filter pada noise Gaussian, spike, dan gabungannya.",
        "Menentukan parameter dengan RMSE terendah sambil mempertahankan pola perubahan EC.",
    ], .7, 1.55, 7.3, 4.4, 20)
    kotak(slide, 8.45, 1.62, 4.15, 3.75, NAVY, True)
    teks(slide, "SINYAL UTAMA", 8.8, 2.0, 3.4, .35, 11, CYAN, True, PP_ALIGN.CENTER)
    teks(slide, "EC", 8.8, 2.55, 3.4, .9, 46, WHITE, True, PP_ALIGN.CENTER)
    teks(slide, "ec  |  ec_adc  |  ec_mv", 8.8, 3.55, 3.4, .4, 15, ORANGE, True, PP_ALIGN.CENTER)
    teks(slide, "Bukan sinyal cahaya", 8.8, 4.35, 3.4, .35, 13, MUTED, False, PP_ALIGN.CENTER)

    # 3 — Data
    slide = dasar(prs, "Data dan masalah awal", next(nomor))
    kartu_angka(slide, .7, 1.55, 2.75, f"{int(audit['jumlah_total']):,}".replace(",", "."), "baris data EC")
    kartu_angka(slide, 3.72, 1.55, 2.75, str(len(sesi)), "sesi berdasarkan boot_id", ORANGE)
    kartu_angka(slide, 6.74, 1.55, 2.75, str(int(log["Waktu kosong/tidak terbaca"])), "timestamp kosong")
    kartu_angka(slide, 9.76, 1.55, 2.75, str(int(audit["sinyal_jenuh"])), "sampel EC jenuh (3,3 V)", ORANGE)
    bullets(slide, [
        f"Label dataset: {ringkasan['calibration_version']}.",
        f"Rentang EC bersih: {ringkasan['ec_min_bersih']:.3f}–{ringkasan['ec_max_bersih']:.3f} satuan data.",
        "Timestamp kosong direkonstruksi hanya dari data pada sesi yang sama.",
        "Satuan fisik EC belum diklaim sebelum konfigurasi dan kalibrasi alat dikonfirmasi.",
    ], .9, 3.25, 11.6, 2.8, 18)

    # 4 — Alur
    slide = dasar(prs, "Alur pengolahan sesuai proposal revisi", next(nomor))
    tahap = [
        ("1", "Baca & validasi", "ec, ec_adc, ec_mv"),
        ("2", "Pisahkan sesi", "boot_id dan uptime"),
        ("3", "Bersihkan EC", "Hampel → ec_bersih"),
        ("4", "Tambah noise", "0,5S dan ±2,5S"),
        ("5", "Uji filter", "RMSE gabungan & sesi"),
    ]
    for i, (no, judul, sub) in enumerate(tahap):
        x = .65 + i * 2.52
        kotak(slide, x, 2.0, 2.18, 2.4, PALE, True)
        kotak(slide, x + .72, 1.62, .72, .72, TEAL if i % 2 == 0 else ORANGE, True)
        teks(slide, no, x + .72, 1.76, .72, .28, 16, WHITE, True, PP_ALIGN.CENTER)
        teks(slide, judul, x + .16, 2.68, 1.86, .52, 16, NAVY, True, PP_ALIGN.CENTER)
        teks(slide, sub, x + .16, 3.45, 1.86, .5, 11.5, DARK, False, PP_ALIGN.CENTER)
    teks(slide, "Semua pembersihan dan filtering dilakukan terpisah per sesi agar tidak melintasi jeda restart.", .85, 5.35, 11.7, .55, 16, TEAL, True, PP_ALIGN.CENTER)

    # 5 — Waktu
    slide = dasar(prs, "Enam sesi dan rekonstruksi waktu", next(nomor))
    tambah_gambar(slide, "01_timeline_sesi.png", .65, 1.45, 8.4, 3.05)
    s6 = sesi.loc[sesi["sesi"] == 6].iloc[0]
    bullets(slide, [
        f"{int(log['Waktu kosong/tidak terbaca'])} timestamp kosong diisi dari uptime_ms pada sesi yang sama.",
        "Celah di tengah: interpolasi linear; tepi sesi: garis lurus dari 30 sampel terdekat.",
        "Metode lama (satu offset median) meleset karena jam sesi 6 bergeser.",
    ], .75, 4.75, 8.3, 2.2, 14)
    kotak(slide, 9.35, 1.65, 3.25, 4.6, NAVY, True)
    teks(slide, "CATATAN SESI 6", 9.7, 1.95, 2.55, .35, 11, CYAN, True, PP_ALIGN.CENTER)
    teks(slide, f"{abs(s6['drift_jam_vs_uptime_s']):.0f} s", 9.7, 2.5, 2.55, .7, 30, WHITE, True, PP_ALIGN.CENTER)
    teks(slide, "pergeseran jam vs uptime\nselama sesi 6", 9.7, 3.2, 2.55, .6, 11, MUTED, False, PP_ALIGN.CENTER)
    teks(slide, f"Sebelumnya {int(s6['waktu_diisi'])} sampel awal salah tempat ±2,5 menit; kini mulai {str(s6['awal_utc'])[11:19]} UTC.",
         9.6, 4.15, 2.75, 1.4, 12, ORANGE, True, PP_ALIGN.CENTER)

    # Ruang kosong antarsesi
    slide = dasar(prs, "Kenapa grafik punya ruang kosong?", next(nomor))
    tambah_gambar(slide, "13_jeda_antarsesi.png", .65, 1.45, 7.6, 3.8)
    terlama = transisi.loc[transisi["jeda_detik"].idxmax()]
    bullets(slide, [
        "Setiap boot_id baru = perangkat restart; selama jeda tidak ada sampel.",
        "Garis sengaja tidak disambung agar tidak membuat data palsu.",
        "Pembersihan dan filter dijalankan per sesi, tidak melintasi jeda.",
    ], 8.55, 1.6, 4.1, 3.6, 14.5)
    kotak(slide, .7, 5.55, 11.9, 1.2, PALE, True)
    teks(slide, f"Jeda terlama: {terlama['transisi']} ≈ {terlama['jeda_detik'] / 60:.1f} menit, "
         f"padahal interval normal hanya ±{sesi['interval_median_s'].median():.2f} detik.",
         .95, 5.8, 11.4, .7, 16, TEAL, True, PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    # 6 — Audit
    slide = dasar(prs, "Hasil audit EC", next(nomor))
    tambah_gambar(slide, "02_validitas_ec_per_sesi.png", .7, 1.55, 7.4, 4.55)
    kartu_angka(slide, 8.55, 1.6, 3.65, f"{audit['persen_valid']:.2f}%".replace(".", ","), "EC valid menurut aturan audit")
    kartu_angka(slide, 8.55, 3.0, 3.65, str(int(audit["sinyal_jenuh"])), "jenuh: ec_mv = 3300 mV (batas ADC)", ORANGE)
    kartu_angka(slide, 8.55, 4.4, 3.65, str(int(audit["outlier_hampel"])), "titik ditandai Hampel")
    teks(slide, "Semua sampel jenuh (588 titik, 21,2%) berada di sesi 6. Karena > 10% jenuh, sesi 6 tetap diaudit tetapi dikecualikan dari uji filter.",
         8.45, 5.75, 3.9, 1.15, 11, DARK, True, PP_ALIGN.CENTER)

    # 7 — Pembersihan
    slide = dasar(prs, "Pembersihan sinyal EC", next(nomor))
    tambah_gambar(slide, "03_ec_bersih.png", .65, 1.45, 8.45, 4.75)
    bullets(slide, [
        "Titik merah = sampel jenuh 3,3 V di sesi 6.",
        "Hampel 21 sampel per sesi, ambang 3 × 1,4826 × MAD.",
        "Outlier diganti median hanya pada ec_bersih.",
        "Sesi 6 (oranye) tidak dipakai untuk uji filter agar RMSE tidak bias.",
    ], 9.35, 1.6, 3.2, 3.9, 13.5)
    teks(slide, f"{int(audit['outlier_hampel'])} titik Hampel adalah hasil aturan statistik, bukan bukti bahwa semuanya pasti salah secara fisik.",
         9.4, 5.45, 3.05, .95, 11.5, ORANGE, True, PP_ALIGN.CENTER)

    # FFT
    slide = dasar(prs, "Spektrum frekuensi (FFT) EC bersih", next(nomor))
    tambah_gambar(slide, "04_spektrum_fft_ec.png", .65, 1.45, 8.4, 3.73)
    bullets(slide, [
        "Energi sinyal EC terkumpul di frekuensi sangat rendah: EC berubah lambat.",
        "Komponen frekuensi tinggi kecil, sehingga dapat dianggap noise.",
        "Karena itu cutoff Butterworth yang baik juga rendah (0,01–0,02 Hz).",
    ], 9.3, 1.6, 3.4, 4.2, 14)
    teks(slide, "FFT memakai interval median per sesi dan mengasumsikan sampling hampir seragam.",
         .75, 5.5, 8.2, .6, 12, TEAL, True)

    # 8 — Noise dan filter
    slide = dasar(prs, "Desain pengujian filter", next(nomor))
    kartu_angka(slide, .75, 1.55, 3.65, f"S = {ringkasan['simpangan_baku_s']:.3f}", "simpangan baku ec_bersih")
    kartu_angka(slide, 4.85, 1.55, 3.65, f"σ = {ringkasan['gaussian_std_0_5s']:.3f}", "N1: Gaussian 0,5S", ORANGE)
    kartu_angka(slide, 8.95, 1.55, 3.65, f"±{ringkasan['spike_2_5s']:.3f}", "N2: spike 2,5S pada 5%")
    bullets(slide, [
        "N3 menggabungkan Gaussian dan spike dengan skala yang sama.",
        "Moving average, median, Butterworth orde 4, dan Savitzky–Golay orde 3.",
        "Seed 42 dan sinyal bernoise yang sama dipakai untuk seluruh kandidat.",
        "Target rancangan: penurunan RMSE minimal 25% pada setiap skenario.",
    ], 1.0, 3.35, 11.2, 2.7, 18)

    # Visual noise
    slide = dasar(prs, "Seperti apa noise N1, N2, dan N3?", next(nomor))
    tambah_gambar(slide, "08_data_asli_dan_N1_N2_N3.png", .65, 1.35, 6.6, 6.05)
    bullets(slide, [
        "Panel 1: data mentah dan ec_bersih (acuan).",
        "N1 Gaussian: noise kecil acak di setiap sampel.",
        "N2 spike: lonjakan besar ±2,5S pada ±5% sampel.",
        "N3: gabungan keduanya, skenario paling berat.",
        "Tujuan filter: mengembalikan sinyal bernoise sedekat mungkin ke acuan.",
    ], 7.6, 1.6, 5.0, 5.0, 15)

    # 9 — Parameter
    slide = dasar(prs, "Pengaruh parameter filter", next(nomor))
    tambah_gambar(slide, "05_rmse_parameter_ec.png", .7, 1.45, 8.0, 5.05)
    bullets(slide, [
        "RMSE lebih kecil berarti lebih dekat ke ec_bersih.",
        "Parameter besar lebih halus, tetapi dapat menghilangkan perubahan cepat.",
        "Pemrosesan dilakukan per sesi.",
    ], 9.05, 1.9, 3.35, 3.5, 15.5)
    n_uji = int(ringkasan["jumlah_data_uji"])
    teks(slide, f"Pemilihan terbaik didasarkan pada RMSE gabungan {n_uji:,} sampel (Sesi {ringkasan['sesi_uji']}).".replace(",", "."),
         9.05, 5.35, 3.25, .85, 12, TEAL, True, PP_ALIGN.CENTER)

    # Perbandingan keempat filter
    slide = dasar(prs, "Perbandingan keempat filter", next(nomor))
    tambah_gambar(slide, "14_perbandingan_empat_filter.png", .55, 1.35, 8.6, 3.9)
    urutan = ["Moving average", "Median", "Butterworth", "Savitzky-Golay"]
    alasan = []
    for nama in ["N1", "N2", "N3"]:
        bagian = per_metode[per_metode["skenario"] == nama].sort_values("rmse_filter")
        selisih = 100 * (bagian["rmse_filter"].iloc[1] - bagian["rmse_filter"].iloc[0]) / bagian["rmse_filter"].iloc[0]
        alasan.append(f"{nama}: {bagian['filter'].iloc[0]} unggul {selisih:.1f}% dari peringkat 2 ({bagian['filter'].iloc[1]}).")
    bullets(slide, alasan, 9.35, 1.55, 3.35, 3.6, 13)
    kotak(slide, .7, 5.45, 11.9, 1.45, PALE, True)
    bullets(slide, [
        "Median paling tahan spike karena mengambil nilai tengah; lonjakan tidak ikut dirata-rata.",
        "Untuk noise Gaussian (N1), Moving average, Savitzky–Golay, dan Butterworth sangat dekat (< 5%).",
    ], .95, 5.6, 11.4, 1.2, 14)

    # 10 — Hasil terbaik
    slide = dasar(prs, "Hasil terbaik tiap skenario", next(nomor))
    tambah_gambar(slide, "07_rmse_skenario_ec.png", .65, 1.55, 6.4, 4.7)
    y = 1.65
    for _, row in terbaik.iterrows():
        kotak(slide, 7.35, y, 5.15, 1.28, PALE, True)
        teks(slide, row["skenario"], 7.58, y + .2, .6, .4, 18, TEAL, True)
        param = f"{row['parameter']:g}"
        teks(slide, f"{row['filter']}  {param}", 8.25, y + .18, 2.25, .4, 15, NAVY, True)
        teks(slide, f"{row['rmse_awal']:.2f} → {row['rmse_filter']:.2f}", 10.55, y + .18, 1.65, .4, 14, DARK, True, PP_ALIGN.RIGHT)
        teks(slide, f"turun {row['penurunan_persen']:.1f}%", 8.25, y + .68, 3.95, .3, 12.5, ORANGE, True)
        y += 1.48
    status = "Semua skenario melampaui" if terbaik["target_25_persen"].all() else "Tidak semua skenario mencapai"
    teks(slide, f"{status} target 25% pada pengujian ini.", 7.45, 6.18, 4.95, .4, 13, TEAL, True, PP_ALIGN.CENTER)

    # 11 — Bentuk sinyal (N2: terlihat jelas efek spike)
    slide = dasar(prs, "Bentuk sinyal hasil keempat filter (N2: spike)", next(nomor))
    tambah_gambar(slide, "10_empat_filter_N2.png", .6, 1.35, 8.75, 5.4)
    bullets(slide, [
        "Hitam: acuan ec_bersih; biru muda: sinyal bernoise.",
        "Median (merah) membuang spike tanpa ikut “menarik” garis.",
        "Filter rata-rata/low-pass masih terpengaruh spike sehingga RMSE lebih besar.",
        "Hasil tidak sama dengan EC sebenarnya tanpa acuan independen.",
    ], 9.6, 1.6, 3.1, 4.8, 13.5)

    # 12 — Kesimpulan
    slide = dasar(prs, "Kesimpulan dan keterbatasan", next(nomor))
    kotak(slide, .7, 1.55, 5.9, 5.2, PALE, True)
    teks(slide, "KESIMPULAN", 1.05, 1.85, 5.2, .4, 13, TEAL, True)
    bullets(slide, [
        f"Sesi 6 ({int(audit['sinyal_jenuh'])} sampel jenuh 3,3 V) diaudit tetapi dikecualikan dari uji filter.",
        f"Pada {n_uji:,} sampel (Sesi {ringkasan['sesi_uji']}), ketiga skenario jauh melampaui target ≥ 25%.".replace(",", "."),
        f"N1: {pemenang['N1']['filter']}; N2: {pemenang['N2']['filter']}; N3: {pemenang['N3']['filter']}.",
        "Median paling cocok untuk spike (turun 78,3%); Moving average unggul pada Gaussian dan gabungan.",
    ], 1.0, 2.35, 5.3, 4.3, 14)
    kotak(slide, 6.95, 1.55, 5.65, 5.2, NAVY, True)
    teks(slide, "KETERBATASAN", 7.3, 1.85, 4.95, .4, 13, CYAN, True)
    bullets(slide, [
        "Satuan dan kalibrasi fisik belum diverifikasi.",
        "ec_bersih masih dapat mengandung bias sensor.",
        "Realisasi noise dan data evaluasi masih sama.",
        "Sesi 6 (2.775 sampel) belum layak uji filter karena jenuh di 3,3 V.",
        "Jendela Savitzky–Golay dibatasi panjang sesi terpendek (120 sampel).",
    ], 7.25, 2.35, 5.1, 4.3, 14, WHITE)

    # Saran
    slide = dasar(prs, "Saran pengembangan", next(nomor))
    saran = [
        ("Perangkat", "Periksa penyebab restart dan sinyal jenuh 3,3 V di sesi 6 (kabel, probe, rentang penguat)."),
        ("Kalibrasi", "Uji probe dengan larutan standar EC agar satuan fisik bisa diklaim."),
        ("Validasi", "Ulangi pengujian dengan seed atau rekaman lain untuk mengecek generalisasi."),
        ("Real-time", "Gunakan median kecil + moving average/low-pass untuk filter di perangkat."),
    ]
    for i, (judul, isi) in enumerate(saran):
        x = .7 + (i % 2) * 6.05
        y = 1.6 + (i // 2) * 2.55
        kotak(slide, x, y, 5.8, 2.25, PALE, True)
        teks(slide, judul, x + .3, y + .25, 5.2, .45, 17, TEAL if i % 2 == 0 else ORANGE, True)
        teks(slide, isi, x + .3, y + .85, 5.2, 1.2, 14.5, DARK)

    # 13 — Penutup
    slide = dasar(prs, "", 0, True)
    kotak(slide, .62, .62, .18, 5.95, CYAN)
    teks(slide, "DISKUSI", 1.2, 1.05, 4, .4, 13, CYAN, True)
    teks(slide, "Terima kasih", 1.2, 1.72, 8, .8, 36, WHITE, True)
    teks(slide, "Pertanyaan dan diskusi", 1.2, 2.85, 7.5, .5, 20, MUTED)
    teks(slide, "Sumber: Proposal Revisi EC, Data sensor baru.csv, dan hasil main.py.", 1.2, 5.8, 9.5, .4, 11, MUTED)
    teks(slide, "KELOMPOK 4  |  4 TRI B", 1.2, 6.35, 5, .35, 11, ORANGE, True)

    prs.save(KELUARAN)
    print(KELUARAN)


if __name__ == "__main__":
    buat()
