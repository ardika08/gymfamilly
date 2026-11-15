<?php

namespace Tests\Feature;

use App\Models\GymPackage;
use App\Models\Membership;
use App\Models\User;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class AdminDeleteMemberTest extends TestCase
{
    use RefreshDatabase;

    private function adminToken(): string
    {
        $admin = User::factory()->create(['role' => 'admin']);

        return $admin->createToken('test')->plainTextToken;
    }

    public function test_admin_can_delete_member_without_active_membership(): void
    {
        $member = User::factory()->create(['role' => 'member']);
        $package = GymPackage::create([
            'nama_paket' => 'Paket Uji', 'harga_normal' => 15000,
            'durasi_hari' => 1,
        ]);
        Membership::create(['user_id' => $member->id, 'package_id' => $package->id, 'status' => 'kedaluwarsa']);

        $response = $this->withHeader('Authorization', 'Bearer '.$this->adminToken())
            ->deleteJson("/api/admin/members/{$member->id}");

        $response->assertOk();
        $this->assertDatabaseMissing('users', ['id' => $member->id]);
    }

    public function test_admin_cannot_delete_demo_member(): void
    {
        $demo = User::factory()->create(['role' => 'member', 'email' => 'member@gymfamilly.id']);

        $response = $this->withHeader('Authorization', 'Bearer '.$this->adminToken())
            ->deleteJson("/api/admin/members/{$demo->id}");

        $response->assertStatus(422)
            ->assertJsonPath('message', 'Member demo tidak dapat dihapus.');
        $this->assertDatabaseHas('users', ['id' => $demo->id]);
    }

    public function test_admin_cannot_delete_member_with_active_membership(): void
    {
        $member = User::factory()->create(['role' => 'member']);
        $package = GymPackage::create([
            'nama_paket' => 'Paket Uji', 'harga_normal' => 15000,
            'durasi_hari' => 1,
        ]);
        Membership::create([
            'user_id' => $member->id, 'package_id' => $package->id,
            'status' => 'aktif',
            'tanggal_mulai' => now(), 'tanggal_berakhir' => now()->addDays(30),
        ]);

        $response = $this->withHeader('Authorization', 'Bearer '.$this->adminToken())
            ->deleteJson("/api/admin/members/{$member->id}");

        $response->assertStatus(422)
            ->assertJsonPath('message', 'Member masih memiliki membership aktif. Tidak dapat dihapus.');
        $this->assertDatabaseHas('users', ['id' => $member->id]);
    }

    public function test_delete_returns_error_for_non_member_role(): void
    {
        $admin2 = User::factory()->create(['role' => 'admin']);

        $response = $this->withHeader('Authorization', 'Bearer '.$this->adminToken())
            ->deleteJson("/api/admin/members/{$admin2->id}");

        $response->assertStatus(422)
            ->assertJsonPath('message', 'Hanya akun member yang dapat dihapus.');
        $this->assertDatabaseHas('users', ['id' => $admin2->id]);
    }
}
