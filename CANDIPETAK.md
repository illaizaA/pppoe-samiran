# Candi Petak

Di server jalankan git pull --ff-only origin main lalu restart service Python yang sudah ada. Pertahankan satu proses aplikasi dan MIKROTIK_API_TOKEN yang ada. Jangan ganti data, runtime atau .env. Tidak perlu memasang polling otomatis baru. Hentikan hanya job pull Candipetak eksternal jika ada. Pertahankan pull Samiran.

Pastikan OPTIONS /api/sync-user mengizinkan POST sebelum mengimpor paket privat teknisi. File .rsc di Git hanya templat. Server memakai verifikasi SHA-256 dari token acak di paket privat. Variabel MIKROTIK_CANDIPETAK_PUSH_TOKEN mengganti token bawaan bila diatur. Nilai kosong menonaktifkan penerimaan. HTTP tidak mengenkripsi data maupun token. Batasi akses endpoint Candi dari jaringan tepercaya.

Periksa routers.candipetak.status FRESH, last_success dan report pada /api/router-health setelah pemasangan dan setelah dua menit. Periksa pula Samiran. Konflik username harus ditinjau manual. Akun yang hilang tidak dihapus. Daftar akun harus diperbarui setiap 15 menit dan berlaku satu jam. Sesi aktif dikirim tiap menit. Jika daftar sesi aktif kosong dua kali dalam tiga detik, semua akun terdaftar ditandai offline.

Jika perlu hentikan kedua scheduler candi-sync-user dan candi-update-pppoe. Tidak perlu restart MikroTik.
