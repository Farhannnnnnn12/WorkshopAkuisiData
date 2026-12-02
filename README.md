# Proyek UAS: Audit Sensor dan Pemilihan Filter

Program membaca `Data sensor baru.csv` dari folder proyek, mengaudit tiap sensor, merekonstruksi waktu kosong per sesi berdasarkan offset median waktu dan uptime, membersihkan salinan sinyal cahaya dengan Hampel, lalu menguji empat jenis filter untuk tiga skenario noise. Data asli tidak diubah.

## Menjalankan

Pasang dependensi jika diperlukan:

```powershell
python -m pip install -r requirements.txt
```

Dari folder `Projek UAS`, jalankan:

```powershell
python main.py
```

Nama CSV, seed, parameter noise, dan parameter filter dapat diubah dalam `config.json`. Semua keluaran disimpan di folder `hasil`: data audit, log, ringkasan sesi, validitas, hasil semua parameter, filter terbaik, sinyal perbandingan, dan tujuh grafik PNG. Menjalankan ulang akan menimpa file hasil yang namanya sama.

CSV aktif berisi 5.000 baris dan 18 kolom, dengan `calibration_version` bernilai `simulasi-ec-v1`. Dibandingkan CSV lama, kolom yang berubah adalah `ec`, `ec_adc`, `ec_mv`, dan `calibration_version`. Hasil EC pada CSV ini perlu dijelaskan dengan label simulasi tersebut; persentase valid bukan bukti keberhasilan kalibrasi perangkat fisik.

Pada CSV baru, validitas berdasarkan aturan audit adalah pH 16,90%, EC 100%, kekeruhan 0,66%, dan cahaya 100%. Sinyal cahaya dan data waktunya sama dengan CSV lama sehingga hasil pemilihan filter dan rekonstruksi waktu tetap sama. PPT yang dibuat dari CSV lama masih mencantumkan hasil audit EC lama.

## Catatan interpretasi

- Sesi ditentukan dari perubahan `boot_id` dalam urutan CSV. Rekonstruksi memakai median offset timestamp terhadap uptime pada sesi yang sama, dan kesalahannya diuji terhadap timestamp yang tersedia. Kolom `waktu_diisi` menandai waktu hasil estimasi. `seq_tidak_berurutan` menunjukkan adanya urutan yang perlu diperiksa.
- Validitas adalah aturan audit, bukan bukti kondisi fisik sensor: pH 1-14 dengan `ph_mv >= 50`, EC dan kekeruhan ADC 0-4094, dan cahaya tersedia dengan ADC 0-4094. Penyebab pembacaan pH tidak dapat dipastikan dari CSV saja.
- Hampel menggunakan median dan MAD lokal per sesi. Jika MAD nol, titik tidak ditandai sebagai outlier. Sinyal acuan mengganti outlier dengan median dan menginterpolasi nilai cahaya tidak valid, sementara kolom asli tetap tersedia.
- Noise buatan menggunakan seed tetap. RMSE dihitung terhadap cahaya bersih yang masih memiliki noise sensor; hasil menunjukkan kemampuan mengembalikan acuan tersebut, bukan akurasi terhadap cahaya sebenarnya. Angka 13 pada proposal bukan batas minimum RMSE yang terbukti. Kemenangan filter diukur pada data dan realisasi noise yang sama sehingga bukan uji generalisasi.
- FFT dibuat per sesi memakai interval median uptime. Interpretasi spektrum dan filter mengasumsikan sampling mendekati seragam; periksa `ringkasan_sesi.csv` dan `seq_tidak_berurutan`. Parameter Butterworth terpilih ditandai pada grafik FFT apabila menjadi filter terbaik skenario.
- Teknik yang relevan diambil dari materi Praktikum 2-3 (CSV/JSON), 5 (validasi dan pembersihan), dan 6 (moving average, FFT, serta Butterworth). Praktikum citra/video tidak diterapkan karena data proyek berupa sinyal sensor.

## Pengertian filter pada kode

- **Moving average** menghitung rata-rata nilai dalam jendela sampel. Pada kode, `rolling(nilai, center=True).mean()` menghaluskan noise acak; jendela lebih besar menghasilkan sinyal lebih halus tetapi dapat menghilangkan perubahan cepat.
- **Median filter** mengganti titik dengan nilai tengah dari jendelanya. Pada kode, `median_filter(..., size=nilai)` lebih tahan terhadap spike atau lonjakan sesaat dibandingkan rata-rata.
- **Butterworth low-pass** melewatkan perubahan lambat dan meredam komponen frekuensi tinggi. Pada kode, `butter(4, nilai, fs=fs, output="sos")` membuat filter orde 4, lalu `sosfiltfilt` menerapkannya maju-mundur agar tidak menambah pergeseran fase. Cutoff harus lebih kecil dari frekuensi Nyquist.
- **Savitzky-Golay** melakukan pencocokan polinom lokal pada setiap jendela. Pada kode, `savgol_filter(x, nilai, 3)` memakai polinom orde 3 sehingga bentuk puncak dan lembah cenderung lebih terjaga saat sinyal dihaluskan.

Semua filter dijalankan pada setiap sesi secara terpisah. Parameter terbaik dipilih dari nilai RMSE terkecil terhadap `light_bersih`, bukan dari nilai paling halus secara visual saja.

## Versi lingkungan pengujian

Hasil di folder `hasil` dibuat dengan Python 3.14.0. Paket yang dipakai langsung dan hasil `pip freeze` pada lingkungan pengujian adalah:

```text
matplotlib==3.11.2
numpy==2.5.2
pandas==3.0.5
Pillow==12.3.0
python-pptx==1.0.2
scipy==1.18.0
```

Dependensi tidak langsung yang tercatat saat pengujian meliputi `contourpy==1.4.0`, `cycler==0.12.1`, `fonttools==4.65.0`, `kiwisolver==1.5.1`, `packaging==26.3`, `pyparsing==3.3.3`, `python-dateutil==2.9.0.post0`, dan `tzdata==2026.3`. File `requirements.txt` memuat paket yang diperlukan untuk menjalankan `main.py`.

RMSE rekonstruksi sesi 6 sekitar 88,26 detik. Offset antara `measured_at` dan `uptime_ms` berubah selama sesi, sehingga asumsi offset konstan tidak sesuai untuk sesi tersebut. Penyebab perubahan belum diketahui dan 17 waktu yang diisi pada sesi 6 tidak boleh dianggap presisi; diperlukan pemeriksaan jam dan log perangkat. RMSE dihitung pada waktu yang tersedia dan bukan galat aktual waktu yang hilang.
