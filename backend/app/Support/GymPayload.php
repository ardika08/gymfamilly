<?php

namespace App\Support;

use App\Models\Attendance;
use App\Models\Membership;
use App\Models\Message;
use App\Models\User;
use Illuminate\Support\Facades\Storage;

class GymPayload
{
    public static function user(User $user): array
    {
        return [
            'id' => $user->id,
            'nama' => $user->nama,
            'email' => $user->email,
            'whatsapp' => $user->whatsapp,
            'role' => $user->role,
            'account_status' => $user->account_status,
            'created_at' => optional($user->created_at)->toISOString(),
        ];
    }

    public static function membership(?Membership $membership): ?array
    {
        if (! $membership) {
            return null;
        }

        $membership->loadMissing('package');
        $hourBased = (bool) $membership->package?->durasi_jam;
        $dateFormat = $hourBased ? 'Y-m-d H:i' : 'Y-m-d';

        return [
            'id' => $membership->id,
            'user_id' => $membership->user_id,
            'package_id' => $membership->package_id,
            'created_at' => optional($membership->created_at)->toISOString(),
            'tanggal_mulai' => $membership->tanggal_mulai?->format($dateFormat),
            'tanggal_berakhir' => $membership->tanggal_berakhir?->format($dateFormat),
            'status' => $membership->status,
            'durasi_jam' => $membership->package?->durasi_jam,
            'payment_method' => $membership->payment_method,
            'payment_channel' => $membership->payment_channel,
            'payment_proof' => $membership->payment_proof
                ? Storage::disk('public')->url($membership->payment_proof)
                : null,
            'voucher_id'     => $membership->voucher_id,
            'voucher_diskon' => $membership->voucher_diskon,
            'payment_url'    => $membership->payment_url,
            // Kapan uang benar-benar diterima. Dipakai laporan keuangan untuk
            // membedakan 'kedaluwarsa' yang sudah dibayar (aktif lalu lewat
            // masa aktif) dari 'kedaluwarsa' karena tagihan tidak pernah
            // dibayar (ExpirePendingDuitku). Tanpa ini, pemasukan paket harian
            // hilang dari laporan begitu masa aktifnya habis.
            'paid_at'        => optional($membership->paid_at)->toISOString(),
            'verified_at'    => optional($membership->verified_at)->toISOString(),
        ];
    }

    public static function attendance(Attendance $attendance): array
    {
        return [
            'id' => $attendance->id,
            'user_id' => $attendance->user_id,
            'waktu_scan' => optional($attendance->waktu_scan)->toISOString(),
            'hasil' => $attendance->hasil,
            'catatan' => $attendance->catatan,
        ];
    }

    public static function message(Message $message): array
    {
        return [
            'id' => $message->id,
            'pengirim_id' => $message->pengirim_id,
            'penerima_id' => $message->penerima_id,
            'isi_pesan' => $message->isi_pesan,
            'waktu_kirim' => optional($message->waktu_kirim)->toISOString(),
        ];
    }
}
