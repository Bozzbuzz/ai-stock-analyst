# Format Laporan Response — Wajib Diikuti Team IDEA

Simpan sebagai `docs/tasks/responses/YYYY-MM-DD-slug-response.md`, `slug` sama dengan task yang dijawab
(mis. task `2026-08-15-wv10-round3-blocked.md` dijawab dengan
`2026-08-15-wv10-round3-blocked-response.md`).

Template:

```markdown
# Response: <judul task>

Menjawab: docs/tasks/pm/<nama-file-task>.md
Tanggal: YYYY-MM-DD

## Ringkasan
(1-3 kalimat: apa yang dikerjakan)

## Checklist item dari task (isi ulang persis daftar dari file task, centang yang selesai)
- [ ] item 1
- [ ] item 2

## Bukti — Output Command MENTAH (wajib, jangan diringkas/ditulis ulang)

### git log --oneline -10
\`\`\`
(tempel output asli di sini)
\`\`\`

### git status
\`\`\`
(tempel output asli di sini)
\`\`\`

### git diff <base>..<head> --stat
\`\`\`
(tempel output asli di sini)
\`\`\`

### pytest tests/ -v
\`\`\`
(tempel output asli, termasuk baris ringkasan "X passed")
\`\`\`

## File yang diubah/dibuat
(daftar path file, boleh dari git diff --stat di atas)

## Hal yang BELUM selesai / butuh keputusan PM
(jujur sebutkan kalau ada yang masih pending, jangan ditutupi)
```

## Kenapa format ini ketat

Beberapa laporan sebelumnya (dalam bentuk narasi/rangkuman) ternyata tidak cocok dengan kondisi repo
sebenarnya saat diverifikasi ulang — termasuk klaim branch yang ternyata tidak ada, dan klaim "kembali ke
baseline" yang ternyata tidak benar. Menyertakan output command mentah membuat klaim bisa langsung
dicocokkan tanpa perlu forensik git dari nol setiap kali, dan mengurangi risiko salah tafsir atau ringkasan
yang tidak sengaja menyesatkan.
