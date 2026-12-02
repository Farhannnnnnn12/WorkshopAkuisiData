# Proyek UAS: Audit dan Pemilihan Filter Sinyal EC

Implementasi ini mengikuti **Proposal Workshop Akuisisi Data - Kelompok 4 - Revisi EC**. Sinyal utama seluruh tahap pembersihan, penambahan noise, FFT, pemilihan filter, dan evaluasi RMSE adalah `ec`, bukan `light`.

## Menjalankan program

```powershell
python -m pip install -r requirements.txt
python main.py
```

Input aktif ditentukan oleh `config.json` dan saat ini memakai `Data sensor baru.csv`. Semua keluaran disimpan di folder `hasil/`.

## Alur analisis EC

1. Memeriksa kolom EC dan metadata yang diperlukan.
2. Membentuk sesi dari perubahan `boot_id` tanpa mengubah urutan rekaman.
3. Merekonstruksi `measured_at` yang kosong dari median offset waktu terhadap `uptime_ms` pada sesi yang sama.
4. Menandai EC valid jika nilainya terhingga dan `ec_adc` berada pada 0-4094. Nilai ADC 4095 dianggap jenuh.
5. Mendeteksi outlier EC per sesi dengan Hampel 21 sampel dan ambang `3 x 1,4826 x MAD`. Penggantian hanya dilakukan pada `ec_bersih`; data mentah dipertahankan.
6. Menghitung simpangan baku sampel `S` dari gabungan `ec_bersih`.
7. Membuat tiga skenario dengan seed 42: N1 Gaussian `sigma = 0,5S`, N2 spike `plus/minus 2,5S` pada sekitar 5% sampel per sesi, dan N3 gabungan keduanya.
8. Membandingkan moving average, median, Butterworth orde 4, dan Savitzky-Golay orde 3 secara terpisah pada setiap sesi.
9. Memilih parameter dengan RMSE gabungan terkecil terhadap `ec_bersih` dan melaporkan RMSE per sesi sebagai data pendamping.

## Hasil saat ini

Dataset memiliki 5.000 baris, 6 sesi, dan label `calibration_version = data-ec-v1`.

- EC valid menurut aturan audit: 5.000/5.000 atau 100%.
- ADC EC jenuh 4095: 0.
- Outlier Hampel EC: 629 titik. Jumlah ini adalah hasil aturan statistik, bukan bukti bahwa 629 pengukuran fisik pasti salah.
- Simpangan baku acuan `S`: 11,322325 satuan data EC.
- N1: moving average 21, RMSE 5,658627 menjadi 3,131740; turun 44,66%.
- N2: median 5, RMSE 6,329372 menjadi 2,854049; turun 54,91%.
- N3: moving average 31, RMSE 8,446842 menjadi 3,373640; turun 60,06%.

Ketiga skenario memenuhi target rancangan penurunan RMSE minimal 25% pada realisasi noise ini.

## Keluaran utama

- `data_hasil_audit.csv`: data asli beserta sesi, waktu rekonstruksi, status EC, dan `ec_bersih`.
- `audit_ec.csv` dan `validitas_ec_per_sesi.csv`: ringkasan audit EC keseluruhan dan per sesi.
- `log_pembersihan_ec.csv`: jumlah serta alasan penandaan/penggantian.
- `ringkasan_sesi.csv` dan `ringkasan_ec.csv`: audit waktu, skala EC, dan parameter noise aktual.
- `hasil_perbandingan_filter_ec.csv`: RMSE gabungan seluruh kandidat.
- `hasil_perbandingan_filter_ec_per_sesi.csv`: RMSE setiap kandidat pada setiap sesi.
- `filter_terbaik_ec.csv` dan `sinyal_perbandingan_ec.csv`: pilihan terbaik dan sinyal hasilnya.
- Tujuh grafik PNG bertema linimasa, validitas EC, pembersihan EC, FFT EC, parameter filter, sinyal hasil filter, dan RMSE.

## Batas interpretasi

- `ec_bersih` adalah acuan internal yang masih mungkin mengandung noise dan bias sensor. RMSE tidak mengukur akurasi terhadap EC air sebenarnya.
- Kelolosan aturan `ec_adc` tidak membuktikan kalibrasi fisik perangkat. Satuan fisik harus dikonfirmasi dari konfigurasi dan catatan kalibrasi alat; sebelum itu hasil disebut satuan data EC.
- Noise N1-N3 merupakan rancangan eksperimen, bukan estimasi noise bawaan sensor.
- Pemilihan dan penilaian filter memakai dataset serta realisasi noise yang sama, sehingga belum membuktikan generalisasi ke rekaman lain.
- Sesi 6 memiliki RMSE rekonstruksi waktu sekitar 88,26 detik. Sebanyak 17 timestamp hasil estimasi pada sesi tersebut harus dianggap perkiraan.
- FFT dan Butterworth memakai interval median tiap sesi; interpretasinya mengasumsikan sampling cukup mendekati seragam.

Teknik yang digunakan merujuk pada materi CSV/JSON, validasi dan pembersihan data, moving average, FFT, dan Butterworth. Praktikum citra/video tidak digunakan karena proyek menganalisis sinyal sensor EC.
